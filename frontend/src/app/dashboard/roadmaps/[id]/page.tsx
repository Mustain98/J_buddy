'use client';

import { useState, useEffect } from 'react';
import { useParams, useRouter } from 'next/navigation';
import api from '@/lib/api';
import {
  Loader2, ArrowLeft, CheckCircle2, Circle, Clock, Target, TrendingUp, Trash2,
  Briefcase, Pencil, X, Check, StickyNote, Link2, Plus, ExternalLink, ChevronDown,
} from 'lucide-react';
import clsx from 'clsx';
import Link from 'next/link';
import JobDetailModal from '@/components/jobs/JobDetailModal';

const STATUS_ICONS = {
  not_started: Circle,
  in_progress: Clock,
  completed: CheckCircle2,
};

const STATUS_COLORS = {
  not_started: 'text-slate-400 border-slate-300 bg-white',
  in_progress: 'text-indigo-600 border-indigo-300 bg-indigo-50',
  completed: 'text-emerald-600 border-emerald-300 bg-emerald-50',
};

const NEXT_STATUS: Record<string, string> = {
  not_started: 'in_progress',
  in_progress: 'completed',
  completed: 'not_started',
};

type LinkItem = { label?: string | null; url: string };

export default function RoadmapDetailPage() {
  const { id } = useParams();
  const router = useRouter();

  const [roadmap, setRoadmap] = useState<any>(null);
  const [goals, setGoals] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState<string | null>(null);
  const [viewingJob, setViewingJob] = useState<string | null>(null);

  // Roadmap header editing
  const [editingHeader, setEditingHeader] = useState(false);
  const [headerForm, setHeaderForm] = useState({ target_role: '', summary: '', description: '' });
  const [savingHeader, setSavingHeader] = useState(false);

  // Per-goal notes & links editing
  const [expandedGoal, setExpandedGoal] = useState<string | null>(null);
  const [notesDraft, setNotesDraft] = useState('');
  const [linkLabel, setLinkLabel] = useState('');
  const [linkUrl, setLinkUrl] = useState('');

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [rmRes, goalsRes] = await Promise.all([
          api.get(`/agent/roadmaps/${id}`),
          api.get(`/agent/roadmaps/${id}/goals`),
        ]);
        setRoadmap(rmRes.data);
        setGoals(goalsRes.data);
      } catch (err) {
        console.error('Failed to load roadmap data', err);
        router.push('/dashboard/roadmaps');
      } finally {
        setLoading(false);
      }
    };
    if (id) fetchData();
  }, [id, router]);

  const startHeaderEdit = () => {
    setHeaderForm({
      target_role: roadmap?.target_role || '',
      summary: roadmap?.summary || '',
      description: roadmap?.description || '',
    });
    setEditingHeader(true);
  };

  const saveHeader = async () => {
    setSavingHeader(true);
    try {
      const res = await api.patch(`/agent/roadmaps/${id}`, headerForm);
      setRoadmap(res.data);
      setEditingHeader(false);
    } catch (err) {
      console.error('Failed to update roadmap', err);
      alert('Failed to save roadmap changes');
    } finally {
      setSavingHeader(false);
    }
  };

  const patchGoal = async (goalId: string, payload: any) => {
    setUpdating(goalId);
    try {
      const res = await api.patch(`/agent/goals/${goalId}`, payload);
      setGoals(prev => prev.map(g => (g.id === goalId ? res.data : g)));
      return res.data;
    } catch (err) {
      console.error('Failed to update goal', err);
      alert('Failed to save goal changes');
      return null;
    } finally {
      setUpdating(null);
    }
  };

  const updateGoalStatus = (goalId: string, currentStatus: string) =>
    patchGoal(goalId, { status: NEXT_STATUS[currentStatus] || 'in_progress' });

  const toggleGoalPanel = (goal: any) => {
    if (expandedGoal === goal.id) {
      setExpandedGoal(null);
      return;
    }
    setExpandedGoal(goal.id);
    setNotesDraft(goal.notes || '');
    setLinkLabel('');
    setLinkUrl('');
  };

  const saveNotes = (goal: any) => patchGoal(goal.id, { notes: notesDraft });

  const addLink = async (goal: any) => {
    const url = linkUrl.trim();
    if (!url) return;
    const nextLinks: LinkItem[] = [...(goal.links || []), { label: linkLabel.trim() || null, url }];
    const updated = await patchGoal(goal.id, { links: nextLinks });
    if (updated) {
      setLinkLabel('');
      setLinkUrl('');
    }
  };

  const removeLink = (goal: any, index: number) => {
    const nextLinks = (goal.links || []).filter((_: LinkItem, i: number) => i !== index);
    return patchGoal(goal.id, { links: nextLinks });
  };

  const deleteGoal = async (goalId: string) => {
    if (!window.confirm('Are you sure you want to permanently delete this goal?')) return;
    setUpdating(goalId);
    try {
      await api.delete(`/agent/goals/${goalId}`);
      setGoals(goals.filter(g => g.id !== goalId));
    } catch (err) {
      console.error('Failed to delete goal', err);
      alert('Failed to delete goal');
    } finally {
      setUpdating(null);
    }
  };

  const deleteRoadmap = async () => {
    if (!window.confirm('Are you sure you want to permanently delete this roadmap?')) return;
    try {
      await api.delete(`/agent/roadmaps/${id}`);
      router.push('/dashboard/roadmaps');
    } catch (err) {
      console.error(err);
      alert('Failed to delete roadmap');
    }
  };

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <Loader2 className="h-10 w-10 animate-spin text-indigo-600" />
      </div>
    );
  }

  const groupedGoals = goals.reduce((acc: any, goal: any) => {
    if (!acc[goal.phase]) acc[goal.phase] = [];
    acc[goal.phase].push(goal);
    return acc;
  }, {});

  const completedCount = goals.filter(g => g.status === 'completed').length;
  const progressPercent = goals.length ? Math.round((completedCount / goals.length) * 100) : 0;

  return (
    <div className="max-w-5xl mx-auto space-y-8">

      <div className="flex items-center justify-between">
        <Link href="/dashboard/roadmaps" className="inline-flex items-center text-sm font-extrabold text-slate-600 hover:text-indigo-700 transition-colors">
          <ArrowLeft className="mr-2 h-4 w-4" /> Back to Roadmaps
        </Link>
        <div className="flex items-center gap-3">
          {roadmap?.job_id && (
            <button
              onClick={() => setViewingJob(roadmap.job_id)}
              className="inline-flex items-center text-sm font-extrabold text-blue-700 hover:text-blue-800 transition-colors bg-blue-50 hover:bg-blue-100 px-3 py-1.5 rounded-lg border border-blue-200"
            >
              <Briefcase className="mr-2 h-4 w-4" /> View Job Details
            </button>
          )}
          <button
            onClick={deleteRoadmap}
            className="inline-flex items-center text-sm font-extrabold text-red-600 hover:text-red-700 transition-colors bg-red-50 hover:bg-red-100 px-3 py-1.5 rounded-lg border border-red-200"
          >
            <Trash2 className="mr-2 h-4 w-4" /> Delete Roadmap
          </button>
        </div>
      </div>

      <div className="rounded-2xl bg-white shadow-md border-2 border-slate-200 overflow-hidden">
        <div className="bg-gradient-to-r from-indigo-900 to-purple-900 p-8 text-white relative">
          <div className="absolute top-0 right-0 p-8 opacity-10">
            <Target className="w-32 h-32" />
          </div>

          {editingHeader ? (
            <div className="relative z-10 space-y-4 max-w-3xl">
              <div>
                <label className="block text-xs font-extrabold uppercase tracking-wide text-indigo-200 mb-1">Target Role</label>
                <input
                  value={headerForm.target_role}
                  onChange={(e) => setHeaderForm(f => ({ ...f, target_role: e.target.value }))}
                  className="w-full rounded-lg border-2 border-indigo-300 bg-white px-4 py-2.5 text-black font-bold focus:outline-none focus:border-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-extrabold uppercase tracking-wide text-indigo-200 mb-1">Summary</label>
                <input
                  value={headerForm.summary}
                  onChange={(e) => setHeaderForm(f => ({ ...f, summary: e.target.value }))}
                  placeholder="One-line overview of the path"
                  className="w-full rounded-lg border-2 border-indigo-300 bg-white px-4 py-2.5 text-black font-medium focus:outline-none focus:border-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-extrabold uppercase tracking-wide text-indigo-200 mb-1">Description</label>
                <textarea
                  value={headerForm.description}
                  onChange={(e) => setHeaderForm(f => ({ ...f, description: e.target.value }))}
                  rows={4}
                  placeholder="What this roadmap prepares you for and how it approaches the goal"
                  className="w-full rounded-lg border-2 border-indigo-300 bg-white px-4 py-2.5 text-black font-medium focus:outline-none focus:border-indigo-500 resize-y"
                />
              </div>
              <div className="flex items-center gap-3">
                <button
                  onClick={saveHeader}
                  disabled={savingHeader || !headerForm.target_role.trim()}
                  className="inline-flex items-center rounded-lg bg-white px-5 py-2.5 font-extrabold text-indigo-800 shadow-md hover:bg-indigo-50 transition disabled:opacity-50"
                >
                  {savingHeader ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Check className="mr-2 h-4 w-4" />}
                  Save
                </button>
                <button
                  onClick={() => setEditingHeader(false)}
                  disabled={savingHeader}
                  className="inline-flex items-center rounded-lg border-2 border-indigo-300 px-5 py-2.5 font-extrabold text-white hover:bg-white/10 transition"
                >
                  <X className="mr-2 h-4 w-4" /> Cancel
                </button>
              </div>
            </div>
          ) : (
            <>
              <div className="flex items-start justify-between gap-4 relative z-10">
                <h1 className="text-3xl font-extrabold tracking-tight">{roadmap.target_role}</h1>
                <button
                  onClick={startHeaderEdit}
                  className="shrink-0 inline-flex items-center text-sm font-extrabold text-indigo-100 hover:text-white transition-colors bg-white/10 hover:bg-white/20 px-3 py-1.5 rounded-lg border border-indigo-300/40"
                  title="Edit roadmap"
                >
                  <Pencil className="mr-2 h-4 w-4" /> Edit
                </button>
              </div>
              {roadmap.summary && (
                <p className="mt-4 text-indigo-100 font-bold leading-relaxed text-lg max-w-3xl relative z-10">{roadmap.summary}</p>
              )}
              {roadmap.description && (
                <p className="mt-2 text-indigo-200 font-medium leading-relaxed max-w-3xl relative z-10">{roadmap.description}</p>
              )}
            </>
          )}
        </div>

        <div className="p-8 bg-slate-50 border-t border-slate-200 flex items-center justify-between">
          <div className="flex items-center">
            <TrendingUp className="h-6 w-6 text-indigo-600 mr-3" />
            <span className="font-extrabold text-black text-lg">Overall Progress</span>
          </div>
          <div className="flex items-center w-1/2 max-w-md">
            <div className="flex-1 bg-slate-200 rounded-full h-3 mr-4 overflow-hidden border border-slate-300">
              <div
                className="bg-indigo-600 h-3 rounded-full transition-all duration-500 ease-out"
                style={{ width: `${progressPercent}%` }}
              ></div>
            </div>
            <span className="font-extrabold text-indigo-700 w-12 text-right">{progressPercent}%</span>
          </div>
        </div>
      </div>

      <div className="space-y-8">
        {Object.entries(groupedGoals).map(([phase, phaseGoals]: [string, any], pIdx) => (
          <div key={phase} className="rounded-2xl bg-white shadow-md border-2 border-slate-200 overflow-hidden">
            <div className="bg-slate-100 px-8 py-5 border-b-2 border-slate-200 flex items-center">
              <div className="h-8 w-8 rounded-full bg-indigo-600 text-white flex items-center justify-center font-extrabold mr-4 shadow-sm">
                {pIdx + 1}
              </div>
              <h2 className="text-xl font-extrabold text-black">
                {phase}
              </h2>
            </div>

            <div className="p-6 space-y-4">
              {phaseGoals.map((goal: any) => {
                const Icon = STATUS_ICONS[goal.status as keyof typeof STATUS_ICONS] || Circle;
                const activeClasses = STATUS_COLORS[goal.status as keyof typeof STATUS_COLORS] || 'text-slate-400 border-slate-300 bg-white';
                const isExpanded = expandedGoal === goal.id;
                const hasExtras = (goal.notes && goal.notes.trim()) || (goal.links || []).length > 0;

                return (
                  <div
                    key={goal.id}
                    className={clsx(
                      "p-5 rounded-xl border-2 transition-all duration-300",
                      activeClasses
                    )}
                  >
                    <div className="flex items-start gap-5">
                      <button
                        onClick={() => updateGoalStatus(goal.id, goal.status)}
                        disabled={updating === goal.id}
                        className="mt-0.5 shrink-0 focus:outline-none transition-transform hover:scale-110 disabled:opacity-50"
                        title="Cycle status"
                      >
                        {updating === goal.id ? (
                          <Loader2 className="h-7 w-7 animate-spin text-indigo-500" />
                        ) : (
                          <Icon className="h-7 w-7" />
                        )}
                      </button>
                      <div className="flex-1">
                        <div className="flex items-start justify-between gap-4">
                          <h3 className={clsx(
                            "text-lg font-extrabold transition-colors",
                            goal.status === 'completed' ? 'text-emerald-800 line-through' : 'text-black'
                          )}>
                            {goal.title}
                          </h3>
                          <div className="flex items-center gap-1 shrink-0">
                            <button
                              onClick={() => toggleGoalPanel(goal)}
                              className={clsx(
                                "transition-colors p-1.5 rounded-full hover:bg-slate-200/50 inline-flex items-center",
                                hasExtras || isExpanded ? 'text-indigo-600' : 'text-slate-400 hover:text-indigo-600'
                              )}
                              title="Notes & links"
                            >
                              <StickyNote className="h-5 w-5" />
                              <ChevronDown className={clsx("h-4 w-4 transition-transform", isExpanded && "rotate-180")} />
                            </button>
                            <button
                              onClick={() => deleteGoal(goal.id)}
                              disabled={updating === goal.id}
                              className="text-slate-400 hover:text-red-500 transition-colors p-1.5 rounded-full hover:bg-slate-200/50"
                              title="Delete Goal"
                            >
                              <Trash2 className="h-5 w-5" />
                            </button>
                          </div>
                        </div>
                        {goal.why && (
                          <p className={clsx(
                            "mt-2 font-medium leading-relaxed pr-8",
                            goal.status === 'completed' ? 'text-emerald-700/80' : 'text-slate-700'
                          )}>
                            {goal.why}
                          </p>
                        )}
                        {(goal.skills || []).length > 0 && (
                          <div className="mt-3 flex flex-wrap gap-2">
                            {goal.skills.map((skill: string, i: number) => (
                              <span key={i} className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-bold bg-indigo-100 text-indigo-800 border border-indigo-200">
                                {skill}
                              </span>
                            ))}
                          </div>
                        )}
                        {(goal.resources || []).length > 0 && (
                          <ul className="mt-3 space-y-1">
                            {goal.resources.map((resource: string, i: number) => (
                              <li key={i} className="text-sm font-medium text-slate-600 flex items-start">
                                <span className="mr-2 text-indigo-500">•</span>
                                {resource}
                              </li>
                            ))}
                          </ul>
                        )}

                        {/* Read-only preview of user notes/links when collapsed */}
                        {!isExpanded && hasExtras && (
                          <div className="mt-3 space-y-2">
                            {goal.notes && goal.notes.trim() && (
                              <p className="text-sm font-medium text-slate-600 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2 whitespace-pre-wrap">
                                {goal.notes}
                              </p>
                            )}
                            {(goal.links || []).length > 0 && (
                              <div className="flex flex-wrap gap-2">
                                {goal.links.map((link: LinkItem, i: number) => (
                                  <a
                                    key={i}
                                    href={link.url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-bold bg-blue-50 text-blue-700 border border-blue-200 hover:bg-blue-100 transition-colors"
                                  >
                                    <ExternalLink className="mr-1.5 h-3 w-3" />
                                    {link.label || link.url}
                                  </a>
                                ))}
                              </div>
                            )}
                          </div>
                        )}

                        {/* Notes & links editor */}
                        {isExpanded && (
                          <div className="mt-4 space-y-4 rounded-xl border-2 border-slate-200 bg-white p-4">
                            <div>
                              <label className="flex items-center text-xs font-extrabold uppercase tracking-wide text-slate-500 mb-2">
                                <StickyNote className="mr-1.5 h-4 w-4" /> My Notes
                              </label>
                              <textarea
                                value={notesDraft}
                                onChange={(e) => setNotesDraft(e.target.value)}
                                rows={3}
                                placeholder="Add your own notes for this goal..."
                                className="w-full rounded-lg border-2 border-slate-200 px-3 py-2 text-sm font-medium text-black focus:outline-none focus:border-indigo-400 resize-y"
                              />
                              <button
                                onClick={() => saveNotes(goal)}
                                disabled={updating === goal.id || notesDraft === (goal.notes || '')}
                                className="mt-2 inline-flex items-center rounded-lg bg-indigo-600 px-4 py-2 text-sm font-extrabold text-white hover:bg-indigo-700 transition disabled:opacity-50"
                              >
                                <Check className="mr-1.5 h-4 w-4" /> Save Notes
                              </button>
                            </div>

                            <div>
                              <label className="flex items-center text-xs font-extrabold uppercase tracking-wide text-slate-500 mb-2">
                                <Link2 className="mr-1.5 h-4 w-4" /> My Links
                              </label>
                              {(goal.links || []).length > 0 && (
                                <ul className="space-y-2 mb-3">
                                  {goal.links.map((link: LinkItem, i: number) => (
                                    <li key={i} className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
                                      <a
                                        href={link.url}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className="flex items-center text-sm font-bold text-blue-700 hover:text-blue-800 truncate"
                                      >
                                        <ExternalLink className="mr-2 h-4 w-4 shrink-0" />
                                        <span className="truncate">{link.label || link.url}</span>
                                      </a>
                                      <button
                                        onClick={() => removeLink(goal, i)}
                                        disabled={updating === goal.id}
                                        className="shrink-0 text-slate-400 hover:text-red-500 transition-colors p-1 rounded-full"
                                        title="Remove link"
                                      >
                                        <X className="h-4 w-4" />
                                      </button>
                                    </li>
                                  ))}
                                </ul>
                              )}
                              <div className="flex flex-col sm:flex-row gap-2">
                                <input
                                  value={linkLabel}
                                  onChange={(e) => setLinkLabel(e.target.value)}
                                  placeholder="Label (optional)"
                                  className="sm:w-1/3 rounded-lg border-2 border-slate-200 px-3 py-2 text-sm font-medium text-black focus:outline-none focus:border-indigo-400"
                                />
                                <input
                                  value={linkUrl}
                                  onChange={(e) => setLinkUrl(e.target.value)}
                                  placeholder="https://..."
                                  className="flex-1 rounded-lg border-2 border-slate-200 px-3 py-2 text-sm font-medium text-black focus:outline-none focus:border-indigo-400"
                                />
                                <button
                                  onClick={() => addLink(goal)}
                                  disabled={updating === goal.id || !linkUrl.trim()}
                                  className="inline-flex items-center justify-center rounded-lg bg-indigo-600 px-4 py-2 text-sm font-extrabold text-white hover:bg-indigo-700 transition disabled:opacity-50"
                                >
                                  <Plus className="mr-1.5 h-4 w-4" /> Add
                                </button>
                              </div>
                            </div>
                          </div>
                        )}
                      </div>
                      {goal.status === 'completed' && (
                        <div className="shrink-0">
                          <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-extrabold bg-emerald-200 text-emerald-900">
                            Done
                          </span>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        ))}
      </div>

      {viewingJob && <JobDetailModal jobId={viewingJob} onClose={() => setViewingJob(null)} />}
    </div>
  );
}
