"""일기 CRUD 및 저장 전 그림 미리보기 API. 모두 로그인 필수, 본인 일기만 접근 가능."""
import logging
import time
import uuid
from datetime import date
from types import SimpleNamespace
from uuid import uuid4

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_db_user
from backend.app.core.database import get_db
from backend.app.models.user import User
from backend.app.schemas.diaries import (
    DiaryCreate,
    DiaryDraftSave,
    DiaryCalendarItemResponse,
    DiaryCalendarResponse,
    DiaryImageStatusResponse,
    EmotionStatItem,
    EmotionStatsResponse,
    DiaryListResponse,
    DiaryResponse,
    DiaryUpdate,
)
from backend.app.core.errors import AppError
from backend.app.models.diary_analysis import DiaryAnalysisResult
from backend.app.models.diary import Diary
from backend.app.services import diary_draft_service, diary_service, image_pipeline
from backend.app.services.emotion_category import EMOTION_CATEGORIES, EMOTION_LABELS, to_emotion_category
from backend.app.services.storage_service import (
    StorageError,
    create_signed_image_url,
    create_signed_image_urls,
    delete_storage_object,
    upload_image_data_uri,
)

router = APIRouter(prefix="/diaries", tags=["diaries"])
logger = logging.getLogger(__name__)


class DiaryImagePreviewRequest(BaseModel):
    content: str = Field(min_length=1, max_length=1000)
    theme_id: int | None = Field(default=None, ge=1)
    previous_preview_id: str | None = None


class DiaryImagePreviewResponse(BaseModel):
    preview_id: str
    image_url: str | None = None
    image_data_uri: str | None = None
    used_keywords: list[str]
    remaining: int


@router.put("/draft", response_model=DiaryResponse)
def save_diary_draft(
    body: DiaryDraftSave,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> DiaryResponse:
    """작성 화면을 나갈 때 일기 원고를 draft 상태로 저장한다."""
    diary = diary_service.save_diary_draft(db, user.id, body)
    return DiaryResponse.model_validate(diary)


def _diary_response(
    diary,
    image_url: str | None = None,
    ai_review: str | None = None,
    image_url_resolved: bool = False,
    emotion: str | None = None,
    emotion_rate: int | None = None,
) -> DiaryResponse:
    response = DiaryResponse.model_validate(diary)
    if image_url is None and diary.img_url and not image_url_resolved:
        try:
            image_url = create_signed_image_url(diary.img_url)
        except StorageError:
            # Storage가 잠시 응답하지 않아도 일기 텍스트·목록은 계속 표시한다.
            image_url = None
    return response.model_copy(
        update={
            "image_url": image_url,
            "ai_review": ai_review,
            "emotion": emotion,
            "emotion_rate": emotion_rate,
            "emotion_category": to_emotion_category(emotion),
        }
    )


@router.get("/image-usage")
def read_image_usage(
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> dict:
    """로그인 사용자 기준 KST 오늘의 이미지 생성 횟수."""
    return diary_draft_service.get_image_usage(db, user.id)


@router.post("/image-preview", response_model=DiaryImagePreviewResponse)
def create_diary_image_preview(
    body: DiaryImagePreviewRequest,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> DiaryImagePreviewResponse:
    """저장 전 임시 이미지 생성. 일기·분석·이미지는 저장하지 않고 사용량만 기록한다."""
    if body.previous_preview_id:
        diary_draft_service.discard_image_draft(body.previous_preview_id, user.id)
    return DiaryImagePreviewResponse(
        **diary_draft_service.create_image_preview(db, user, body.content, body.theme_id)
    )


@router.delete("/image-preview/{preview_id}", status_code=status.HTTP_204_NO_CONTENT)
def discard_diary_image_preview(
    preview_id: str,
    user: User = Depends(get_current_db_user),
) -> Response:
    diary_draft_service.discard_image_draft(preview_id, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("", response_model=DiaryResponse, status_code=status.HTTP_201_CREATED)
def create_diary(
    body: DiaryCreate,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> DiaryResponse:
    """사용자가 저장을 누른 뒤에만 Storage와 DB에 일기·이미지를 보관한다.
    image_preview_id가 없으면 그림 없이 글만 저장한다. 이때도 AI 코멘트·감정 분석은 한다
    (그림 생성 횟수는 쓰지 않음). 분석에 실패해도 일기 원문은 저장한다.
    """
    draft = (
        diary_draft_service.get_image_draft(body.image_preview_id, user.id, body.content)
        if body.image_preview_id
        else None
    )
    # 글만 저장: 그림 없이 분석만. save_analysis가 draft.analysis를 읽으므로 같은 모양으로 넘긴다
    analysis_source = draft if draft is not None else SimpleNamespace(analysis=_analyze_text_only(body.content))
    existing_draft = db.scalar(
        select(Diary).where(
            Diary.user_id == user.id,
            Diary.diary_date == body.diary_date,
            Diary.status == "draft",
        )
    )
    diary_id = existing_draft.id if existing_draft is not None else uuid4()
    uploaded_path: str | None = None
    image_url: str | None = None

    try:
        if draft is None:
            img_url = None
        elif draft.image_data_uri:
            stored = upload_image_data_uri(
                draft.image_data_uri,
                object_path_prefix=f"diaries/{user.id}/{diary_id}",
            )
            uploaded_path = stored.storage_path
            image_url = stored.image_url
            img_url = stored.storage_path
        else:
            # USE_MOCK_IMAGE 개발 모드에서는 생성 API 대신 설정된 목업 주소를 쓴다.
            img_url = draft.image_url
            image_url = draft.image_url

        diary = diary_service.create_diary(
            db,
            user.id,
            body,
            diary_id=diary_id,
            img_url=img_url,
            image_draft=analysis_source,
        )
    except StorageError as error:
        raise AppError("IMAGE_STORAGE_FAILED", str(error), status_code=502) from error
    except Exception:
        db.rollback()
        if uploaded_path:
            try:
                delete_storage_object(uploaded_path)
            except StorageError as cleanup_error:
                logger.error("DB 저장 실패 후 이미지 정리 실패: error=%s", type(cleanup_error).__name__)
        raise

    if draft is not None:
        diary_draft_service.mark_image_draft_saved(body.image_preview_id, user.id)
    analysis = analysis_source.analysis
    return _diary_response(
        diary,
        image_url=image_url,
        ai_review=(analysis.ai_review if analysis else None),
        emotion=(analysis.emotion if analysis else None),
        emotion_rate=(analysis.emotion_rate if analysis else None),
    )


def _analyze_text_only(content: str):
    """글만 저장할 때의 AI 분석 (코멘트·감정·검색용). 실패하면 None → 일기는 분석 없이 저장된다.
    일기 본문은 로그에 남기지 않는다."""
    try:
        analysis, _safety_flag = image_pipeline._analyze(content)
        return analysis
    except Exception as error:
        logger.warning("글만 저장 - 일기 분석 실패: %s", getattr(error, "code", type(error).__name__))
        return None


@router.get("", response_model=DiaryListResponse)
def list_diaries(
    date_from: date | None = Query(default=None, alias="from", description="시작 날짜 (포함)"),
    date_to: date | None = Query(default=None, alias="to", description="끝 날짜 (포함)"),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> DiaryListResponse:
    """내 일기 목록 (최신 날짜 순)."""
    request_started = time.perf_counter()

    # COUNT + 일기 목록 SELECT
    diary_query_started = time.perf_counter()
    items, total = diary_service.list_my_diaries(db, user.id, date_from, date_to, page, size)
    diary_query_ms = (time.perf_counter() - diary_query_started) * 1000

    # AI 분석 결과 SELECT
    analysis_query_started = time.perf_counter()
    analyses = db.scalars(
        select(DiaryAnalysisResult).where(
            DiaryAnalysisResult.diary_id.in_([diary.id for diary in items])
        )
    ).all() if items else []
    analysis_query_ms = (time.perf_counter() - analysis_query_started) * 1000

    reviews_by_diary_id = {
        analysis.diary_id: (analysis.analyzed_data or {}).get("ai_review")
        for analysis in analyses
    }
    analysis_by_diary_id = {analysis.diary_id: analysis for analysis in analyses}

    image_sign_started = time.perf_counter()
    try:
        image_urls_by_path = create_signed_image_urls([diary.img_url for diary in items])
    except StorageError as error:
        logger.warning("일기 이미지 URL 일괄 발급 실패: %s", type(error).__name__)
        image_urls_by_path = {}
    image_sign_ms = (time.perf_counter() - image_sign_started) * 1000

    # 응답 객체 생성 및 이미지 서명 URL 처리
    response_started = time.perf_counter()
    response = DiaryListResponse(
        items=[
            _diary_response(
                diary,
                image_url=image_urls_by_path.get(diary.img_url),
                ai_review=reviews_by_diary_id.get(diary.id),
                image_url_resolved=True,
                emotion=getattr(analysis_by_diary_id.get(diary.id), "emotion", None),
                emotion_rate=getattr(analysis_by_diary_id.get(diary.id), "emotion_rate", None),
            )
            for diary in items
        ],
        page=page,
        size=size,
        total=total,
    )
    response_build_ms = (time.perf_counter() - response_started) * 1000

    logger.info(
        "diary_list_timing page=%s size=%s count=%s "
        "diary_query_ms=%.1f analysis_query_ms=%.1f image_sign_ms=%.1f "
        "response_build_ms=%.1f endpoint_ms=%.1f",
        page,
        size,
        len(items),
        diary_query_ms,
        analysis_query_ms,
        image_sign_ms,
        response_build_ms,
        (time.perf_counter() - request_started) * 1000,
    )
    return response


@router.get("/calendar", response_model=DiaryCalendarResponse)
def list_diary_calendar(
    date_from: date = Query(..., alias="from", description="조회 시작 날짜 (포함)"),
    date_to: date = Query(..., alias="to", description="조회 종료 날짜 (포함)"),
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> DiaryCalendarResponse:
    """달력 표시용: 지정 기간의 날짜·제목·이미지 주소만 조회한다."""
    if date_from > date_to:
        raise AppError("INVALID_DATE_RANGE", "조회 시작일은 종료일보다 늦을 수 없습니다.", 422)

    query_started = time.perf_counter()
    rows = diary_service.list_my_diary_calendar(db, user.id, date_from, date_to)
    query_ms = (time.perf_counter() - query_started) * 1000
    image_sign_started = time.perf_counter()
    try:
        image_urls_by_path = create_signed_image_urls([row.img_url for row in rows])
    except StorageError as error:
        logger.warning("달력 이미지 URL 일괄 발급 실패: %s", type(error).__name__)
        image_urls_by_path = {}
    image_sign_ms = (time.perf_counter() - image_sign_started) * 1000

    logger.info(
        "diary_calendar_timing from=%s to=%s count=%s db_query_ms=%.1f image_sign_ms=%.1f",
        date_from,
        date_to,
        len(rows),
        query_ms,
        image_sign_ms,
    )

    return DiaryCalendarResponse(
        items=[
            DiaryCalendarItemResponse(
                id=row.id,
                diary_date=row.diary_date,
                title=row.title,
                status=row.status,
                image_url=image_urls_by_path.get(row.img_url),
            )
            for row in rows
        ]
    )


@router.get("/emotion-stats", response_model=EmotionStatsResponse)
def get_emotion_stats(
    month: str | None = Query(
        default=None,
        pattern=r"^\d{4}-(0[1-9]|1[0-2])$",
        description="조회할 달 'YYYY-MM' (생략하면 이번 달)",
    ),
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> EmotionStatsResponse:
    """마이페이지 '이달의 감정': 그 달에 쓴 내 일기의 감정을 드로리 표정 7가지로 묶어 센다.
    임시저장 일기와 AI 분석이 없는 일기는 세지 않는다. DB는 읽기만 한다.
    """
    if month is None:
        month = date.today().strftime("%Y-%m")
    year, month_number = (int(part) for part in month.split("-"))
    date_from = date(year, month_number, 1)
    date_to = date(year + (month_number == 12), month_number % 12 + 1, 1)  # 다음 달 1일 (미포함)

    emotions = db.scalars(
        select(DiaryAnalysisResult.emotion)
        .join(Diary, Diary.id == DiaryAnalysisResult.diary_id)
        .where(
            Diary.user_id == user.id,
            Diary.status != "draft",
            Diary.diary_date >= date_from,
            Diary.diary_date < date_to,
        )
    ).all()

    counts = {category: 0 for category in EMOTION_CATEGORIES}
    for emotion in emotions:
        counts[to_emotion_category(emotion)] += 1

    total = sum(counts.values())
    # 같은 개수면 EMOTION_CATEGORIES 순서(기쁨 → 슬픔 → ...)가 앞선다
    top_category = max(EMOTION_CATEGORIES, key=lambda category: counts[category]) if total else None
    return EmotionStatsResponse(
        month=month,
        total=total,
        top_category=top_category,
        items=[
            EmotionStatItem(category=category, label=EMOTION_LABELS[category], count=counts[category])
            for category in EMOTION_CATEGORIES
        ],
    )


@router.get("/{diary_id}", response_model=DiaryResponse)
def read_diary(
    diary_id: uuid.UUID,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> DiaryResponse:
    diary = diary_service.get_my_diary(db, user.id, diary_id)
    analysis = db.scalar(
        select(DiaryAnalysisResult).where(DiaryAnalysisResult.diary_id == diary.id)
    )
    return _diary_response(
        diary,
        ai_review=(analysis.analyzed_data or {}).get("ai_review") if analysis else None,
        emotion=analysis.emotion if analysis else None,
        emotion_rate=analysis.emotion_rate if analysis else None,
    )


@router.patch("/{diary_id}", response_model=DiaryResponse)
def update_diary(
    diary_id: uuid.UUID,
    body: DiaryUpdate,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> DiaryResponse:
    """본문·글꼴·공개 범위와 필요하면 그림을 수정한다. 날짜는 바꿀 수 없다."""
    diary = diary_service.get_my_diary(db, user.id, diary_id)
    previous_img_url = diary.img_url
    draft = None
    uploaded_path: str | None = None
    image_url: str | None = None

    if body.image_preview_id:
        draft = diary_draft_service.get_image_draft(
            body.image_preview_id,
            user.id,
            body.content if body.content is not None else diary.content,
        )

    try:
        if draft is not None:
            if draft.image_data_uri:
                stored = upload_image_data_uri(
                    draft.image_data_uri,
                    object_path_prefix=f"diaries/{user.id}/{diary.id}",
                )
                uploaded_path = stored.storage_path
                image_url = stored.image_url
                img_url = stored.storage_path
            else:
                img_url = draft.image_url
                image_url = draft.image_url
        else:
            img_url = None

        diary = diary_service.update_diary(
            db,
            diary,
            body,
            img_url=img_url,
            image_draft=draft,
        )
    except StorageError as error:
        db.rollback()
        if uploaded_path:
            try:
                delete_storage_object(uploaded_path)
            except StorageError as cleanup_error:
                logger.error("일기 수정 이미지 업로드 실패 후 정리 실패: error=%s", type(cleanup_error).__name__)
        if draft is not None:
            try:
                diary_draft_service.refund_image_draft_usage(db, draft)
            except Exception:
                logger.exception("일기 수정 이미지 생성 횟수 환불 실패: diary_id=%s", diary.id)
        raise AppError("IMAGE_STORAGE_FAILED", str(error), status_code=502) from error
    except Exception:
        db.rollback()
        if uploaded_path:
            try:
                delete_storage_object(uploaded_path)
            except StorageError as cleanup_error:
                logger.error("일기 수정 실패 후 이미지 정리 실패: error=%s", type(cleanup_error).__name__)
        if draft is not None:
            try:
                diary_draft_service.refund_image_draft_usage(db, draft)
            except Exception:
                logger.exception("일기 수정 이미지 생성 횟수 환불 실패: diary_id=%s", diary.id)
        raise

    if draft is not None:
        diary_draft_service.mark_image_draft_saved(body.image_preview_id, user.id)
        if previous_img_url and previous_img_url != diary.img_url and not previous_img_url.startswith(("http://", "https://", "data:")):
            try:
                delete_storage_object(previous_img_url)
            except StorageError as cleanup_error:
                logger.error("새 그림 저장 후 이전 이미지 정리 실패: error=%s", type(cleanup_error).__name__)
    elif body.remove_image and previous_img_url and not previous_img_url.startswith(("http://", "https://", "data:")):
        # 텍스트 일기로 바꾼 뒤(저장 성공 후) Storage에 남은 그림 파일을 지운다. 실패해도 일기 저장은 유지
        try:
            delete_storage_object(previous_img_url)
        except StorageError as cleanup_error:
            logger.error("그림 삭제 후 Storage 정리 실패: error=%s", type(cleanup_error).__name__)

    analysis = db.scalar(
        select(DiaryAnalysisResult).where(DiaryAnalysisResult.diary_id == diary.id)
    )
    return _diary_response(
        diary,
        image_url=image_url,
        ai_review=(analysis.analyzed_data or {}).get("ai_review") if analysis else None,
        emotion=analysis.emotion if analysis else None,
        emotion_rate=analysis.emotion_rate if analysis else None,
    )


@router.delete("/{diary_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_diary(
    diary_id: uuid.UUID,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> Response:
    diary = diary_service.get_my_diary(db, user.id, diary_id)
    diary_service.delete_diary(db, diary)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{diary_id}/image", response_model=DiaryImageStatusResponse)
def read_diary_image_status(
    diary_id: uuid.UUID,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> DiaryImageStatusResponse:
    """그림 상태 조회 (폴링용). done/failed가 될 때까지 2~3초 간격으로 호출한다."""
    diary = diary_service.get_my_diary(db, user.id, diary_id)
    from backend.app.schemas.diaries import DiaryImageStatusResponse

    return DiaryImageStatusResponse.model_validate(diary_service.to_image_status(diary))


@router.post(
    "/{diary_id}/image/retry",
    response_model=DiaryImageStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def retry_diary_image(
    diary_id: uuid.UUID,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> DiaryImageStatusResponse:
    """기존 일기 수정·이미지 교체 기능은 이번 작성 작업 범위에서 제외한다."""
    diary_service.get_my_diary(db, user.id, diary_id)
    raise AppError(
        "IMAGE_RETRY_NOT_SUPPORTED",
        "저장된 일기의 그림 다시 생성은 아직 지원하지 않습니다.",
        status_code=409,
    )
