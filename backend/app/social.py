"""Social: people, follows, outfits shared to a feed, likes."""

import shutil
import uuid
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlmodel import Session, SQLModel, col, func, select

from .auth import CurrentUser, UserRead
from .config import get_settings
from .db import get_session
from .models import Follow, Garment, Like, Outfit, Post, User
from .pipeline import PipelineError
from .rendering import garment_layers, run_outfit_preview

router = APIRouter(prefix="/api", tags=["social"])


# --- People ---------------------------------------------------------------------


class Profile(SQLModel):
    id: str
    username: str
    followers: int
    following: int
    posts: int
    followed_by_me: bool
    is_me: bool


def _profile(session: Session, user: User, me: User) -> Profile:
    def count(stmt) -> int:
        return session.exec(stmt).one()

    return Profile(
        id=user.id,
        username=user.username,
        followers=count(select(func.count()).select_from(Follow).where(Follow.followee_id == user.id)),
        following=count(select(func.count()).select_from(Follow).where(Follow.follower_id == user.id)),
        posts=count(select(func.count()).select_from(Post).where(Post.user_id == user.id)),
        followed_by_me=session.get(Follow, (me.id, user.id)) is not None,
        is_me=user.id == me.id,
    )


def _user_by_name(session: Session, username: str) -> User:
    user = session.exec(select(User).where(User.username == username.lower())).first()
    if user is None:
        raise HTTPException(404, "No one with that username")
    return user


@router.get("/users", response_model=list[Profile])
def list_users(
    me: CurrentUser,
    q: str = "",
    session: Session = Depends(get_session),
) -> list[Profile]:
    """Everyone else, optionally filtered by part of their username."""
    stmt = select(User).where(User.id != me.id).order_by(User.username).limit(100)
    if q.strip():
        stmt = stmt.where(col(User.username).contains(q.strip().lower()))
    return [_profile(session, u, me) for u in session.exec(stmt).all()]


@router.get("/users/{username}", response_model=Profile)
def get_user(username: str, me: CurrentUser, session: Session = Depends(get_session)) -> Profile:
    return _profile(session, _user_by_name(session, username), me)


@router.put("/users/{username}/follow", response_model=Profile)
def follow(username: str, me: CurrentUser, session: Session = Depends(get_session)) -> Profile:
    user = _user_by_name(session, username)
    if user.id == me.id:
        raise HTTPException(400, "You can't follow yourself")
    if session.get(Follow, (me.id, user.id)) is None:
        session.add(Follow(follower_id=me.id, followee_id=user.id))
        session.commit()
    return _profile(session, user, me)


@router.delete("/users/{username}/follow", response_model=Profile)
def unfollow(username: str, me: CurrentUser, session: Session = Depends(get_session)) -> Profile:
    user = _user_by_name(session, username)
    row = session.get(Follow, (me.id, user.id))
    if row:
        session.delete(row)
        session.commit()
    return _profile(session, user, me)


# --- Posts ------------------------------------------------------------------------


class PostCreate(SQLModel):
    outfit_id: str
    caption: str = ""


class PostGarment(SQLModel):
    name: str
    category: str
    tags: dict[str, list[str]]
    image_url: str


class PostRead(SQLModel):
    id: str
    author: UserRead
    caption: str
    model_id: str
    image_url: str
    garments: list[PostGarment]
    likes: int
    liked_by_me: bool
    created_at: datetime


def _post_read(session: Session, post: Post, me: User) -> PostRead:
    author = session.get(User, post.user_id)
    likes = session.exec(
        select(func.count()).select_from(Like).where(Like.post_id == post.id)
    ).one()
    return PostRead(
        id=post.id,
        author=UserRead(id=author.id, username=author.username),
        caption=post.caption,
        model_id=post.model_id,
        image_url=f"/media/posts/{post.id}/{post.image_filename}",
        garments=[PostGarment(**g) for g in post.garments],
        likes=likes,
        liked_by_me=session.get(Like, (me.id, post.id)) is not None,
        created_at=post.created_at,
    )


@router.post("/posts", response_model=PostRead, status_code=201)
async def share_outfit(
    body: PostCreate, request: Request, me: CurrentUser, session: Session = Depends(get_session)
) -> PostRead:
    """Share a saved outfit: render its front view and post it to the feed.

    The post keeps copies of the render and the garment cut-outs, so it does
    not change when the outfit or the closet does.
    """
    settings = get_settings()
    outfit = session.get(Outfit, body.outfit_id)
    if outfit is None or outfit.owner_id != me.id:
        raise HTTPException(404, "Outfit not found")
    if not outfit.garment_ids:
        raise HTTPException(400, "Add some garments to the outfit before sharing it")
    spec = request.app.state.workflows.get(settings.outfit_workflow)
    if spec is None:
        raise HTTPException(503, f"Outfit workflow {settings.outfit_workflow!r} is not installed")

    layers = garment_layers(session, outfit.garment_ids, me)
    try:
        result = await run_outfit_preview(spec, outfit.model_id, "front", layers)
    except PipelineError as exc:
        raise HTTPException(502, f"Rendering failed at {exc}")

    post_id = uuid.uuid4().hex
    folder = settings.posts_dir / post_id
    folder.mkdir(parents=True)
    (folder / "look.png").write_bytes(result.image)
    garments: list[dict[str, Any]] = []
    for i, gid in enumerate(outfit.garment_ids):
        g = session.get(Garment, gid)
        name = f"garment-{i}.png"
        shutil.copyfile(settings.cutouts_dir / g.cutout_filename, folder / name)
        garments.append(
            {
                "name": g.name,
                "category": g.category,
                "tags": g.tags or {},
                "image_url": f"/media/posts/{post_id}/{name}",
            }
        )

    post = Post(
        id=post_id,
        user_id=me.id,
        outfit_id=outfit.id,
        caption=body.caption.strip()[:280],
        model_id=outfit.model_id,
        image_filename="look.png",
        garments=garments,
    )
    session.add(post)
    session.commit()
    session.refresh(post)
    return _post_read(session, post, me)


@router.get("/feed", response_model=list[PostRead])
def feed(
    me: CurrentUser,
    scope: Literal["following", "everyone", "mine"] = "following",
    user: str | None = Query(None, description="Only posts by this username"),
    before: datetime | None = Query(None, description="For the next page: created_at of the last post"),
    limit: int = Query(20, ge=1, le=50),
    session: Session = Depends(get_session),
) -> list[PostRead]:
    """Newest posts first. "following" is people you follow plus yourself."""
    stmt = select(Post).order_by(Post.created_at.desc()).limit(limit)
    if user:
        stmt = stmt.where(Post.user_id == _user_by_name(session, user).id)
    elif scope == "mine":
        stmt = stmt.where(Post.user_id == me.id)
    elif scope == "following":
        followed = select(Follow.followee_id).where(Follow.follower_id == me.id)
        stmt = stmt.where((Post.user_id == me.id) | col(Post.user_id).in_(followed))
    if before:
        stmt = stmt.where(Post.created_at < before)
    return [_post_read(session, p, me) for p in session.exec(stmt).all()]


def _post(session: Session, post_id: str) -> Post:
    post = session.get(Post, post_id)
    if post is None:
        raise HTTPException(404, "Post not found")
    return post


@router.delete("/posts/{post_id}", status_code=204)
def delete_post(post_id: str, me: CurrentUser, session: Session = Depends(get_session)) -> None:
    post = _post(session, post_id)
    if post.user_id != me.id:
        raise HTTPException(403, "You can only delete your own posts")
    for like in session.exec(select(Like).where(Like.post_id == post.id)).all():
        session.delete(like)
    session.delete(post)
    session.commit()
    shutil.rmtree(get_settings().posts_dir / post_id, ignore_errors=True)


@router.put("/posts/{post_id}/like", response_model=PostRead)
def like(post_id: str, me: CurrentUser, session: Session = Depends(get_session)) -> PostRead:
    post = _post(session, post_id)
    if session.get(Like, (me.id, post.id)) is None:
        session.add(Like(user_id=me.id, post_id=post.id))
        session.commit()
    return _post_read(session, post, me)


@router.delete("/posts/{post_id}/like", response_model=PostRead)
def unlike(post_id: str, me: CurrentUser, session: Session = Depends(get_session)) -> PostRead:
    post = _post(session, post_id)
    row = session.get(Like, (me.id, post.id))
    if row:
        session.delete(row)
        session.commit()
    return _post_read(session, post, me)
