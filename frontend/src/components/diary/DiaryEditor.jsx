import { useEffect, useRef, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { useNavigate } from 'react-router-dom';
import {
  createDiaryImagePreview,
  deleteDiaryImagePreview,
  getDiaryImageUsage,
  listDiaryThemes,
  saveDiaryDraft,
} from '../../api/diaryApi.js';
import { listFonts } from '../../api/fontApi.js';
import useReturnTo from '../../hooks/useReturnTo.js';
import useOpenDiaryDraft from '../../hooks/useOpenDiaryDraft.js';
import { IMAGE_QUOTA_ALERT, saveDiary } from '../../store/diarySlice.js';
import { useAlert, useConfirm } from '../AlertDialog.jsx';
import { ChevronLeftIcon, PencilIcon } from '../icons.jsx';
import DatePicker from './DatePicker.jsx';
import { FontOptions, ThemeOptions } from './DiaryStyleOptions.jsx';
import { toErrorAlert } from '../../utils/errorMessage.js';

const TITLE_MAX = 30;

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
 * - 일기 종류(제목 줄): [텍스트 일기 | 그림 일기]
 *   텍스트 일기: 그림체·그림 생성 없이 바로 [저장하기] (백엔드에 image_preview_id 없이 저장, AI 코멘트·감정 분석은 그대로)
 *   그림 일기: 기존 흐름. 기본은 그림 일기, 남은 그림 생성이 0회면 텍스트 일기로 시작
 *   그림이 있는 일기를 텍스트 일기로 바꿔 저장하면 그림을 지운다 (remove_image: true, 되돌릴 수 없음)
 * - 오른쪽 위 날짜 선택: 일기 있는 날 → 그 일기 수정 / 없는 날 → 일기 쓰기
 */
export default function DiaryEditor({ date, diary = null, initialTitle = '', initialContent = '', initialVisibility, initialFontId }) {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const back = useReturnTo(); // 연 화면(메인·마이페이지)으로 돌아가기
  const openDiaryDraft = useOpenDiaryDraft();
  const showAlert = useAlert();
  const confirm = useConfirm();
  const diaries = useSelector((state) => state.diary.diaries);
  const profileThemeId = useSelector((state) => state.auth.profile?.theme_id ?? null);
  const profileFontId = useSelector((state) => state.auth.profile?.font_id ?? null);

  const isEdit = Boolean(diary);
  const [title, setTitle] = useState(diary?.title ?? initialTitle);
  const [content, setContent] = useState(diary?.content ?? initialContent);
  // 공개 여부 (백엔드 visibility). 시안 기준 새 일기는 스위치 꺼짐 = 친구 공개로 시작
  const [visibility, setVisibility] = useState(diary?.visibility ?? initialVisibility ?? true);
  const [imageUrl, setImageUrl] = useState(diary?.imageUrl ?? null);
  const [imagePreviewId, setImagePreviewId] = useState(null);
  const [remainingGenerations, setRemainingGenerations] = useState(null);
  const [themes, setThemes] = useState([]);
  const [selectedThemeId, setSelectedThemeId] = useState(profileThemeId);
  const [themesLoading, setThemesLoading] = useState(false);
  const [themesError, setThemesError] = useState(null);
  const [themesRetryKey, setThemesRetryKey] = useState(0);
  // 글씨체 선택은 저장된 일기 상세 화면에 적용한다.
  const [fonts, setFonts] = useState({ status: 'loading', items: [] });
  const [fontsRetryKey, setFontsRetryKey] = useState(0);
  const [selectedFontId, setSelectedFontId] = useState(diary?.fontId ?? initialFontId ?? profileFontId);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  // 일기 종류: 'picture'(그림 일기) | 'text'(텍스트 일기). 그림이 없는 일기를 수정하면 텍스트 일기로 시작
  const [mode, setMode] = useState(isEdit && !diary?.imageUrl ? 'text' : 'picture');
  const modeTouchedRef = useRef(false);
  const isTextMode = mode === 'text';
  // 그림이 저장된 일기를 텍스트 일기로 바꿔 저장하면 그림을 지운다
  const removeSavedImage = isEdit && isTextMode && Boolean(diary?.imageUrl);

  const titleRef = useRef(null);
  const contentRef = useRef(null);
  const mountedRef = useRef(true);
  const themeSelectionTouchedRef = useRef(false);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    getDiaryImageUsage()
      .then((usage) => {
        if (active) setRemainingGenerations(usage.remaining);
      })
      .catch((error) => {
        console.error('[Drewary] 그림 생성 횟수 조회 실패', error);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    setThemesLoading(true);
    listDiaryThemes()
      .then((items) => {
        if (!active) return;
        setThemes(items);
        setSelectedThemeId((current) => {
          if (themeSelectionTouchedRef.current) return current;
          if (items.some((item) => item.id === current)) return current;
          if (items.some((item) => item.id === profileThemeId)) return profileThemeId;
          return items[0]?.id ?? null;
        });
        setThemesError(null);
      })
      .catch((error) => {
        if (active) setThemesError(error?.message || '그림 테마를 불러오지 못했어요.');
      })
      .finally(() => {
        if (active) setThemesLoading(false);
      });
    return () => {
      active = false;
    };
  }, [profileThemeId, themesRetryKey]);

  // 글씨체 목록: 기본 선택은 내 프로필 글씨체, 없으면 첫 번째(고운바탕)
  useEffect(() => {
    let active = true;
    setFonts({ status: 'loading', items: [] });
    listFonts()
      .then((items) => {
        if (!active) return;
        setFonts({ status: 'done', items });
        setSelectedFontId((current) => (items.some((item) => item.id === current) ? current : (items[0]?.id ?? null)));
      })
      .catch((error) => {
        console.error('[Drewary] 글씨체 목록 실패', error);
        if (active) setFonts({ status: 'error', items: [] });
      });
    return () => {
      active = false;
    };
  }, [fontsRetryKey]);

  // 새 일기에서 남은 그림 생성이 0회면 텍스트 일기로 시작 (사용자가 직접 고르기 전까지만)
  useEffect(() => {
    if (isEdit || modeTouchedRef.current || remainingGenerations !== 0) return;
    setMode('text');
  }, [isEdit, remainingGenerations]);

  useEffect(() => {
    if (isEdit || themeSelectionTouchedRef.current || profileThemeId == null) return;
    if (themes.some((item) => item.id === profileThemeId)) setSelectedThemeId(profileThemeId);
  }, [isEdit, profileThemeId, themes]);

  const hasUnsavedDraft = !isEdit && Boolean(title.trim() || content.trim() || imagePreviewId);
  useEffect(() => {
    if (!hasUnsavedDraft || saving) return undefined;
    function warnBeforeUnload(event) {
      event.preventDefault();
      event.returnValue = '';
    }
    window.addEventListener('beforeunload', warnBeforeUnload);
    return () => window.removeEventListener('beforeunload', warnBeforeUnload);
  }, [hasUnsavedDraft, saving]);

  // 수정: 원래 그림이 있는 일기만 그림 생성 후 화면으로 시작 (텍스트 일기를 그림 일기로 바꾸면 [생성하기]부터)
  // hasImage는 그림 저장 경로 기준이라, 저장소 오류로 그림 주소를 못 받은 그림 일기도 그림 일기로 본다
  const generated = Boolean(imageUrl) || (isEdit && (diary.hasImage ?? Boolean(diary.imageUrl)));

  /** 일기 종류 바꾸기. 새로 생성한 그림이 있는데 텍스트 일기로 바꾸면 확인 후 그 그림을 버린다 */
  async function handleModeChange(next) {
    if (next === mode || generating || saving) return;
    if (next === 'text' && isEdit && diary?.imageUrl) {
      const ok = await confirm({
        title: '텍스트 일기로 바꿀까요?',
        message: '저장하면 이 일기의 그림이 삭제되고 되돌릴 수 없어요. 사용한 그림 생성 횟수도 돌아오지 않아요.',
        confirmLabel: '텍스트 일기로 바꾸기',
        cancelLabel: '그림 일기 유지',
        danger: true,
      });
      if (!ok) return;
      if (imagePreviewId) deleteDiaryImagePreview(imagePreviewId).catch(() => {});
      setImagePreviewId(null);
      setImageUrl(diary.imageUrl);
    } else if (next === 'text' && imagePreviewId) {
      const ok = await confirm({
        title: '텍스트 일기로 바꿀까요?',
        message: '방금 생성한 그림이 사라져요. 사용한 그림 생성 횟수는 돌아오지 않아요.',
        confirmLabel: '텍스트 일기로 바꾸기',
        cancelLabel: '그림 일기 유지',
      });
      if (!ok) return;
      deleteDiaryImagePreview(imagePreviewId).catch(() => {});
      setImagePreviewId(null);
      setImageUrl(isEdit ? diary.imageUrl : null);
    }
    modeTouchedRef.current = true;
    setMode(next);
  }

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
    if (!selectedThemeId) {
      showAlert({
        title: '그림 테마를 불러오지 못했어요',
        message: themesError || '테마 설정을 확인한 뒤 다시 시도해 주세요.',
      });
      return;
    }
    try {
      const usage = remainingGenerations === null ? await getDiaryImageUsage() : null;
      const remaining = usage?.remaining ?? remainingGenerations;
      if (usage) setRemainingGenerations(usage.remaining);
      if (remaining <= 0) {
        showAlert(IMAGE_QUOTA_ALERT);
        return;
      }
    } catch (error) {
      showAlert({ title: '횟수를 확인하지 못했어요', message: error?.message || '잠시 후 다시 시도해 주세요.' });
      return;
    }
    setGenerating(true);
    try {
      const previousPreviewId = imagePreviewId;
      const preview = await createDiaryImagePreview(content.trim(), selectedThemeId);
      if (mountedRef.current) {
        setImagePreviewId(preview.preview_id);
        setImageUrl(preview.image_data_uri || preview.image_url);
        setRemainingGenerations(preview.remaining);
      }
      if (previousPreviewId) {
        deleteDiaryImagePreview(previousPreviewId).catch(() => {});
      }
    } catch (error) {
      console.error('[Drewary] 그림 생성 실패', error);
      // 에러 코드에 맞는 안내 (횟수 초과·분석 실패·그림체 문제 등). 횟수 초과면 남은 횟수도 0으로 맞춘다
      if (error?.code === 'DAILY_LIMIT_EXCEEDED' && mountedRef.current) setRemainingGenerations(0);
      showAlert(toErrorAlert(error, '그림을 그리지 못했어요'));
    } finally {
      if (mountedRef.current) setGenerating(false);
    }
  }

  async function handleSave() {
    if (generating || saving || !validate()) return;
    if (!isEdit && !isTextMode && (!imageUrl || !imagePreviewId)) {
      showAlert({ title: '그림을 먼저 생성해 주세요', message: '그림 생성이 완료된 뒤 저장할 수 있어요.' });
      return;
    }
    setSaving(true);
    try {
      // 새 일기는 미리보기 ID를 함께 보내 백엔드가 Storage 업로드 후 일기와 분석을 저장한다.
      await dispatch(
        saveDiary({
          ...(isEdit && { id: diary.id }),
          date,
          title: title.trim(),
          content: content.trim(),
          visibility,
          // 텍스트 일기는 그림 없이 저장 (백엔드가 AI 코멘트·감정 분석만 한다)
          imagePreviewId: isTextMode ? null : imagePreviewId,
          removeImage: removeSavedImage,
          fontId: selectedFontId,
        }),
      ).unwrap();
      navigate(back.returnTo); // 연 화면으로 (메인이면 방금 저장한 일기가 선택된 채로 보인다)
    } catch (error) {
      console.error('[Drewary] 일기 저장 실패', error);
      getDiaryImageUsage()
        .then((usage) => setRemainingGenerations(usage.remaining))
        .catch(() => {});
      showAlert(
        error?.code === 'DIARY_ALREADY_EXISTS'
          ? { title: '이미 일기가 있어요', message: '이 날짜에는 이미 일기를 썼어요. 한 날짜에는 일기를 1개만 쓸 수 있어요.' }
          : toErrorAlert(error, '저장하지 못했어요'),
      );
      if (mountedRef.current) setSaving(false);
    }
  }

  async function handleCancel() {
    if (isEdit) {
      navigate(back.returnTo);
      return;
    }
    if (saving || generating) return;
    const hasDraftContent = Boolean(title.trim() || content.trim());
    if (!hasDraftContent) {
      if (imagePreviewId) deleteDiaryImagePreview(imagePreviewId).catch(() => {});
      navigate('/');
      return;
    }
    const shouldLeave = await confirm({
      title: '작성하던 일기를 그만둘까요?',
      message: '작성한 제목과 내용은 임시 저장되지만, 생성한 그림은 저장되지 않습니다.',
      confirmLabel: '임시 저장 후 나가기',
      cancelLabel: '계속 작성',
    });
    if (!shouldLeave) return;
    setSaving(true);
    try {
      await saveDiaryDraft({ date, title, content, visibility, fontId: selectedFontId });
    } catch (error) {
      console.error('[Drewary] 일기 임시 저장 실패', error);
      showAlert(toErrorAlert(error, '임시 저장하지 못했어요'));
      if (mountedRef.current) setSaving(false);
      return;
    }
    if (imagePreviewId) deleteDiaryImagePreview(imagePreviewId).catch(() => {});
    navigate('/');
  }

  /** 날짜 변경: 일기 있는 날 → 수정, 없는 날 → 쓰기 */
  function handleDateChange(key) {
    const existing = diaries.find((item) => item.date === key);
    if (existing?.status === 'draft') {
      openDiaryDraft(existing, back.returnTo);
      return;
    }
    if (existing && isEdit) {
      navigate(`/diary/new?date=${key}`, { state: back.state });
      return;
    }
    if (existing) {
      showAlert({ title: '이미 일기가 있어요', message: '일기가 없는 날짜를 선택해 주세요.' });
      return;
    }
    // 쓰기 중이었다면 입력한 내용은 그대로 두고 날짜만 바꾼다
    navigate(`/diary/new?date=${key}`, { replace: !isEdit, state: back.state });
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
    <div className="mx-auto w-full max-w-[820px]">
      {/* 머리: 뒤로 + 제목 / 날짜 선택 */}
      <div className="mb-6 flex flex-wrap items-center justify-between gap-x-4 gap-y-3 lg:mb-8">
        <div className="flex items-center gap-2 sm:gap-3">
          <button
            type="button"
            onClick={handleCancel}
            aria-label={back.label}
            className="-ml-2 flex h-10 w-10 items-center justify-center rounded-full text-ink transition hover:bg-slide focus-visible:outline-2 focus-visible:outline-brown"
          >
            <ChevronLeftIcon className="h-5 w-5" strokeWidth={2.2} />
          </button>
          <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <h1 className="font-serif text-[26px] font-bold text-ink lg:text-[30px]">{isEdit ? '일기 수정' : '일기 쓰기'}</h1>
            {!isEdit && !isTextMode && (
              <span className="text-[13px] text-ink-soft" aria-live="polite">
                남은 그림 생성 {remainingGenerations ?? '…'}회
              </span>
            )}
          </div>
        </div>
        <div className="ml-auto">
          <DatePicker value={date} diaries={diaries} onSelect={handleDateChange} disableExisting={!isEdit} />
        </div>
      </div>

      {/* 제목·내용 */}
      <section aria-label="일기 내용" className="rounded-[20px] border border-line bg-card px-5 py-8 sm:px-12 sm:py-11">
        {/* 제목 줄: 제목(왼쪽) · 일기 종류(가운데) · 친구 비공개(오른쪽). 좁은 화면에서는 일기 종류가 아랫줄 가운데로 */}
        <div className="flex flex-wrap items-center justify-between gap-y-3 sm:grid sm:grid-cols-[1fr_auto_1fr] sm:gap-x-4">
          <label htmlFor="diary-title" className="block justify-self-start text-[15px] font-semibold text-ink">
            제목
          </label>
          {/* 일기 종류: 텍스트 일기 / 그림 일기 */}
          {(
            <div className="order-last flex basis-full justify-center sm:order-none sm:basis-auto">
            <div
              role="radiogroup"
              aria-label="일기 종류"
              className="flex rounded-full border border-line bg-paper-strong p-1"
            >
              {[
                { value: 'text', label: '텍스트 일기' },
                { value: 'picture', label: '그림 일기' },
              ].map((option) => {
                const selected = mode === option.value;
                return (
                  <button
                    key={option.value}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => handleModeChange(option.value)}
                    disabled={generating || saving}
                    className={`h-9 rounded-full px-4 text-[14px] transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:opacity-60 ${
                      selected ? 'bg-brown font-semibold text-white shadow-[0_2px_6px_rgba(59,42,32,0.2)]' : 'text-ink-soft hover:text-ink'
                    }`}
                  >
                    {option.label}
                  </button>
                );
              })}
            </div>
            </div>
          )}
          {/* 친구 비공개 스위치 (켜면 비공개 = visibility false, 끄면 친구 공개 = visibility true) */}
          <label className="flex cursor-pointer items-center gap-2.5 justify-self-end text-[14px] text-ink-soft sm:col-start-3">
            <span id="diary-private-label">친구 비공개</span>
            <button
              type="button"
              role="switch"
              aria-checked={!visibility}
              aria-labelledby="diary-private-label"
              onClick={() => setVisibility((current) => !current)}
              disabled={saving}
              className={`relative h-7 w-12 shrink-0 rounded-full transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:opacity-60 ${
                visibility ? 'bg-dash' : 'bg-brown'
              }`}
            >
              <span
                aria-hidden="true"
                className={`absolute left-0.5 top-0.5 h-6 w-6 rounded-full bg-white shadow-[0_1px_3px_rgba(59,42,32,0.25)] transition-transform ${
                  visibility ? 'translate-x-0' : 'translate-x-5'
                }`}
              />
            </button>
          </label>
        </div>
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
        <p className="mt-1 text-right text-[13px] text-ink-soft" aria-live="polite">
          {title.length} / {TITLE_MAX}
        </p>

        <label htmlFor="diary-content" className="mt-7 block text-[15px] font-semibold text-ink">
          내용
        </label>
        <textarea
          ref={contentRef}
          id="diary-content"
          value={content}
          onChange={(event) => {
            const nextContent = event.target.value;
            if (imagePreviewId && nextContent.trim() !== content.trim()) {
              deleteDiaryImagePreview(imagePreviewId).catch(() => {});
              setImagePreviewId(null);
              setImageUrl(isEdit ? diary.imageUrl : null);
            }
            setContent(nextContent);
          }}
          maxLength={CONTENT_MAX}
          placeholder={
            isTextMode
              ? '오늘 있었던 일을 자유롭게 적어 주세요.'
              : '오늘 있었던 일을 자유롭게 적어 주세요. 적은 내용으로 그림을 그려 드려요.'
          }
          aria-describedby="diary-content-count"
          className={`${fieldClass} thin-scrollbar mt-3 block h-[360px] resize-y px-4 py-4 leading-[2] sm:h-[460px] lg:h-[520px]`}
        />
        {/* 글자 수: 제목처럼 입력 칸 아래 오른쪽 */}
        <p className="mt-1 text-right text-[13px] text-ink-soft" aria-hidden="true">
          {content.length} / {CONTENT_MAX}
        </p>
        <span id="diary-content-count" className="sr-only">
          최대 {CONTENT_MAX}자까지 쓸 수 있어요.
        </span>
        {/* 일기 글씨체·그림체 선택 버튼 (./DiaryStyleOptions.jsx) */}
        <div role="group" aria-labelledby="diary-font-title" className="mt-8">
              <p id="diary-font-title" className="text-[15px] font-semibold text-ink">
                일기 글씨체
              </p>
              <p className="mt-1 text-[13px] text-ink-soft">일기를 저장한 뒤 읽을 때 보이는 글씨체예요.</p>
              <FontOptions
                className="mt-3"
                fonts={fonts}
                value={selectedFontId}
                onChange={setSelectedFontId}
                onRetry={() => setFontsRetryKey((key) => key + 1)}
                disabled={generating || saving}
              />
        </div>
        {!isTextMode && (
        <div role="group" aria-labelledby="diary-theme-title" className="mt-8">
              <p id="diary-theme-title" className="text-[15px] font-semibold text-ink">
                그림체
              </p>
              <ThemeOptions
                className="mt-3"
                themes={{
                  status: themesLoading ? 'loading' : themesError ? 'error' : 'done',
                  items: themes,
                }}
                value={selectedThemeId}
                onChange={(themeId) => {
                  themeSelectionTouchedRef.current = true;
                  setSelectedThemeId(themeId);
                  if (imagePreviewId && themeId !== selectedThemeId) {
                    deleteDiaryImagePreview(imagePreviewId).catch(() => {});
                    setImagePreviewId(null);
                    setImageUrl(isEdit ? diary.imageUrl : null);
                  }
                }}
                onRetry={() => setThemesRetryKey((key) => key + 1)}
                disabled={generating || saving}
              />
        </div>
        )}
      </section>

      {isTextMode ? (
        /* 텍스트 일기: [취소] [저장하기] */
        actions(
          <button type="button" onClick={handleSave} disabled={saving} className={primaryClass}>
            {saving ? '저장 중…' : '저장하기'}
          </button>,
        )
      ) : !generated ? (
        <>
        {/* 그림 생성 전: [취소] [생성하기] */}
        {actions(
          <button
            type="button"
            onClick={handleGenerate}
            disabled={generating || (!isEdit && remainingGenerations === 0)}
            className={primaryClass}
          >
            <PencilIcon className="h-[18px] w-[18px]" />
            {generating ? '그리는 중…' : '생성하기'}
          </button>,
        )}
        {/* 첫 그림을 그리는 동안: 버튼 아래에 그림 칸이 생기고 그 안에 드로리 로딩 그림 (public/img/drori-loading.svg, 움직임은 파일 안에 있음) */}
        {generating && (
          <section aria-labelledby="diary-image-title" className="mt-7 rounded-[20px] border border-line bg-card px-5 py-8 sm:px-12 sm:py-11">
            <h2 id="diary-image-title" className="text-[15px] font-semibold text-ink">
              그림
            </h2>
            <div
              role="status"
              className="mt-3 flex aspect-square flex-col items-center justify-center gap-4 rounded-xl bg-slide px-6 text-center"
            >
              <img src="/img/drori-loading.svg" alt="" className="w-[min(60%,292px)]" draggable={false} />
              <p className="text-[16px] text-ink-soft">드로리가 그림을 그리고 있어요…</p>
            </div>
          </section>
        )}
        </>
      ) : (
        <>
          {/* 그림 생성 후: [다시 생성하기] → 그림 → [취소] [저장하기] */}
          <div className="mt-7 flex justify-end">
            <button
              type="button"
              onClick={handleGenerate}
              disabled={generating || (!isEdit && remainingGenerations === 0)}
              className="inline-flex h-12 items-center gap-2 rounded-full border-[1.5px] border-brown px-6 text-[16px] text-ink transition hover:bg-brown/5 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:cursor-wait disabled:opacity-60"
            >
              <PencilIcon className="h-4 w-4" />
              {generating ? '다시 그리는 중…' : '다시 생성하기'}
            </button>
          </div>

          <section aria-labelledby="diary-image-title" className="mt-7 rounded-[20px] border border-line bg-card px-5 py-8 sm:px-12 sm:py-11">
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
              {/* 다시 그리는 동안: 기존 그림 위에 드로리 로딩 그림 */}
              {generating && (
                <div
                  role="status"
                  className="absolute inset-0 flex flex-col items-center justify-center gap-4 bg-slide/85 px-6 text-center text-[16px] text-ink-soft backdrop-blur-[2px]"
                >
                  <img src="/img/drori-loading.svg" alt="" className="w-[min(60%,292px)]" draggable={false} />
                  드로리가 그림을 다시 그리고 있어요…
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
