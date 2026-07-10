"""Roadmap persistence: upsert a draft into the DB (updating the conversation's roadmap in
place, preserving goal status), and read it back grouped into ordered phases.

Refinement reconciles goals by case-insensitive title: goals whose title still appears keep
their id + user-set `status`; new goals are added (status not_started); dropped goals are
deleted. Phase order is the first-appearance order of each phase label in the draft.
"""

from sqlmodel import Session, desc, select

from app.agent.models.roadmap import Roadmap, RoadmapGoal, utcnow
from app.agent.schemas.agent_schema import GoalRead, PhaseRead, RoadmapDraft, RoadmapRead


def _compute_ordering(goals) -> list[tuple]:
    """Assign each draft goal (phase_order, order_in_phase) from its phase label.

    phase_order = first-appearance index of the label; order_in_phase = running count
    within that label, both in the draft's goal order.
    """
    phase_order_map: dict[str, int] = {}
    phase_counts: dict[str, int] = {}
    out: list[tuple] = []
    for g in goals:
        label = (g.phase or "").strip()
        if label not in phase_order_map:
            phase_order_map[label] = len(phase_order_map)
        po = phase_order_map[label]
        oip = phase_counts.get(label, 0)
        phase_counts[label] = oip + 1
        out.append((g, po, oip))
    return out


def _new_goal(roadmap_id: str, g, phase_order: int, order_in_phase: int) -> RoadmapGoal:
    return RoadmapGoal(
        roadmap_id=roadmap_id,
        phase=(g.phase or "").strip(),
        phase_order=phase_order,
        order_in_phase=order_in_phase,
        title=g.title,
        why=g.why or "",
        skills=list(g.skills or []),
        resources=list(g.resources or []),
    )


def upsert_roadmap(
    session: Session,
    user_id: str,
    conversation_id: str | None,
    job_id: str | None,
    draft: RoadmapDraft,
) -> Roadmap:
    existing = None
    if conversation_id:
        existing = session.exec(
            select(Roadmap)
            .where(Roadmap.conversation_id == conversation_id, Roadmap.user_id == user_id)
            .order_by(desc(Roadmap.updated_at))
        ).first()

    ordering = _compute_ordering(draft.goals)

    if existing is None:
        roadmap = Roadmap(
            user_id=user_id,
            conversation_id=conversation_id,
            job_id=job_id,
            target_role=draft.target_role,
            summary=draft.summary or "",
        )
        session.add(roadmap)
        session.commit()
        session.refresh(roadmap)
        for g, po, oip in ordering:
            session.add(_new_goal(roadmap.id, g, po, oip))
        session.commit()
        session.refresh(roadmap)
        return roadmap

    # Update the existing roadmap in place.
    existing.target_role = draft.target_role
    existing.summary = draft.summary or ""
    if job_id:
        existing.job_id = job_id
    existing.updated_at = utcnow()
    session.add(existing)

    current = session.exec(
        select(RoadmapGoal).where(RoadmapGoal.roadmap_id == existing.id)
    ).all()
    by_title: dict[str, RoadmapGoal] = {}
    for goal in current:
        by_title.setdefault(goal.title.strip().lower(), goal)  # first wins on dup titles
    matched: set[str] = set()

    for g, po, oip in ordering:
        goal = by_title.get(g.title.strip().lower())
        if goal is not None and goal.id not in matched:
            # Preserve id + status; refresh the rest.
            goal.phase = (g.phase or "").strip()
            goal.phase_order = po
            goal.order_in_phase = oip
            goal.why = g.why or ""
            goal.skills = list(g.skills or [])
            goal.resources = list(g.resources or [])
            goal.updated_at = utcnow()
            session.add(goal)
            matched.add(goal.id)
        else:
            session.add(_new_goal(existing.id, g, po, oip))

    for goal in current:
        if goal.id not in matched:
            session.delete(goal)

    session.commit()
    session.refresh(existing)
    return existing


def goal_to_read(goal: RoadmapGoal) -> GoalRead:
    return GoalRead(
        id=goal.id,
        phase=goal.phase,
        phase_order=goal.phase_order,
        order_in_phase=goal.order_in_phase,
        title=goal.title,
        why=goal.why,
        skills=list(goal.skills or []),
        resources=list(goal.resources or []),
        status=goal.status,
    )


def get_roadmap_read(session: Session, roadmap_id: str) -> RoadmapRead | None:
    roadmap = session.get(Roadmap, roadmap_id)
    if roadmap is None:
        return None
    goals = list_goals(session, roadmap_id)

    phases: list[PhaseRead] = []
    by_phase_order: dict[int, PhaseRead] = {}
    for goal in goals:
        gr = goal_to_read(goal)
        ph = by_phase_order.get(goal.phase_order)
        if ph is None:
            ph = PhaseRead(phase=goal.phase, phase_order=goal.phase_order, goals=[])
            by_phase_order[goal.phase_order] = ph
            phases.append(ph)  # goals are pre-sorted, so phases append in order
        ph.goals.append(gr)

    return RoadmapRead(
        id=roadmap.id,
        target_role=roadmap.target_role,
        summary=roadmap.summary,
        phases=phases,
    )


def list_goals(session: Session, roadmap_id: str) -> list[RoadmapGoal]:
    return session.exec(
        select(RoadmapGoal)
        .where(RoadmapGoal.roadmap_id == roadmap_id)
        .order_by(RoadmapGoal.phase_order, RoadmapGoal.order_in_phase)
    ).all()


def list_roadmaps(session: Session, user_id: str) -> list[Roadmap]:
    return session.exec(
        select(Roadmap).where(Roadmap.user_id == user_id).order_by(desc(Roadmap.updated_at))
    ).all()


def get_owned_roadmap(session: Session, user_id: str, roadmap_id: str) -> Roadmap | None:
    roadmap = session.get(Roadmap, roadmap_id)
    if roadmap is None or roadmap.user_id != user_id:
        return None
    return roadmap


def get_owned_goal(session: Session, user_id: str, goal_id: str) -> RoadmapGoal | None:
    goal = session.get(RoadmapGoal, goal_id)
    if goal is None:
        return None
    roadmap = session.get(Roadmap, goal.roadmap_id)
    if roadmap is None or roadmap.user_id != user_id:
        return None
    return goal


def update_goal_status(session: Session, goal: RoadmapGoal, status: str) -> RoadmapGoal:
    goal.status = status
    goal.updated_at = utcnow()
    session.add(goal)
    session.commit()
    session.refresh(goal)
    return goal
