"""사용자 조회·생성·수정 로직."""
from sqlalchemy.orm import Session

from backend.app.core.security import AuthUser
from backend.app.models.user import User

DEFAULT_NICKNAME = "드루어리 사용자"
NICKNAME_MAX_LENGTH = 30


def _pick(metadata: dict, *keys: str) -> str | None:
    """카카오·구글마다 이름이 다른 필드 중 처음으로 값이 있는 것을 고른다."""
    for key in keys:
        value = metadata.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _secure_url(url: str | None) -> str | None:
    """카카오는 프로필 사진을 http로 줄 때가 있다. https 사이트에서 막히지 않도록 https로 바꾼다."""
    if url and url.startswith("http://"):
        return "https://" + url[len("http://"):]
    return url


def get_or_create_user(db: Session, auth_user: AuthUser) -> tuple[User, bool]:
    """첫 로그인이면 users 행을 만든다. (user, 새로 만들었는지) 를 돌려준다."""
    user = db.get(User, auth_user.id)
    if user is not None:
        return user, False

    meta = auth_user.metadata
    nickname = _pick(meta, "name", "full_name", "nickname", "preferred_username") or DEFAULT_NICKNAME
    user = User(
        id=auth_user.id,
        nickname=nickname[:NICKNAME_MAX_LENGTH],
        email=auth_user.email,
        profile_image_url=_secure_url(_pick(meta, "avatar_url", "picture", "profile_image")),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user, True


def update_nickname(db: Session, user: User, nickname: str) -> User:
    user.nickname = nickname
    db.commit()
    db.refresh(user)
    return user
