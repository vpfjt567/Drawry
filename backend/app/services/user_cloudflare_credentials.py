"""사용자별 Cloudflare 자격 증명의 암호화 저장과 조회."""
import uuid

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.user_cloudflare_credential import UserCloudflareCredential


def _fernet() -> Fernet:
    key = settings.cloudflare_credentials_encryption_key.strip()
    if not key:
        raise AppError(
            "CLOUDFLARE_CREDENTIAL_ENCRYPTION_NOT_CONFIGURED",
            "개인 Cloudflare 키를 저장할 수 없어요. 서버 암호화 설정을 관리자에게 문의해 주세요.",
            status_code=503,
        )
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        raise AppError(
            "CLOUDFLARE_CREDENTIAL_ENCRYPTION_INVALID",
            "서버의 개인 키 암호화 설정을 확인해 주세요.",
            status_code=503,
        ) from None


def get_connection(db: Session, user_id: uuid.UUID) -> UserCloudflareCredential | None:
    return db.get(UserCloudflareCredential, user_id)


def get_credentials(db: Session, user_id: uuid.UUID) -> tuple[str, str] | None:
    record = get_connection(db, user_id)
    if record is None:
        return None
    try:
        token = _fernet().decrypt(record.api_token_ciphertext.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeEncodeError, UnicodeDecodeError):
        raise AppError(
            "CLOUDFLARE_CREDENTIAL_DECRYPT_FAILED",
            "저장된 Cloudflare 키를 읽지 못했어요. 키를 다시 등록해 주세요.",
            status_code=503,
        ) from None
    return record.account_id, token


def save_credentials(db: Session, user_id: uuid.UUID, account_id: str, api_token: str) -> None:
    ciphertext = _fernet().encrypt(api_token.encode("utf-8")).decode("ascii")
    record = get_connection(db, user_id)
    if record is None:
        record = UserCloudflareCredential(
            user_id=user_id,
            account_id=account_id,
            api_token_ciphertext=ciphertext,
        )
        db.add(record)
    else:
        record.account_id = account_id
        record.api_token_ciphertext = ciphertext
    db.commit()


def delete_credentials(db: Session, user_id: uuid.UUID) -> bool:
    record = get_connection(db, user_id)
    if record is None:
        return False
    db.delete(record)
    db.commit()
    return True
