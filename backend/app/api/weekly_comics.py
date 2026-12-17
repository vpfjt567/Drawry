"""한주만화 작업, 조회 및 작성자 전용 관리 API."""

import uuid
from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_db_user
from backend.app.core.database import get_db
from backend.app.core.errors import AppError
from backend.app.models.user import User
from backend.app.schemas.weekly_comics import (
    WeeklyComicAnalysisRequest,
    WeeklyComicAnalysisResponse,
    WeeklyComicJobResponse,
    WeeklyComicListResponse,
    WeeklyComicRequest,
    WeeklyComicResponse,
    WeeklyComicVisibilityUpdate,
    WeeklyComicWeekResponse,
)
from backend.app.services import weekly_comic_service as service
from backend.app.services.weekly_comic_analyzer import WeeklyComicAnalysisError

router = APIRouter(prefix="/weekly-comics", tags=["weekly-comics"])
friend_router = APIRouter(prefix="/friends", tags=["weekly-comics"])


@router.get("", response_model=WeeklyComicListResponse)
def list_my_weekly_comics(
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> WeeklyComicListResponse:
    return WeeklyComicListResponse(items=service.list_my_comics(db, user.id))


@router.get("/week", response_model=WeeklyComicWeekResponse)
def read_week(
    background_tasks: BackgroundTasks,
    week_date: date | None = Query(default=None, alias="date", description="선택 주차의 기준 날짜"),
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> WeeklyComicWeekResponse:
    reference = week_date or service.default_week()[0]
    result = service.get_week_status(db, user.id, reference)
    job = result["job"]
    if job and job["status"] == "queued" and background_tasks is not None:
        background_tasks.add_task(service.run_weekly_comic_job, job["job_id"])
    return WeeklyComicWeekResponse(**result)


@router.post("/analysis", response_model=WeeklyComicAnalysisResponse)
def analyze_week(
    body: WeeklyComicAnalysisRequest,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> WeeklyComicAnalysisResponse:
    try:
        result = service.analyze_week_for_user(db, user.id, body.week_date)
    except WeeklyComicAnalysisError as error:
        code = "WEEKLY_COMIC_SUMMARY_MISSING" if "ai_summaries" in str(error) else "WEEKLY_COMIC_ANALYSIS_FAILED"
        status_code = 422 if code == "WEEKLY_COMIC_SUMMARY_MISSING" else 502
        raise AppError(code, str(error), status_code) from error
    return WeeklyComicAnalysisResponse(
        start_date=result["start_date"],
        end_date=result["end_date"],
        diary_count=result["diary_count"],
        analysis=result["analysis"],
        source_diaries=result["source_diaries"],
    )


@router.post("/jobs", response_model=WeeklyComicJobResponse, status_code=status.HTTP_202_ACCEPTED)
def start_weekly_comic_job(
    body: WeeklyComicRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> WeeklyComicJobResponse:
    job = service.create_or_resume_job(
        db, user, body.week_date, body.theme_id, body.visibility, body.analysis, body.source_diaries,
    )
    if job["status"] == "queued":
        background_tasks.add_task(service.run_weekly_comic_job, job["job_id"])
    return WeeklyComicJobResponse.model_validate(service._job_payload(job))


@router.post("/jobs/{job_id}/save", response_model=WeeklyComicResponse)
def save_weekly_comic_job(
    job_id: uuid.UUID,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> WeeklyComicResponse:
    return WeeklyComicResponse(**service.save_completed_job(db, user.id, job_id))


@router.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel_weekly_comic_job(
    job_id: uuid.UUID,
    user: User = Depends(get_current_db_user),
) -> Response:
    service.cancel_my_job(user.id, job_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/jobs/{job_id}", response_model=WeeklyComicJobResponse)
def read_weekly_comic_job(
    job_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> WeeklyComicJobResponse:
    job = service.get_my_job(db, user.id, job_id)
    if job["status"] == "queued":
        background_tasks.add_task(service.run_weekly_comic_job, job["job_id"])
    return WeeklyComicJobResponse.model_validate(service._job_payload(job))


@router.get("/jobs/{job_id}/panels/{panel_number}/image")
def read_weekly_comic_panel_image(
    job_id: uuid.UUID,
    panel_number: int,
    user: User = Depends(get_current_db_user),
):
    data, content_type_or_url = service.get_panel_image(user.id, job_id, panel_number)
    if data is None:
        return RedirectResponse(content_type_or_url)
    return Response(content=data, media_type=content_type_or_url, headers={"Cache-Control": "no-store"})


@router.post("/jobs/{job_id}/panels/{panel_number}/retry", response_model=WeeklyComicJobResponse,
            status_code=status.HTTP_202_ACCEPTED)
def retry_weekly_comic_panel(
    job_id: uuid.UUID,
    panel_number: int,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_db_user),
):
    service.queue_weekly_comic_panel_retry(user.id, job_id, panel_number)
    background_tasks.add_task(service.retry_weekly_comic_panel, user.id, job_id, panel_number)
    job = service.get_my_job(None, user.id, job_id)
    return WeeklyComicJobResponse.model_validate(service._job_payload(job))


@router.get("/{comic_id}", response_model=WeeklyComicResponse)
def read_my_comic(
    comic_id: uuid.UUID,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> WeeklyComicResponse:
    return WeeklyComicResponse(**service.signed_comic_for_display(db, service.get_my_comic(db, user.id, comic_id)))


@router.patch("/{comic_id}", response_model=WeeklyComicResponse)
def update_my_comic_visibility(
    comic_id: uuid.UUID,
    body: WeeklyComicVisibilityUpdate,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> WeeklyComicResponse:
    comic = service.update_visibility(db, service.get_my_comic(db, user.id, comic_id), body.visibility)
    response = service.signed_comic_for_display(db, comic)
    return WeeklyComicResponse(**response)


@router.delete("/{comic_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_comic(
    comic_id: uuid.UUID,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> Response:
    comic = service.get_my_comic(db, user.id, comic_id)
    if service.has_active_job(db, user.id, comic.start_date):
        raise AppError("WEEKLY_COMIC_IN_PROGRESS", "재생성 중인 만화는 삭제할 수 없습니다.", 409)
    service.delete_comic(db, comic)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@friend_router.get("/{friend_id}/weekly-comics", response_model=WeeklyComicListResponse)
def list_friend_weekly_comics(
    friend_id: uuid.UUID,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> WeeklyComicListResponse:
    return WeeklyComicListResponse(items=service.get_friend_comics(db, user.id, friend_id))


@friend_router.get("/{friend_id}/weekly-comics/{comic_id}", response_model=WeeklyComicResponse)
def read_friend_weekly_comic(
    friend_id: uuid.UUID,
    comic_id: uuid.UUID,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> WeeklyComicResponse:
    comic = service.get_friend_comic(db, user.id, friend_id, comic_id)
    return WeeklyComicResponse(**service.signed_comic_for_display(db, comic))
