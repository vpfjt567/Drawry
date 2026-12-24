import { useEffect, useRef, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  createDiaryImagePreview,
  deleteDiaryImagePreview,
  listDiaryThemes,
  saveDiaryDraft,
} from '../../api/diaryApi.js';
import { listFonts } from '../../api/fontApi.js';
import { getCloudflareCredentials } from '../../api/userApi.js';
import useReturnTo from '../../hooks/useReturnTo.js';
import useOpenDiaryDraft from '../../hooks/useOpenDiaryDraft.js';
import { saveDiary } from '../../store/diarySlice.js';
import { useAlert, useConfirm } from '../AlertDialog.jsx';
import { ChevronLeftIcon, CloseIcon, PaletteIcon } from '../icons.jsx';
import DatePicker from './DatePicker.jsx';
import { FontOptions, ThemeOptions } from './DiaryStyleOptions.jsx';
import { toErrorAlert } from '../../utils/errorMessage.js';
import { requestImageRefresh } from '../../utils/imageRefresh.js';

const TITLE_MAX = 30;

const CONTENT_MAX = 1000;

const fieldClass =
  'w-full rounded-xl border border-line bg-white text-[16px] text-dark transition placeholder:text-ink-soft/60 focus:border-brown focus:outline-none focus:ring-1 focus:ring-brown';
const cancelClass =
  'rounded-lg px-2 py-1 text-[16px] text-ink-soft transition hover:text-ink focus-visible:outline-2 focus-visible:outline-brown';
const primaryClass =
  'inline-flex h-[52px] items-center gap-2 rounded-full bg-brown px-7 text-[17px] font-semibold text-white shadow-[0_4px_12px_rgba(59,42,32,0.2)] transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:cursor-wait disabled:opacity-70';

/**
 * 일기 쓰기·수정 화면 본문. 아래 버튼: [취소] [그림 생성하기] [저장하기] (2026-12-17 텍스트/그림 일기 선택 토글 제거)
 * - 그림 없이 [저장하기] → 텍스트 일기 (백엔드에 image_preview_id 없이 저장, AI 코멘트·감정 분석은 그대로)
 * - [그림 생성하기]로 그림이 생긴 뒤 [저장하기] → 그림 일기
 * - 그림 오른쪽 위 [X] → 그림을 지운다
 *   · 방금 생성한 그림: 미리보기를 버린다 (수정 중이면 원래 저장된 그림이 다시 보인다)
 *   · 저장된 그림(수정): 확인 후 숨기고, 저장하면 그림이 삭제된다 (remove_image: true, 되돌릴 수 없음)
 * - 오른쪽 위 날짜 선택: 일기 있는 날 → 그 일기 수정 / 없는 날 → 일기 쓰기
 */
export default function DiaryEditor({ date, diary = null, initialTitle = '', initialContent = '', initialVisibility, initialFontId, restoredEditor }) {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const location = useLocation();
  const back = useReturnTo(); // 연 화면(메인·마이페이지)으로 돌아가기
  const openDiaryDraft = useOpenDiaryDraft();
  const showAlert = useAlert();
  const confirm = useConfirm();
  const diaries = useSelector((state) => state.diary.diaries);
  const profileThemeId = useSelector((state) => state.auth.profile?.theme_id ?? null);
  const profileFontId = useSelector((state) => state.auth.profile?.font_id ?? null);

  const isEdit = Boolean(diary);
  const [title, setTitle] = useState(restoredEditor?.title ?? diary?.title ?? initialTitle ?? '');
  const [content, setContent] = useState(restoredEditor?.content ?? diary?.content ?? initialContent ?? '');
  // 공개 여부 (백엔드 visibility). 새 일기는 스위치 켜짐 = 친구 공개로 시작
  const [visibility, setVisibility] = useState(restoredEditor?.visibility ?? diary?.visibility ?? initialVisibility ?? true);
  // 방금 생성한 그림(미리보기) 주소. 저장된 그림은 diary.imageUrl로 따로 본다
  const [imageUrl, setImageUrl] = useState(null);
  const [imagePreviewId, setImagePreviewId] = useState(null);
  const [themes, setThemes] = useState([]);
  const [selectedThemeId, setSelectedThemeId] = useState(restoredEditor?.themeId ?? profileThemeId);
  const [themesLoading, setThemesLoading] = useState(false);
  const [themesError, setThemesError] = useState(null);
  const [themesRetryKey, setThemesRetryKey] = useState(0);
  // 글씨체 선택은 저장된 일기 상세 화면에 적용한다.
  const [fonts, setFonts] = useState({ status: 'loading', items: [] });
  const [fontsRetryKey, setFontsRetryKey] = useState(0);
  const [selectedFontId, setSelectedFontId] = useState(restoredEditor?.fontId ?? diary?.fontId ?? initialFontId ?? profileFontId);
  const [generating, setGenerating] = useState(false);
  const [checkingConnection, setCheckingConnection] = useState(false);
  const [saving, setSaving] = useState(false);
  // 수정: 저장된 그림이 있는지 (hasImage는 저장 경로 기준이라, 저장소 오류로 주소를 못 받은 그림 일기도 포함)
  const hasSavedImage = isEdit && Boolean(diary.hasImage ?? diary.imageUrl);
  // 수정: 저장된 그림을 [X]로 지웠는지 (저장하면 remove_image로 삭제)
  const [savedImageRemoved, setSavedImageRemoved] = useState(restoredEditor?.savedImageRemoved ?? false);
  const showSavedImage = hasSavedImage && !savedImageRemoved && !imagePreviewId;
  const hasImage = Boolean(imagePreviewId) || showSavedImage; // 지금 화면에 그림이 있는지

  const titleRef = useRef(null);
  const contentRef = useRef(null);
  const mountedRef = useRef(true);
  const themeSelectionTouchedRef = useRef(restoredEditor?.themeId != null);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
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

  /** 방금 생성한 그림(미리보기)을 버린다. 수정 중이면 저장된 그림이 다시 보인다 */
  function discardPreview() {
    if (imagePreviewId) deleteDiaryImagePreview(imagePreviewId).catch(() => {});
    setImagePreviewId(null);
    setImageUrl(null);
  }

  /** 그림 오른쪽 위 [X]: 방금 생성한 그림은 버리고, 저장된 그림은 확인 후 지울 그림으로 표시 */
  async function handleRemoveImage() {
    if (generating || saving) return;
    if (imagePreviewId) {
      const ok = await confirm({
        title: '그림을 지울까요?',
        message: '방금 생성한 그림이 사라져요.',
        confirmLabel: '지우기',
        cancelLabel: '그대로 두기',
      });
      if (ok) discardPreview();
      return;
    }
    if (showSavedImage) {
      const ok = await confirm({
        title: '그림을 지울까요?',
        message: '저장하면 이 일기의 그림이 삭제되고 되돌릴 수 없어요. 글과 AI 코멘트는 그대로 남아요.',
        confirmLabel: '지우기',
        cancelLabel: '그대로 두기',
        danger: true,
      });
      if (ok) setSavedImageRemoved(true);
    }
  }

  /** 제목·내용이 비었으면 알림 후 그 칸으로 이동 */
  function validate() {
    if (!title.trim()) {
      showAlert({ title: '제목을 써 주세요', message: '오늘 하루에 어울리는 제목을 붙여 주세요.' });
      titleRef.current?.focus();
      return false;
    }
    if (!content.trim()) {
      showAlert({ title: '내용을 써 주세요', message: '오늘 있었던 일을 적어 주세요.' });
      contentRef.current?.focus();
      return false;
    }
    return true;
  }

  async function handleGenerate() {
    if (generating || checkingConnection || saving) return;
    setCheckingConnection(true);
    try {
      const connection = await getCloudflareCredentials();
      if (!mountedRef.current) return;
      if (!connection.connected) {
        const goToSettings = await confirm({
          title: 'Cloudflare 키 등록이 필요해요',
          message: '그림을 생성하려면 Cloudflare 계정을 먼저 연결해 주세요. 작성 내용을 임시 보관하고 계정 설정으로 이동할게요. 생성한 미리보기 그림은 임시 저장되지 않아요.',
          confirmLabel: '키 등록하러 가기',
          cancelLabel: '취소',
        });
        if (!goToSettings || !mountedRef.current) return;
        const editor = {
          title, content, visibility, fontId: selectedFontId,
          themeId: selectedThemeId, savedImageRemoved,
        };
        // 완료된 일기는 서버의 초안으로 바꾸지 않고 돌아올 화면에 수정 내용을 보관한다.
        let draftId = null;
        if (!isEdit) {
          const draft = await saveDiaryDraft({ date, title, content, visibility, fontId: selectedFontId });
          draftId = draft.id;
        }
        if (!mountedRef.current) return;
        if (imagePreviewId) deleteDiaryImagePreview(imagePreviewId).catch(() => {});
        const diaryPath = location.pathname + location.search;
        const returnState = { ...location.state, ...(draftId && { resumedDraftId: draftId }), restoredEditor: editor };
        // 브라우저 뒤로 가기로 돌아와도 임시 보관한 내용을 복원한다.
        navigate(diaryPath, { replace: true, state: returnState });
        navigate('/mypage/settings#cloudflare-credentials-title', {
          state: {
            diaryReturn: {
              path: diaryPath,
              state: returnState,
            },
          },
        });
        return;
      }
    } catch (error) {
      if (mountedRef.current) showAlert(toErrorAlert(error, '연결 확인 또는 임시 저장을 완료하지 못했어요'));
      return;
    } finally {
      if (mountedRef.current) setCheckingConnection(false);
    }
    if (!validate()) return;
    if (!selectedThemeId) {
      showAlert({
        title: '그림 테마를 불러오지 못했어요',
        message: themesError || '테마 설정을 확인한 뒤 다시 시도해 주세요.',
      });
      return;
    }
    setGenerating(true);
    try {
      const previousPreviewId = imagePreviewId;
      const preview = await createDiaryImagePreview(content.trim(), selectedThemeId);
      if (mountedRef.current) {
        setImagePreviewId(preview.preview_id);
        setImageUrl(preview.image_data_uri || preview.image_url);
      }
      if (previousPreviewId) {
        deleteDiaryImagePreview(previousPreviewId).catch(() => {});
      }
    } catch (error) {
      console.error('[Drewary] 그림 생성 실패', error);
      showAlert(toErrorAlert(error, '그림을 그리지 못했어요'));
    } finally {
      if (mountedRef.current) setGenerating(false);
    }
  }

  async function handleSave() {
    if (generating || saving || !validate()) return;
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
          // 생성한 그림이 있으면 그림 일기, 없으면 텍스트 일기 (백엔드가 AI 코멘트·감정 분석은 둘 다 한다)
          imagePreviewId,
          // 수정 중 저장된 그림을 [X]로 지웠고 새 그림도 없으면 그림 삭제
          removeImage: hasSavedImage && savedImageRemoved && !imagePreviewId,
          fontId: selectedFontId,
        }),
      ).unwrap();
      navigate(back.returnTo); // 연 화면으로 (메인이면 방금 저장한 일기가 선택된 채로 보인다)
    } catch (error) {
      console.error('[Drewary] 일기 저장 실패', error);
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
    <div className="mt-8 flex flex-wrap items-center justify-end gap-x-5 gap-y-3 sm:gap-x-6">
      <button type="button" onClick={handleCancel} className={cancelClass}>
        취소
      </button>
      {label}
    </div>
  );

  return (
    // max-lg:pb-8: 이 화면엔 챗봇 버튼 자리가 없어서, 1024px 미만에서 [저장하기] → 푸터를 64px로 맞춘다 (공통 틀 32px + 32px)
    <div className="mx-auto w-full max-w-[820px] max-lg:pb-8">
      {/* 머리: 뒤로 + 제목 / 날짜 선택 */}
      <div className="mb-6 flex flex-wrap items-center justify-between gap-x-3 gap-y-3 sm:gap-x-4 lg:mb-8">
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
          </div>
        </div>
        <div className="ml-auto">
          <DatePicker value={date} diaries={diaries} onSelect={handleDateChange} disableExisting={!isEdit} />
        </div>
      </div>

      {/* 제목·내용 */}
      <section aria-label="일기 내용" className="rounded-[20px] border border-line bg-card px-5 py-8 sm:px-12 sm:py-11">
        {/* 제목 줄: 제목(왼쪽) · 친구에게 공개(오른쪽) */}
        <div className="flex items-center justify-between gap-3">
          <label htmlFor="diary-title" className="block text-[15px] font-semibold text-ink">
            제목
          </label>
          {/* 친구에게 공개 스위치 (켜면 친구 공개 = visibility true, 끄면 비공개 = false). 한주만화 만들기와 같은 기준 */}
          <label className="flex cursor-pointer items-center gap-2.5 text-[14px] text-ink-soft">
            <span id="diary-visibility-label">친구에게 공개</span>
            <button
              type="button"
              role="switch"
              aria-checked={visibility}
              aria-labelledby="diary-visibility-label"
              onClick={() => setVisibility((current) => !current)}
              disabled={saving}
              className={`relative h-7 w-12 shrink-0 rounded-full transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:opacity-60 ${
                visibility ? 'bg-brown' : 'bg-dash'
              }`}
            >
              <span
                aria-hidden="true"
                className={`absolute left-0.5 top-0.5 h-6 w-6 rounded-full bg-white shadow-[0_1px_3px_rgba(59,42,32,0.25)] transition-transform ${
                  visibility ? 'translate-x-5' : 'translate-x-0'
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
            // 내용이 바뀌면 방금 생성한 그림은 맞지 않으므로 버린다 (백엔드도 내용이 다르면 저장을 거절)
            if (imagePreviewId && nextContent.trim() !== content.trim()) discardPreview();
            setContent(nextContent);
          }}
          maxLength={CONTENT_MAX}
          placeholder="오늘 있었던 일을 자유롭게 적어 주세요. [그림 생성하기]를 누르면 적은 내용으로 그림도 그려 드려요."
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
        <div role="group" aria-labelledby="diary-theme-title" className="mt-8">
              <p id="diary-theme-title" className="text-[15px] font-semibold text-ink">
                그림체
              </p>
              <p className="mt-1 text-[13px] text-ink-soft">그림을 생성할 때 쓰는 그림체예요. 그림 없이 저장해도 돼요.</p>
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
                  if (imagePreviewId && themeId !== selectedThemeId) discardPreview();
                }}
                onRetry={() => setThemesRetryKey((key) => key + 1)}
                disabled={generating || saving}
              />
        </div>
      </section>

      {/* 그림: 생성하는 중이거나 그림(방금 생성한 그림 또는 저장된 그림)이 있을 때만 */}
      {(generating || hasImage) && (
        <section aria-labelledby="diary-image-title" className="mt-7 rounded-[20px] border border-line bg-card px-5 py-8 sm:px-12 sm:py-11">
          <h2 id="diary-image-title" className="text-[15px] font-semibold text-ink">
            그림
          </h2>
          <div className="relative mt-3 aspect-square overflow-hidden rounded-xl bg-slide" aria-busy={generating}>
            {imagePreviewId && imageUrl ? (
              <img src={imageUrl} alt={`${title || '일기'} 그림`} className="h-full w-full object-cover" draggable={false} />
            ) : showSavedImage && diary.imageUrl ? (
              <img src={diary.imageUrl} onError={requestImageRefresh} alt={`${title || '일기'} 그림`} className="h-full w-full object-cover" draggable={false} />
            ) : showSavedImage ? (
              <p className="flex h-full items-center justify-center px-6 text-center text-[16px] text-ink-soft">
                저장된 그림을 불러오지 못했어요.
              </p>
            ) : null}
            {/* 그림 지우기 */}
            {hasImage && !generating && (
              <button
                type="button"
                onClick={handleRemoveImage}
                disabled={saving}
                aria-label="그림 지우기"
                title="그림 지우기"
                className="absolute right-3 top-3 flex h-10 w-10 items-center justify-center rounded-full bg-white/90 text-ink shadow-[0_2px_8px_rgba(59,42,32,0.2)] backdrop-blur-sm transition hover:bg-white focus-visible:outline-2 focus-visible:outline-brown disabled:opacity-60"
              >
                <CloseIcon className="h-5 w-5" strokeWidth={2} />
              </button>
            )}
            {/* 그리는 동안: 그림 칸(또는 기존 그림 위)에 드로리 로딩 그림 (public/img/drori-loading.svg) */}
            {generating && (
              <div
                role="status"
                className="absolute inset-0 flex flex-col items-center justify-center gap-4 bg-slide/85 px-6 text-center text-[16px] text-ink-soft backdrop-blur-[2px]"
              >
                <img src="/img/drori-loading.svg" alt="" className="w-[min(60%,292px)]" draggable={false} />
                {hasImage ? '드로리가 그림을 다시 그리고 있어요…' : '드로리가 그림을 그리고 있어요…'}
              </div>
            )}
          </div>
        </section>
      )}

      {/* [취소] [그림 생성하기] [저장하기]: 그림 없이 저장하면 텍스트 일기, 그림을 만든 뒤 저장하면 그림 일기 */}
      {actions(
        <>
          <button
            type="button"
            onClick={handleGenerate}
            disabled={generating || saving || checkingConnection}
            className="group inline-flex h-[52px] items-center gap-2.5 rounded-full border-[1.5px] border-brown bg-gradient-to-b from-card to-[#f8ede2] pl-4 pr-5 text-[16px] font-semibold text-ink shadow-[0_2px_8px_rgba(59,42,32,0.08)] transition hover:-translate-y-px hover:bg-[#fbf3ea] hover:shadow-[0_6px_16px_rgba(59,42,32,0.14)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:translate-y-0 disabled:hover:shadow-none"
          >
            {/* 물감 팔레트: 마우스를 올리면 살짝 기울고, 그리는 동안은 깜빡인다 */}
            <PaletteIcon
              className={`h-[26px] w-[26px] text-brown transition-transform duration-200 group-hover:-rotate-12 ${
                generating ? 'animate-pulse' : ''
              }`}
            />
            {checkingConnection ? '연결 확인 중…' : generating ? '그리는 중…' : hasImage ? '다시 생성하기' : '그림 생성하기'}
          </button>
          <button type="button" onClick={handleSave} disabled={generating || saving} className={primaryClass}>
            {saving ? '저장 중…' : '저장하기'}
          </button>
        </>,
      )}
    </div>
  );
}
