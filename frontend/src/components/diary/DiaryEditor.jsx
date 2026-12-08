import { useEffect, useRef, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { useNavigate } from 'react-router-dom';
import { mockGenerateDiaryImage } from '../../mocks/mainMock.js';
import { DAILY_LIMIT_ALERT, reachedDailyLimit, saveDiary } from '../../store/diarySlice.js';
import { useAlert } from '../AlertDialog.jsx';
import { ChevronLeftIcon, PencilIcon } from '../icons.jsx';
import DatePicker from './DatePicker.jsx';

const TITLE_MAX = 50;
const CONTENT_MAX = 1000;

const fieldClass =
  'w-full rounded-xl border border-line bg-white text-[16px] text-dark transition placeholder:text-ink-soft/60 focus:border-brown focus:outline-none focus:ring-1 focus:ring-brown';
const cancelClass =
  'rounded-lg px-2 py-1 text-[16px] text-ink-soft transition hover:text-ink focus-visible:outline-2 focus-visible:outline-brown';
const primaryClass =
  'inline-flex h-[52px] items-center gap-2 rounded-full bg-brown px-7 text-[17px] font-semibold text-white shadow-[0_4px_12px_rgba(59,42,32,0.2)] transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:cursor-wait disabled:opacity-70';

/**
 * 일기 쓰기·수정 화면 본문.
 * - 쓰기(diary 없음): 제목·내용 입력 → [생성하기] → 그림이 생기면 [다시 생성하기] + 그림 + [저장하기]
 * - 수정(diary 있음): 그림이 생성된 뒤의 화면 그대로 시작
 * - 오른쪽 위 날짜 선택: 일기 있는 날 → 그 일기 수정 / 없는 날 → 일기 쓰기
 */
export default function DiaryEditor({ date, diary = null }) {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const showAlert = useAlert();
  const diaries = useSelector((state) => state.diary.diaries);

  const isEdit = Boolean(diary);
  const [title, setTitle] = useState(diary?.title ?? '');
  const [content, setContent] = useState(diary?.content ?? '');
  const [imageUrl, setImageUrl] = useState(diary?.imageUrl ?? null);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);

  const titleRef = useRef(null);
  const contentRef = useRef(null);
  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  // 수정은 그림이 없어도(아직 백엔드에 그림이 저장되지 않음) 그림 생성 후 화면으로 시작
  const generated = Boolean(imageUrl) || isEdit;

  /** 제목·내용이 비었으면 알림 후 그 칸으로 이동 */
  function validate() {
    if (!title.trim()) {
      showAlert({ title: '제목을 써 주세요', message: '오늘 하루에 어울리는 제목을 붙여 주세요.' });
      titleRef.current?.focus();
      return false;
    }
    if (!content.trim()) {
      showAlert({ title: '내용을 써 주세요', message: '오늘 있었던 일을 적어 주면 그림으로 그려 드려요.' });
      contentRef.current?.focus();
      return false;
    }
    return true;
  }

  async function handleGenerate() {
    if (generating || !validate()) return;
    if (!isEdit && reachedDailyLimit(diaries)) {
      showAlert(DAILY_LIMIT_ALERT);
      return;
    }
    setGenerating(true);
    try {
      const url = await mockGenerateDiaryImage({ date, title: title.trim(), content: content.trim() });
      if (mountedRef.current) setImageUrl(url);
    } catch (error) {
      console.error('[Drewary] 그림 생성 실패', error);
      showAlert({ title: '그림을 그리지 못했어요', message: '잠시 후 다시 시도해 주세요.' });
    } finally {
      if (mountedRef.current) setGenerating(false);
    }
  }

  async function handleSave() {
    if (generating || saving || !validate()) return;
    if (!isEdit && reachedDailyLimit(diaries)) {
      showAlert(DAILY_LIMIT_ALERT);
      return;
    }
    setSaving(true);
    try {
      // POST/PATCH /api/v1/diaries. 그림 주소는 아직 백엔드가 받지 않아 저장되지 않는다
      await dispatch(
        saveDiary({ ...(isEdit && { id: diary.id }), date, title: title.trim(), content: content.trim() }),
      ).unwrap();
      navigate('/'); // 메인에서 방금 저장한 일기가 선택된 채로 보인다
    } catch (error) {
      console.error('[Drewary] 일기 저장 실패', error);
      showAlert(
        error?.code === 'DIARY_ALREADY_EXISTS'
          ? { title: '이미 일기가 있어요', message: '이 날짜에는 이미 일기를 썼어요. 한 날짜에는 일기를 1개만 쓸 수 있어요.' }
          : { title: '저장하지 못했어요', message: error?.message || '잠시 후 다시 시도해 주세요.' },
      );
      if (mountedRef.current) setSaving(false);
    }
  }

  function handleCancel() {
    navigate('/');
  }

  /** 날짜 변경: 일기 있는 날 → 수정, 없는 날 → 쓰기 */
  function handleDateChange(key) {
    const existing = diaries.find((item) => item.date === key);
    if (existing) {
      navigate(`/diary/${existing.id}/edit`);
      return;
    }
    if (isEdit && reachedDailyLimit(diaries)) {
      showAlert(DAILY_LIMIT_ALERT);
      return;
    }
    // 쓰기 중이었다면 입력한 내용은 그대로 두고 날짜만 바꾼다
    navigate(`/diary/new?date=${key}`, { replace: !isEdit });
  }

  const actions = (label) => (
    <div className="mt-8 flex items-center justify-end gap-5 sm:gap-7">
      <button type="button" onClick={handleCancel} className={cancelClass}>
        취소
      </button>
      {label}
    </div>
  );

  return (
    <div className="mx-auto w-full max-w-[800px]">
      {/* 머리: 뒤로 + 제목 / 날짜 선택 */}
      <div className="mb-6 flex flex-wrap items-center justify-between gap-x-4 gap-y-3 lg:mb-8">
        <div className="flex items-center gap-2 sm:gap-3">
          <button
            type="button"
            onClick={handleCancel}
            aria-label="메인으로 돌아가기"
            className="-ml-2 flex h-10 w-10 items-center justify-center rounded-full text-ink transition hover:bg-slide focus-visible:outline-2 focus-visible:outline-brown"
          >
            <ChevronLeftIcon className="h-5 w-5" strokeWidth={2.2} />
          </button>
          <h1 className="font-serif text-[26px] font-bold text-ink lg:text-[30px]">{isEdit ? '일기 수정' : '일기 쓰기'}</h1>
        </div>
        <div className="ml-auto">
          <DatePicker value={date} diaries={diaries} onSelect={handleDateChange} />
        </div>
      </div>

      {/* 제목·내용 */}
      <section aria-label="일기 내용" className="rounded-[20px] border border-line bg-card px-5 py-7 sm:px-10 sm:py-9 lg:px-11 lg:py-10">
        <label htmlFor="diary-title" className="block text-[15px] font-semibold text-ink">
          제목
        </label>
        <input
          ref={titleRef}
          id="diary-title"
          type="text"
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          maxLength={TITLE_MAX}
          placeholder="오늘 하루에 제목을 붙여 주세요"
          autoComplete="off"
          className={`${fieldClass} mt-3 h-[52px] px-4`}
        />

        <div className="mt-7 flex items-baseline justify-between">
          <label htmlFor="diary-content" className="block text-[15px] font-semibold text-ink">
            내용
          </label>
          <span className="text-[13px] text-ink-soft" aria-hidden="true">
            {content.length} / {CONTENT_MAX}
          </span>
        </div>
        <textarea
          ref={contentRef}
          id="diary-content"
          value={content}
          onChange={(event) => setContent(event.target.value)}
          maxLength={CONTENT_MAX}
          placeholder="오늘 있었던 일을 자유롭게 적어 주세요. 적은 내용으로 그림을 그려 드려요."
          aria-describedby="diary-content-count"
          className={`${fieldClass} mt-3 block h-[360px] resize-y px-4 py-4 leading-[2] sm:h-[460px] lg:h-[520px]`}
        />
        <span id="diary-content-count" className="sr-only">
          최대 {CONTENT_MAX}자까지 쓸 수 있어요.
        </span>
      </section>

      {!generated ? (
        // 그림 생성 전: [취소] [생성하기]
        actions(
          <button type="button" onClick={handleGenerate} disabled={generating} className={primaryClass}>
            <PencilIcon className="h-[18px] w-[18px]" />
            {generating ? '그리는 중…' : '생성하기'}
          </button>,
        )
      ) : (
        <>
          {/* 그림 생성 후: [다시 생성하기] → 그림 → [취소] [저장하기] */}
          <div className="mt-7 flex justify-end">
            <button
              type="button"
              onClick={handleGenerate}
              disabled={generating}
              className="inline-flex h-12 items-center gap-2 rounded-full border-[1.5px] border-brown px-6 text-[16px] text-ink transition hover:bg-brown/5 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:cursor-wait disabled:opacity-60"
            >
              <PencilIcon className="h-4 w-4" />
              {generating ? '다시 그리는 중…' : '다시 생성하기'}
            </button>
          </div>

          <section aria-labelledby="diary-image-title" className="mt-7 rounded-[20px] border border-line bg-card px-5 py-7 sm:px-10 sm:py-9 lg:px-11 lg:py-10">
            <h2 id="diary-image-title" className="text-[15px] font-semibold text-ink">
              그림
            </h2>
            <div className="relative mt-3 aspect-square overflow-hidden rounded-xl bg-slide" aria-busy={generating}>
              {imageUrl ? (
                <img src={imageUrl} alt={`${title || '일기'} 그림`} className="h-full w-full object-cover" draggable={false} />
              ) : (
                <p className="flex h-full items-center justify-center px-6 text-center text-[16px] text-ink-soft">
                  아직 그림이 없어요. 다시 생성하기를 눌러 그려 보세요.
                </p>
              )}
              {generating && (
                <div className="absolute inset-0 flex items-center justify-center bg-slide/80 text-[16px] text-ink-soft backdrop-blur-[2px]">
                  그림을 다시 그리고 있어요…
                </div>
              )}
            </div>
          </section>

          {actions(
            <button type="button" onClick={handleSave} disabled={generating || saving} className={primaryClass}>
              {saving ? '저장 중…' : '저장하기'}
            </button>,
          )}
        </>
      )}
    </div>
  );
}
