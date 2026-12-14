"""Profile photo and privacy features (GDPR / RODO):
export of all my data, password change and deleting the account."""

import io
import json
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlmodel import Session, select

from app.database import get_session
from app.models import AuthToken, Habit, HabitCheck, Task, User
from app.schemas import AccountDelete, PasswordChange, UserOut
from app.security import CurrentUser, hash_password, verify_password
from app.seed import DEMO_EMAIL

router = APIRouter(prefix="/api/account", tags=["account"])
SessionDep = Annotated[Session, Depends(get_session)]

MAX_UPLOAD = 3 * 1024 * 1024  # 3 MB
AVATAR_SIZE = 256


def not_demo(user: User) -> None:
    """The demo account is shared by all visitors: nobody may change its photo or password."""
    if user.email == DEMO_EMAIL:
        raise HTTPException(403, "The shared demo account can't change this. Create your own free account to try it.")


def make_avatar(raw: bytes) -> bytes:
    """Open the upload as an image, crop it to a centred square, resize to 256 px
    and save as JPEG. Re-encoding drops EXIF metadata (e.g. GPS position of the
    photo), and anything that is not a real image is rejected."""
    try:
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img)  # respect phone rotation before EXIF is removed
        img = ImageOps.fit(img.convert("RGB"), (AVATAR_SIZE, AVATAR_SIZE), Image.Resampling.LANCZOS)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as err:
        raise HTTPException(422, "This file is not a valid image") from err
    out = io.BytesIO()
    img.save(out, "JPEG", quality=85, optimize=True)
    return out.getvalue()


@router.post("/avatar", response_model=UserOut)
async def upload_avatar(user: CurrentUser, session: SessionDep, file: Annotated[UploadFile, File()]):
    not_demo(user)
    if file.content_type not in ("image/jpeg", "image/png", "image/webp", "image/gif"):
        raise HTTPException(415, "Use a JPG, PNG, WEBP or GIF image")
    raw = await file.read(MAX_UPLOAD + 1)
    if len(raw) > MAX_UPLOAD:
        raise HTTPException(413, "The image is larger than 3 MB")
    user.avatar = make_avatar(raw)
    user.avatar_version += 1
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@router.delete("/avatar", response_model=UserOut)
def remove_avatar(user: CurrentUser, session: SessionDep):
    not_demo(user)
    user.avatar = None
    user.avatar_version += 1
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@router.get("/avatar")
def get_avatar(user: CurrentUser):
    """Only the owner can load their photo (the request needs the login token)."""
    if not user.avatar:
        raise HTTPException(404, "No avatar")
    return Response(user.avatar, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


@router.get("/export")
def export_my_data(user: CurrentUser, session: SessionDep):
    """Right of access / data portability: everything we store about the user, as JSON."""
    tasks = session.exec(select(Task).where(Task.user_id == user.id)).all()
    habits = session.exec(select(Habit).where(Habit.user_id == user.id)).all()
    data = {
        "exported_at": datetime.now(UTC).isoformat(),
        "profile": {
            "email": user.email,
            "name": user.name,
            "created_at": user.created_at.isoformat(),
            "has_avatar": bool(user.avatar),
        },
        "tasks": [t.model_dump(mode="json", exclude={"user_id"}) for t in tasks],
        "habits": [
            {
                **h.model_dump(mode="json", exclude={"user_id"}),
                "checked_days": [
                    d.isoformat()
                    for d in session.exec(
                        select(HabitCheck.day).where(HabitCheck.habit_id == h.id).order_by(HabitCheck.day)
                    ).all()
                ],
            }
            for h in habits
        ],
    }
    return Response(
        content=json.dumps(data, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="taskflow-my-data.json"'},
    )


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(data: PasswordChange, user: CurrentUser, session: SessionDep):
    not_demo(user)
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(403, "Current password is wrong")
    user.password_hash = hash_password(data.new_password)
    # log out every other device: old tokens stop working
    for t in session.exec(select(AuthToken).where(AuthToken.user_id == user.id)).all():
        session.delete(t)
    session.add(user)
    session.commit()


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(data: AccountDelete, user: CurrentUser, session: SessionDep):
    """Right to erasure: removes the user and ALL their data. Asks for the password again."""
    not_demo(user)
    if not verify_password(data.password, user.password_hash):
        raise HTTPException(403, "Password is wrong")
    for habit in session.exec(select(Habit).where(Habit.user_id == user.id)).all():
        for c in session.exec(select(HabitCheck).where(HabitCheck.habit_id == habit.id)).all():
            session.delete(c)
        session.delete(habit)
    for row in [
        *session.exec(select(Task).where(Task.user_id == user.id)).all(),
        *session.exec(select(AuthToken).where(AuthToken.user_id == user.id)).all(),
    ]:
        session.delete(row)
    session.delete(user)
    session.commit()
