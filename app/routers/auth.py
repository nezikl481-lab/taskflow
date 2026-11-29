from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlmodel import Session, select

from app.database import get_session
from app.models import User
from app.schemas import AuthOut, LoginIn, RegisterIn, UserOut
from app.security import CurrentUser, bearer, create_token, delete_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])
SessionDep = Annotated[Session, Depends(get_session)]


@router.post("/register", response_model=AuthOut, status_code=status.HTTP_201_CREATED)
def register(data: RegisterIn, session: SessionDep):
    email = data.email.lower()
    if session.exec(select(User).where(User.email == email)).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "This e-mail is already registered")
    user = User(email=email, name=data.name.strip(), password_hash=hash_password(data.password))
    session.add(user)
    session.commit()
    session.refresh(user)
    return AuthOut(token=create_token(session, user), user=UserOut.model_validate(user))


@router.post("/login", response_model=AuthOut)
def login(data: LoginIn, session: SessionDep):
    user = session.exec(select(User).where(User.email == data.email.lower())).first()
    # Same message for "no such user" and "wrong password":
    # the API should not tell an attacker which e-mails exist.
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong e-mail or password")
    return AuthOut(token=create_token(session, user), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    user: CurrentUser,
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer)],
):
    delete_token(session, credentials.credentials)
