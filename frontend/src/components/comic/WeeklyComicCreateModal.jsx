import { useEffect, useMemo, useRef, useState } from 'react';
import { listDiaryCalendar, listDiaryThemes } from '../../api/diaryApi.js';
import {
  analyzeWeeklyComic,
  createWeeklyComic,
  getWeeklyComicJob,
  getWeeklyComicWeek,
  listWeeklyComics,
  saveWeeklyComic,
} from '../../api/weeklyComicApi.js';
import { addDays, addMonths, formatDateRange, getCalendarDays, startOfWeek, todayKey, toMonthKey, WEEKDAYS, weekendTextClass } from '../../utils/date.js';
import { ChevronLeftIcon, ChevronRightIcon, CloseIcon, PencilIcon, TextLinesIcon } from '../icons.jsx';
import { themeIcon } from '../../utils/themeIcons.js';

const STAGES = {
  queued: '생성을 준비하고 있어요…',
  composing: '그림 구성을 준비하고 있어요…',
  generating: '이번 주의 이야기를 그림으로 그리고 있어요…',
  validating: '만화를 마무리하고 있어요…',
  retrying: '그림을 그리고 있어요…',
  completed: '완성했어요!',
};

const delay = (ms) => new Promise((resolve) => window.setTimeout(resolve, ms));

export default function WeeklyComicCreateModal({ open, initialDate, initialVisibility = true, analyzeImmediately = false, onClose, onSaved }) {
  const dialogRef = useRef(null);
  const requestVersion = useRef(0);
  const activeJobId = useRef(null);
  const [step, setStep] = useState('calendar');
  const [month, setMonth] = useState(toMonthKey(initialDate || todayKey()));
  const [selectedDate, setSelectedDate] = useState('');
  const [diaries, setDiaries] = useState([]);
  const [savedWeeks, setSavedWeeks] = useState(null);
  const [savedWeeksError, setSavedWeeksError] = useState('');
  const [savedWeeksRetry, setSavedWeeksRetry] = useState(0);
  const [calendarLoading, setCalendarLoading] = useState(false);
  const [analysis, setAnalysis] = useState(null);
  const [sourceDiaries, setSourceDiaries] = useState([]);
  const [analyzedDiaryCount, setAnalyzedDiaryCount] = useState(0);
  const [analysisRetry, setAnalysisRetry] = useState(0);
  const [themes, setThemes] = useState([]);
  const [themesLoading, setThemesLoading] = useState(false);
  const [themesError, setThemesError] = useState('');
  const [themeId, setThemeId] = useState(null);
  const [visibility, setVisibility] = useState(true);
  const [job, setJob] = useState(null);
  const [previewUrl, setPreviewUrl] = useState('');
  const [analyzing, setAnalyzing] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const days = useMemo(() => getCalendarDays(month), [month]);
  const diaryByDate = useMemo(() => new Map(diaries.map((diary) => [diary.date, diary])), [diaries]);
const weekCounts = useMemo(() => {
  const counts = new Map();

  for (const diary of diaries) {
    if (diary.status !== 'completed') continue;

    const monday = startOfWeek(diary.date);
    counts.set(monday, (counts.get(monday) || 0) + 1);
  }

  return counts;
}, [diaries]);
  const selectedMonday = selectedDate ? startOfWeek(selectedDate) : '';
  const selectedSunday = selectedMonday ? addDays(selectedMonday, 6) : '';
  const selectedCount = selectedMonday ? weekCounts.get(selectedMonday) || 0 : 0;
  const monthTitle = `${Number(month.slice(5))}월`;
  const currentMonth = toMonthKey(todayKey());

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  useEffect(() => () => {
    requestVersion.current += 1;
  }, []);

  useEffect(() => {
    if (!open || analyzeImmediately) return undefined;
    let active = true;
    setSavedWeeks(null);
    setSavedWeeksError('');
    listWeeklyComics()
      .then((items) => active && setSavedWeeks(new Set(items.map((comic) => comic.startDate))))
      .catch(() => active && setSavedWeeksError('저장된 한주만화를 확인하지 못했어요. 다시 시도해 주세요.'));
    return () => { active = false; };
  }, [open, analyzeImmediately, savedWeeksRetry]);

  useEffect(() => {
    if (!open) return undefined;
    setMonth(toMonthKey(initialDate || todayKey()));
    setSelectedDate('');
    setAnalysisRetry(0);
    setStep('calendar');
    setAnalysis(null);
    setSourceDiaries([]);
    setAnalyzedDiaryCount(0);
    setThemeId(null);
    setVisibility(initialVisibility);
    setJob(null);
    setPreviewUrl('');
    setError('');
    setThemesError('');
    setAnalyzing(false);
    setGenerating(false);
    setSaving(false);
    let active = true;
    setThemesLoading(true);
    listDiaryThemes()
      .then((items) => active && setThemes(items))
      .catch((err) => active && setThemesError(err?.message || '테마를 불러오지 못했어요.'))
      .finally(() => active && setThemesLoading(false));
    return () => { active = false; };
  }, [open, initialDate, initialVisibility]);

  useEffect(() => {
    if (!open || !analyzeImmediately || !initialDate) return undefined;
    let active = true;
    setSelectedDate(initialDate);
    setAnalyzing(true);
    setError('');
    (async () => {
      try {
        if (await restoreWeek(initialDate) || !active) return;
        const version = requestVersion.current;
        const result = await analyzeWeeklyComic(initialDate);
        if (!active || requestVersion.current !== version) return;
        setAnalysis(result.analysis);
        setSourceDiaries(result.sourceDiaries);
        setAnalyzedDiaryCount(result.diaryCount);
        setSelectedDate(result.startDate);
        setStep('setup');
      } catch (err) {
        if (active) setError(err?.message || '이번 주 일기를 분석하지 못했어요. 다시 시도해 주세요.');
      } finally {
        if (active) setAnalyzing(false);
      }
    })();
    return () => { active = false; };
  }, [open, analyzeImmediately, initialDate, analysisRetry]);

  useEffect(() => {
    if (!open || step !== 'calendar' || days.length === 0) return undefined;
    let active = true;
    setCalendarLoading(true);
    listDiaryCalendar(addDays(days[0].key, -6), addDays(days[days.length - 1].key, 6))
      .then((items) => active && setDiaries(items))
      .catch((err) => active && setError(err?.message || '달력 일기를 불러오지 못했어요.'))
      .finally(() => active && setCalendarLoading(false));
    return () => { active = false; };
  }, [open, step, days]);

  function close() {
    if (saving) return;
    requestVersion.current += 1;
    activeJobId.current = null;
    onClose();
  }

  async function restoreWeek(date) {
    const version = ++requestVersion.current;
    try {
      const week = await getWeeklyComicWeek(date);
      if (requestVersion.current !== version) return false;
      if (week.comic && !analyzeImmediately) {
        setSavedWeeks((previous) => new Set([...(previous || []), week.startDate]));
        setSelectedDate('');
        setError('이미 한주만화가 있는 주예요. 다른 주를 선택해 주세요.');
        return true;
      }
      if (requestVersion.current !== version || !week.job || !['queued', 'processing', 'partial', 'failed', 'completed'].includes(week.job.status)) return false;
      let current = await getWeeklyComicJob(week.job.id);
      if (requestVersion.current !== version) return;
      activeJobId.current = current.id;
      setSelectedDate(week.startDate || date);
      setJob(current);
      if (current.sceneJson) setAnalysis(current.sceneJson);
      setAnalyzedDiaryCount(week.diaryCount || 0);
      if (current.status === 'completed') {
        const image = current.imageDataUri || current.imageUrl;
        if (!image) return false;
        setPreviewUrl(image);
        setStep('preview');
        return true;
      }
      if (current.status === 'partial' || current.status === 'failed') {
        setStep('generating');
        return true;
      }
      setStep('generating');
      setGenerating(true);
      while (current.status === 'queued' || current.status === 'processing') {
        await delay(1600);
        if (requestVersion.current !== version) return;
        current = await getWeeklyComicJob(current.id);
        setJob(current);
      }
      if (requestVersion.current !== version) return;
      if (current.status === 'failed') {
        setStep('generating');
        return true;
      }
      if (current.status === 'partial') {
        if (current.sceneJson) setAnalysis(current.sceneJson);
        setStep('generating');
        return true;
      }
      if (current.sceneJson) setAnalysis(current.sceneJson);
      const image = current.imageDataUri || current.imageUrl;
      if (image) {
        setPreviewUrl(image);
        setStep('preview');
        return true;
      }
      return false;
    } catch {
      // The user can still select the week and start a fresh analysis if restore fails.
      return false;
    } finally {
      if (requestVersion.current === version) setGenerating(false);
    }
  }

  async function analyze() {
    if (!selectedDate || selectedCount < 2 || analyzing || (!analyzeImmediately && (!savedWeeks || savedWeeks.has(selectedMonday)))) return;
    setAnalyzing(true);
    const version = ++requestVersion.current;
    setError('');
    try {
      const result = await analyzeWeeklyComic(selectedDate);
      if (requestVersion.current !== version) return;
      setAnalysis(result.analysis);
      setSourceDiaries(result.sourceDiaries);
      setAnalyzedDiaryCount(result.diaryCount);
      setSelectedDate(result.startDate);
      setStep('setup');
    } catch (err) {
      setError(err?.message || '이번 주 일기를 분석하지 못했어요. 다시 시도해 주세요.');
    } finally {
      setAnalyzing(false);
    }
  }

  async function generate() {
    if (!analysis || !themeId || generating || analyzedDiaryCount < 2) return;
    const version = ++requestVersion.current;
    setGenerating(true);
    setError('');
    setStep('generating');
    try {
      const created = await createWeeklyComic({
        date: selectedMonday,
        themeId,
        visibility,
        analysis,
        sourceDiaries,
      });
      if (requestVersion.current !== version) {
        return;
      }
      activeJobId.current = created.id;
      setJob(created);
      let current = created;
      while (current.status === 'queued' || current.status === 'processing') {
        await delay(1600);
        if (requestVersion.current !== version) return;
        current = await getWeeklyComicJob(created.id);
        setJob(current);
      }
      if (requestVersion.current !== version) return;
      if (current.status === 'failed') {
        setStep('generating');
        return;
      }
      if (current.status === 'partial') {
        setStep('generating');
        return;
      }
      const image = current.imageDataUri || current.imageUrl;
      if (!image) throw new Error('생성 결과 이미지를 받지 못했어요. 다시 그려 주세요.');
      setPreviewUrl(image);
      setStep('preview');
    } catch (err) {
      if (requestVersion.current === version) {
        setError(err?.message || '그림 생성에 실패했어요. 다시 시도해 주세요.');
        setStep('setup');
      }
    } finally {
      if (requestVersion.current === version) setGenerating(false);
    }
  }

  async function save() {
    if (!job?.id || saving) return;
    setSaving(true);
    setError('');
    try {
      const comic = await saveWeeklyComic(job.id);
      activeJobId.current = null;
      onSaved(comic);
      close();
    } catch (err) {
      setError(err?.message || '저장하지 못했어요. 다시 시도해 주세요.');
    } finally {
      setSaving(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="weekly-create-title"
      className="app-dialog m-auto max-h-[92vh] w-[calc(100%-24px)] max-w-[900px] overflow-y-auto rounded-[20px] border border-line bg-card p-0 text-ink shadow-[0_12px_40px_rgba(59,42,32,0.18)]"
      onClose={() => { if (!dialogRef.current?.open) close(); }}
      onCancel={(event) => { event.preventDefault(); if (!saving) close(); }}
      onClick={(event) => { if (event.target === event.currentTarget && !saving) close(); }}
    >
      <div className="p-5 sm:p-8">
        <header className="flex items-start justify-between gap-4">
          <div>
            <p className="mb-1 text-xs font-extrabold tracking-[.12em] text-brown">WEEKLY COMIC</p>
            <h2 id="weekly-create-title" className="font-serif text-[22px] font-bold sm:text-[26px]">
              {step === 'calendar' ? '만들 주간을 선택해 주세요' : step === 'setup' ? '이번 주의 장면을 확인해 주세요' : step === 'preview' ? '한주만화 미리보기' : '한주만화를 만들고 있어요'}
            </h2>
          </div>
          <button type="button" onClick={close} disabled={saving} aria-label="닫기" className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full hover:bg-slide disabled:opacity-40">
            <CloseIcon className="h-6 w-6" />
          </button>
        </header>

        {step === 'calendar' && (
          <>
            <div className="mt-6 flex items-center justify-between">
              <button type="button" onClick={() => setMonth(addMonths(month, -1))} aria-label="이전 달" className="rounded-full p-2 hover:bg-slide"><ChevronLeftIcon className="h-5 w-5" /></button>
              <h3 className="font-serif text-xl font-bold">{Number(month.slice(0, 4))}년 {monthTitle}</h3>
              <button type="button" onClick={() => setMonth(addMonths(month, 1))} disabled={month >= currentMonth} aria-label="다음 달" className="rounded-full p-2 hover:bg-slide disabled:opacity-40"><ChevronRightIcon className="h-5 w-5" /></button>
            </div>
            <div className="mt-4 grid grid-cols-7 text-center text-sm text-ink-soft">
              {WEEKDAYS.map((day, index) => <div key={day} className={`py-2 font-semibold ${weekendTextClass(index)}`}>{day}</div>)}
              {days.map(({ key, day, inMonth }) => {
                const monday = startOfWeek(key);
                const count = weekCounts.get(monday) || 0;
                const alreadySaved = savedWeeks?.has(monday) ?? false;
                const selected = selectedDate === key;
                const inSelectedWeek = selectedMonday && monday === selectedMonday;
                const diary = diaryByDate.get(key);
                return (
                  <button
                    key={key}
                    type="button"
                    disabled={count < 2 || key > todayKey() || !savedWeeks || alreadySaved}
                    onClick={() => { setSelectedDate(key); setError(''); restoreWeek(key); }}
                    aria-label={`${key}, 해당 주 저장 완료 일기 ${count}개${alreadySaved ? ', 한주만화 있음' : count < 2 ? ', 선택 불가' : ''}`}
                    aria-pressed={selected}
                    className={`relative flex min-h-[76px] flex-col items-center justify-start gap-1 border-y border-transparent py-1 text-sm transition disabled:cursor-default disabled:opacity-35 ${inSelectedWeek ? 'border-y-[#f0c7b4] bg-[#fbede5]' : ''} ${selected ? 'z-[1] rounded-lg bg-[#a95e3d] text-white shadow-sm disabled:opacity-100' : 'hover:bg-slide'} ${!inMonth ? 'opacity-55' : ''}`}
                  >
                    <span className={selected ? '' : weekendTextClass(key)}>{day}</span>
{diary?.status === 'draft' ? (
  <span
    className="flex h-9 w-9 items-center justify-center rounded-md"
    style={{ backgroundColor: 'var(--color-slide)' }}
  >
    <PencilIcon className="h-4 w-4 text-ink-soft opacity-75" strokeWidth={1.6} />
  </span>
) : diary?.imageUrl ? (
  <img src={diary.imageUrl} alt="" className="h-9 w-9 rounded-md object-cover" />
) : diary ? (
  <span
    className="flex h-9 w-9 items-center justify-center rounded-md"
    style={{ backgroundColor: 'var(--color-slide)' }}
  >
    <TextLinesIcon className="h-5 w-5 text-ink" strokeWidth={1.8} />
  </span>
) : null}
                  </button>
                );
              })}
            </div>
            {calendarLoading && <p className="mt-3 text-center text-sm text-ink-soft">일기 달력을 불러오는 중…</p>}
            {savedWeeksError && <p role="alert" className="mt-3 text-sm text-red-800">{savedWeeksError} <button type="button" onClick={() => setSavedWeeksRetry((value) => value + 1)} className="underline">다시 시도</button></p>}
            {error && <p role="alert" className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{error} {analyzeImmediately && <button type="button" onClick={() => setAnalysisRetry((value) => value + 1)} className="ml-2 underline">다시 분석</button>}</p>}
            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-[#f6f0e8] px-4 py-3">
              <p className="text-sm text-ink-soft">{selectedCount >= 2 ? `${formatDateRange(selectedMonday, selectedSunday)} · 일기 ${selectedCount}개` : '일기가 2개 이상인 주를 선택해 주세요.'}</p> 
              
              <button type="button" onClick={analyze} disabled={selectedCount < 2 || analyzing || calendarLoading} className="rounded-full bg-brown px-6 py-2.5 text-sm font-semibold text-white disabled:opacity-45">
                {analyzing ? <span className="inline-flex items-center gap-2"><span className="h-4 w-4 animate-spin rounded-full border-2 border-white/50 border-t-white" />이번 주 이야기를 정리하고 있어요…</span> : '다음'}
              </button>
            </div>
            <p className="mt-3 text-xs text-ink-soft color-[#8a8a8a]">*이미 그림이 생성된 한주만화는 다시 그리기 기능을 이용해주세요*</p>
          </>
        )}

        {step === 'setup' && analysis && (
          <>
            <p className="mt-3 text-sm text-ink-soft">{formatDateRange(selectedMonday, selectedSunday)} · 일기 {analyzedDiaryCount || selectedCount}개</p>
            <div className="mt-5 grid grid-cols-2 gap-2 overflow-hidden rounded-xl border border-line bg-white">
              {analysis.panels.map((panel) => (
                <div key={panel.panel_number} className="min-h-[112px] border border-line bg-[#fffdf9] p-3 sm:p-4">
                  <p className="mb-2 text-xs font-bold text-brown">{panel.panel_number}컷</p>
                  <p className="text-sm leading-relaxed sm:text-base">{panel.display_summary}</p>
                </div>
              ))}
            </div>

            <section className="mt-6">
              <div className="flex items-center justify-between gap-3">
                <div><p className="mb-1 text-xs font-extrabold tracking-[.12em] text-brown">STEP 1</p><h3 className="font-semibold">그림을 그리는 재료를 선택하세요</h3></div>
                <span className="rounded-full bg-[#edf3ef] px-3 py-1 text-xs font-medium text-[#547465]">하나만 선택</span>
              </div>
              {themesLoading ? <p className="py-6 text-center text-sm text-ink-soft">테마 목록을 불러오는 중…</p> : themesError ? <p role="alert" className="py-4 text-sm text-red-700">{themesError}</p> : (
                <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-5">
                  {themes.map((theme) => (
                    <label key={theme.id} className="cursor-pointer">
                      <input type="radio" name="weekly-theme" value={theme.id} checked={themeId === theme.id} onChange={() => setThemeId(theme.id)} className="peer sr-only" />
                      <span className="flex min-h-[96px] flex-col items-center justify-center gap-2 rounded-[14px] border border-[#e4ddd4] bg-white p-3 text-center transition hover:border-brown peer-checked:border-brown peer-checked:bg-[#fbede5] peer-checked:text-[#8d472b] peer-checked:shadow-[0_0_0_1px_#a95e3d] peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-brown">
                        <span aria-hidden="true" className="text-2xl">{themeIcon(theme.img_type)}</span>
                        <strong className="text-sm">{theme.img_type}</strong>
                      </span>
                    </label>
                  ))}
                </div>
              )}
            </section>

            <div className="mt-5 flex items-center justify-between rounded-xl bg-[#f8f5f0] px-4 py-3">
              <div><p className="font-semibold">친구에게 공개</p><p className="text-xs text-ink-soft">내 친구가 이 만화를 볼 수 있어요.</p></div>
              <button type="button" role="switch" aria-checked={visibility} aria-label="친구에게 공개" onClick={() => setVisibility((value) => !value)} className={`relative h-7 w-12 rounded-full transition ${visibility ? 'bg-brown' : 'bg-[#c9c1b8]'}`}>
                <span className={`absolute top-1 h-5 w-5 rounded-full bg-white transition ${visibility ? 'left-6' : 'left-1'}`} />
              </button>
            </div>
            {error && <p role="alert" className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
            <div className="mt-6 flex justify-between gap-3">
              <button type="button" onClick={() => { setStep('calendar'); setError(''); }} className="rounded-full border border-line bg-white px-5 py-2.5 text-sm">이전</button>
              <button type="button" onClick={() => generate()} disabled={!themeId || themesLoading || generating || analyzedDiaryCount < 2} className="rounded-full bg-brown px-6 py-2.5 text-sm font-semibold text-white disabled:opacity-45">생성하기</button>
            </div>
          </>
        )}

        {step === 'generating' && (
          <div className="mt-5">
            {['failed', 'partial'].includes(job?.status) ? (
              <div className="flex min-h-[420px] flex-col items-center justify-center px-4 text-center">
                <p role="alert" className="font-semibold text-red-700">{job.errorMessage || '한주만화 생성에 실패했어요.'}</p>
                <p className="mt-2 text-sm text-ink-soft">완성된 4컷 이미지는 아직 표시되지 않아요.</p>
                <div className="mt-5 flex flex-wrap justify-center gap-2">
                  <button type="button" onClick={() => generate()} disabled={generating || !themeId} className="rounded-full bg-brown px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-45">4컷 모두 다시 생성</button>
                  <button type="button" onClick={() => { setStep('setup'); setError(''); }} disabled={generating} className="rounded-full border border-line bg-white px-5 py-2.5 text-sm">장면과 테마 확인</button>
                </div>
              </div>
            ) : (
              <div className="flex min-h-[420px] flex-col items-center justify-center px-4 text-center">
                <img src="/img/drori-loading.svg" alt="드로리가 한주만화를 그리고 있어요" className="h-[220px] w-[247px] object-contain" />
                <p aria-live="polite" className="mt-4 text-lg font-bold text-brown">이번 주의 이야기를 그림으로 그리고 있어요!</p>
                <p className="mt-2 text-sm text-ink-soft">잠시만 기다려 주세요. 4컷 만화가 완성되면 보여드릴게요.</p>
                <p className="mt-3 text-xs text-ink-soft">{STAGES[job?.stage] || '생성을 준비하고 있어요…'}</p>
              </div>
            )}
          </div>
        )}

        {step === 'preview' && (
          <>
            <div className="mx-auto mt-5 aspect-square w-full max-w-[680px] overflow-hidden rounded-xl bg-slide">
              <img src={previewUrl} alt="생성된 한주만화 미리보기" className="h-full w-full object-contain" />
            </div>
            <section className="mt-4 rounded-xl bg-[#f6f0e8] p-4">
              <h3 className="font-semibold text-brown">이번 주 이야기</h3>
              <p className="mt-1 text-sm leading-relaxed">{analysis?.summary}</p>
            </section>
            {error && <p role="alert" className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
            <div className="mt-5 flex flex-wrap justify-end gap-2">
              <button type="button" onClick={() => { setThemeId(null); setError(''); setStep('setup'); }} disabled={generating || saving || !analysis} className="rounded-full border border-line bg-white px-5 py-2.5 text-sm disabled:opacity-50">다시 그리기</button>
              <button type="button" onClick={save} disabled={generating || saving} className="rounded-full bg-brown px-6 py-2.5 text-sm font-semibold text-white disabled:opacity-50">{saving ? '저장 중…' : '저장하기'}</button>
            </div>
          </>
        )}
      </div>
    </dialog>
  );
}
