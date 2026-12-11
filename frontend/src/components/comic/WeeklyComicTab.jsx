import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  createWeeklyComic,
  deleteWeeklyComic,
  getWeeklyComicJob,
  getWeeklyComicWeek,
  listWeeklyComics,
  updateWeeklyComicVisibility,
} from '../../api/weeklyComicApi.js';
import { useAlert, useConfirm } from '../AlertDialog.jsx';
import ComicGrid from './ComicGrid.jsx';

const STAGE_LABELS = {
  queued: '대기 중',
  analyzing: '일기 분석 중',
  composing: '장면 구성 중',
  generating: '만화 생성 중',
  validating: '그림 품질 확인 중',
  retrying: '품질 개선을 위해 다시 생성 중',
  saving: '저장 중',
  completed: '완료',
};

function addDays(dateText, days) {
  const date = new Date(`${dateText}T12:00:00`);
  date.setDate(date.getDate() + days);
  return date.toISOString().slice(0, 10);
}

function weekLabel(startDate, endDate) {
  return `${startDate.replaceAll('-', '.')} – ${endDate.replaceAll('-', '.')}`;
}

export default function WeeklyComicTab() {
  const showAlert = useAlert();
  const confirm = useConfirm();
  const [comics, setComics] = useState([]);
  const [week, setWeek] = useState(null);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState('');
  const selectedDate = week?.startDate;

  const refresh = useCallback(async (date) => {
    const [nextWeek, nextComics] = await Promise.all([getWeeklyComicWeek(date), listWeeklyComics()]);
    setWeek(nextWeek);
    setComics(nextComics);
    setError('');
    return nextWeek;
  }, []);

  useEffect(() => {
    let active = true;
    getWeeklyComicWeek()
      .then(async (initial) => {
        const nextComics = await listWeeklyComics();
        if (!active) return;
        setWeek(initial);
        setComics(nextComics);
        setError('');
      })
      .catch(() => active && setError('주간 만화를 불러오지 못했어요. 다시 시도해 주세요.'))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, []);

  useEffect(() => {
    const job = week?.job;
    if (!job || job.status === 'completed' || job.status === 'failed') return undefined;
    let active = true;
    const timer = window.setInterval(async () => {
      try {
        const updated = await getWeeklyComicJob(job.id);
        if (!active) return;
        if (updated.status === 'completed') {
          const next = await refresh(selectedDate);
          if (active) setWeek(next);
        } else if (updated.status === 'failed') {
          setWeek((current) => current ? { ...current, job: updated } : current);
          setError(updated.errorMessage || '만화 생성이 완료되지 않았어요. 설정과 연결 상태를 확인한 뒤 다시 시도해 주세요.');
        } else {
          setWeek((current) => current ? { ...current, job: updated } : current);
        }
      } catch (err) {
        if (err?.status === 404) {
          try {
            const next = await refresh(selectedDate);
            if (active) {
              setWeek(next);
              if (!next.job && !next.comic) {
                setError('만화 생성 작업 상태를 잃어버렸어요. 다시 요청해 주세요.');
              }
            }
          } catch {
            // 다음 폴링에서 다시 조회한다.
          }
        }
      }
    }, 2000);
    return () => { active = false; window.clearInterval(timer); };
  }, [week?.job?.id, week?.job?.status, selectedDate, refresh]);

  const canMoveForward = useMemo(() => {
    if (!week) return false;
    const thisMonday = new Date();
    thisMonday.setHours(12, 0, 0, 0);
    const day = (thisMonday.getDay() + 6) % 7;
    thisMonday.setDate(thisMonday.getDate() - day);
    return new Date(`${week.startDate}T12:00:00`) < thisMonday;
  }, [week]);

  async function moveWeek(days) {
    if (!week) return;
    setLoading(true);
    try {
      await refresh(addDays(week.startDate, days));
    } catch {
      setError('해당 주차를 불러오지 못했어요.');
    } finally {
      setLoading(false);
    }
  }

  async function start() {
    if (!week || starting || week.job?.status === 'processing' || week.job?.status === 'queued') return;
    setStarting(true);
    try {
      await createWeeklyComic(week.startDate);
      await refresh(week.startDate);
    } catch (err) {
      const message = err?.message ?? '한주만화를 시작하지 못했어요. 잠시 후 다시 시도해 주세요.';
      showAlert({ title: '만화를 만들 수 없어요', message });
    } finally {
      setStarting(false);
    }
  }

  async function changeVisibility(comic, visibility) {
    try {
      await updateWeeklyComicVisibility(comic.id, visibility);
      await refresh(selectedDate);
    } catch (err) {
      showAlert({ title: '공개 설정을 바꾸지 못했어요', message: err?.message ?? '잠시 후 다시 시도해 주세요.' });
    }
  }

  async function removeComic(comic) {
    const accepted = await confirm({
      title: '한주만화를 삭제할까요?',
      message: '만화와 저장된 이미지가 함께 삭제됩니다.',
      confirmLabel: '삭제하기',
      danger: true,
    });
    if (!accepted) return;
    try {
      await deleteWeeklyComic(comic.id);
      await refresh(selectedDate);
    } catch (err) {
      showAlert({ title: '삭제하지 못했어요', message: err?.message ?? '잠시 후 다시 시도해 주세요.' });
    }
  }

  const isRunning = week?.job?.status === 'queued' || week?.job?.status === 'processing';
  const shownComic = comics.find((comic) => comic.startDate === week?.startDate);

  return (
    <section aria-label="주간 만화">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-line bg-card px-4 py-4 sm:px-5">
        <div className="flex items-center gap-3">
          <button type="button" onClick={() => moveWeek(-7)} disabled={!week || loading} className="rounded-full px-3 py-2 text-ink hover:bg-slide disabled:opacity-40" aria-label="지난주">‹</button>
          <div className="min-w-[190px] text-center">
            <p className="font-semibold text-ink">{week ? weekLabel(week.startDate, week.endDate) : '불러오는 중'}</p>
            <p className="mt-1 text-sm text-ink-soft">일기 {week?.diaryCount ?? '–'}개</p>
          </div>
          <button type="button" onClick={() => moveWeek(7)} disabled={!canMoveForward || loading} className="rounded-full px-3 py-2 text-ink hover:bg-slide disabled:opacity-40" aria-label="다음주">›</button>
        </div>
        <button
          type="button"
          onClick={start}
          disabled={loading || starting || !week || week.diaryCount === 0 || isRunning}
          className="rounded-full bg-brown px-5 py-2.5 text-sm font-semibold text-white transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-45"
        >
          {starting ? '요청 중…' : isRunning ? (STAGE_LABELS[week.job.stage] ?? '만화 생성 중…') : shownComic ? '다시 만들기' : '한주만화 만들기'}
        </button>
      </div>
      {error && <p role="alert" className="mb-4 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-800">{error} <button type="button" onClick={() => refresh(selectedDate).catch(() => {})} className="ml-2 underline">다시 시도</button></p>}
      {isRunning && <p aria-live="polite" className="mb-4 text-center text-sm text-ink-soft">{STAGE_LABELS[week.job.stage] ?? '만화를 만드는 중이에요'} · 화면을 이동해도 작업은 계속됩니다.</p>}
      {/* 주간만화 출력 프롬프트  188~193 추후삭제*/}
      {week?.job?.finalPrompt && (
        <details className="mb-4 rounded-xl border border-line bg-card px-4 py-3">
          <summary className="cursor-pointer text-sm font-medium text-ink">생성에 사용한 프롬프트 보기</summary>
          <pre className="mt-3 max-h-96 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-white p-3 text-xs leading-relaxed text-ink-soft">{week.job.finalPrompt}</pre>
        </details>
      )}
      {loading ? <p className="flex min-h-[220px] items-center justify-center text-ink-soft">주간 만화를 불러오는 중…</p> : (
        <ComicGrid
          comics={comics}
          emptyMessage={week?.diaryCount ? '아직 만화가 없어요. 위 버튼으로 만들어 보세요.' : '아직 만화가 없어요. 일기를 작성하면 한주만화를 만들 수 있어요.'}
          onVisibilityChange={changeVisibility}
          onDelete={removeComic}
        />
      )}
    </section>
  );
}
