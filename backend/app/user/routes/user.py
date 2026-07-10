from arq.connections import ArqRedis
from fastapi import APIRouter,Depends,HTTPException,status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import or_
from sqlmodel import Session,select

from app.core.database import get_session
from app.core.security import hash_password,verify_password,create_access_token
from app.query_manager.services.query_service import needs_queries
from app.suggestions.pool import pool_exists
from app.task_manager.deps import get_arq
from app.user.models.user import User
from app.user.schemas.user import UserCreate,UserRead,Token
from app.user.auth.dependencies import get_current_user

router=APIRouter(prefix="/auth",tags=["auth"])

@router.post("/register",response_model=UserRead,status_code=status.HTTP_201_CREATED)
def register(data:UserCreate,session:Session=Depends(get_session)):
    existing=session.exec(select(User).where(User.email==data.email)).first()
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT,"Email already registered")
    user=User(
        email=data.email,
        username=data.username,
        fullname=data.fullname,
        password=hash_password(data.password),
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user

@router.post("/login",response_model=Token)
async def login(
    form:OAuth2PasswordRequestForm=Depends(),
    session:Session=Depends(get_session),
    arq:ArqRedis=Depends(get_arq),
):
    # Python `or` would return the first expression and never match on username.
    user=session.exec(
        select(User).where(
            or_(User.email==form.username,User.username==form.username)
        )
    ).first()
    if not user or not verify_password(form.password,user.password):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Incorrect email or password",
            headers={"WWW-Authenticate":"Bearer"},
        )

    # Safety net: a CV with no queries would never fetch any jobs.
    if needs_queries(session,user.id):
        await arq.enqueue_job("regenerate_queries_for_user",user.id)
    # Warm the suggestion pool before the user opens the feed.
    elif not await pool_exists(arq,user.id):
        await arq.enqueue_job("build_suggestion_pool",user.id,_job_id=f"build:{user.id}")

    token=create_access_token(sub=user.id)
    return Token(access_token=token)

@router.get("/me",response_model=UserRead)
def me(current_user:User=Depends(get_current_user)):
    return current_user
