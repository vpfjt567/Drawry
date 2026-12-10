import { useEffect, useRef, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { Navigate, useNavigate } from 'react-router-dom';
import { listDiaryThemes } from '../api/diaryApi.js';
import { isLargeFont, listFonts, toCssFontFamily } from '../api/fontApi.js';
import { isValidSiteName, SITE_NAME_MAX_LENGTH } from '../api/friendApi.js';
import { checkSiteName, updateMe } from '../api/userApi.js';
import { useAlert } from '../components/AlertDialog.jsx';
import Footer from '../components/Footer.jsx';
import { profileUpdated } from '../store/authSlice.js';

const DEFAULT_THEME_NAME = '수채화'; // 시안 기본 선택
const CHECK_DELAY_MS = 400; // 닉네임 입력을 멈추고 이만큼 지나면 중복 확인
const CURRENT_YEAR = new Date().getFullYear();

const optionBase =
  'h-14 rounded-xl border px-3 transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown sm:h-[60px]';
function optionClass(selected) {
  return `${optionBase} ${
    selected ? 'border-brown bg-brown font-bold text-white' : 'border-line bg-white text-ink hover:border-ink-soft'
  }`;
}
const inputClass =
  'h-14 w-full rounded-xl border border-line bg-white px-5 text-[17px] text-ink outline-none transition focus:border-brown focus:ring-1 focus:ring-brown sm:h-[60px]';

function isValidBirthYear(value) {
  const year = Number(value);
  return /^\d{4}$/.test(value) && year >= 1900 && year <= CURRENT_YEAR;
}

/**
 * 가입 설정 (/onboarding) — 소셜 로그인 후 처음 한 번.
 * 1 기본 정보(닉네임·태어난 해·성별) 2 일기 글씨체 3 그림체 → [Drewary 시작하기]
 * 저장: PATCH /users/me { site_name, birth_year, gender, theme_id, font_id, onboarding_completed: true }
 */
export default function OnboardingPage() {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const showAlert = useAlert();
  const profile = useSelector((state) => state.auth.profile);

  const [siteName, setSiteName] = useState(profile?.site_name ?? '');
  // idle(입력 전) | invalid(형식 오류) | checking | available | taken | error
  const [nameCheck, setNameCheck] = useState({ status: 'idle', message: '' });
  const [birthYear, setBirthYear] = useState(profile?.birth_year ? String(profile.birth_year) : '');
  const [gender, setGender] = useState(profile?.gender ?? null);
  const [fonts, setFonts] = useState({ status: 'loading', items: [] }); // loading | done | error
  const [fontId, setFontId] = useState(profile?.font_id ?? null);
  const [themes, setThemes] = useState({ status: 'loading', items: [] }); // loading | done | error
  const [themeId, setThemeId] = useState(profile?.theme_id ?? null);
  const [submitting, setSubmitting] = useState(false);
  const checkIdRef = useRef(0);

  // 닉네임: 형식이 맞으면 입력을 멈춘 뒤 중복 확인 (늦게 온 이전 결과는 버린다)
  useEffect(() => {
    const name = siteName.trim();
    const checkId = ++checkIdRef.current;
    if (!name) {
      setNameCheck({ status: 'idle', message: '' });
      return undefined;
    }
    if (!isValidSiteName(name)) {
      setNameCheck({ status: 'invalid', message: '한글 2~10자로 입력해 주세요. (띄어쓰기·영문·숫자는 쓸 수 없어요)' });
      return undefined;
    }
    setNameCheck({ status: 'checking', message: '사용할 수 있는지 확인하고 있어요…' });
    const timer = setTimeout(async () => {
      try {
        const result = await checkSiteName(name);
        if (checkId !== checkIdRef.current) return;
        if (result.available) setNameCheck({ status: 'available', message: '사용할 수 있는 닉네임이에요.' });
        else setNameCheck({ status: result.reason === 'TAKEN' ? 'taken' : 'invalid', message: result.message });
      } catch (error) {
        console.error('[Drewary] 닉네임 확인 실패', error);
        if (checkId === checkIdRef.current) {
          setNameCheck({ status: 'error', message: '닉네임을 확인하지 못했어요. 잠시 후 다시 시도해 주세요.' });
        }
      }
    }, CHECK_DELAY_MS);
    return () => clearTimeout(timer);
  }, [siteName]);

  // 그림체 목록 (백엔드 /themes)
  function loadThemes() {
    setThemes({ status: 'loading', items: [] });
    listDiaryThemes()
      .then((items) => {
        setThemes({ status: 'done', items });
        setThemeId((current) => {
          if (items.some((item) => item.id === current)) return current;
          return (items.find((item) => item.img_type === DEFAULT_THEME_NAME) ?? items[0])?.id ?? null;
        });
      })
      .catch((error) => {
        console.error('[Drewary] 그림체 목록 실패', error);
        setThemes({ status: 'error', items: [] });
      });
  }
  useEffect(loadThemes, []);

  // 일기 글씨체 목록 (백엔드 /fonts). 기본 선택은 첫 번째(고운바탕)
  function loadFonts() {
    setFonts({ status: 'loading', items: [] });
    listFonts()
      .then((items) => {
        setFonts({ status: 'done', items });
        setFontId((current) => (items.some((item) => item.id === current) ? current : (items[0]?.id ?? null)));
      })
      .catch((error) => {
        console.error('[Drewary] 글씨체 목록 실패', error);
        setFonts({ status: 'error', items: [] });
      });
  }
  useEffect(loadFonts, []);

  // 이미 가입 설정을 마친 사용자는 메인으로
  if (profile?.onboarding_completed) return <Navigate to="/" replace />;

  const birthYearInvalid = birthYear.length === 4 && !isValidBirthYear(birthYear);
  const canSubmit =
    nameCheck.status === 'available' &&
    isValidBirthYear(birthYear) &&
    gender &&
    fontId !== null &&
    themeId !== null &&
    !submitting;

  async function handleSubmit(event) {
    event.preventDefault();
    if (!canSubmit) return;
    setSubmitting(true);
    try {
      const updated = await updateMe({
        site_name: siteName.trim(),
        birth_year: Number(birthYear),
        gender,
        theme_id: themeId,
        font_id: fontId,
        onboarding_completed: true,
      });
      dispatch(profileUpdated(updated));
      navigate('/', { replace: true });
    } catch (error) {
      console.error('[Drewary] 가입 설정 저장 실패', error);
      if (error.code === 'SITE_NAME_TAKEN') {
        setNameCheck({ status: 'taken', message: error.message });
      }
      showAlert({ title: '저장하지 못했어요', message: error.message || '잠시 후 다시 시도해 주세요.' });
      setSubmitting(false);
    }
  }

  const nameMessageClass =
    nameCheck.status === 'available'
      ? 'text-[#4f7a3a]'
      : ['invalid', 'taken', 'error'].includes(nameCheck.status)
        ? 'text-accent'
        : 'text-ink-soft';

  return (
    <div className="hanji-bg flex min-h-dvh flex-col">
      <main className="flex flex-1 flex-col items-center px-4 pb-20 pt-10 sm:pt-14">
        <img src="/img/logo-main.png" alt="Drewary" className="h-auto w-[200px] sm:w-[250px]" />

        <h1 className="mt-8 break-keep text-center font-serif text-[26px] font-bold leading-snug text-ink sm:text-[36px]">
          반가워요! 나만의 일기장을 꾸며볼까요?
        </h1>
        <p className="mt-3 text-center text-[15px] text-ink-soft sm:text-[18px]">
          몇 가지만 알려주시면 Drewary를 바로 시작할 수 있어요.
        </p>

        <form
          onSubmit={handleSubmit}
          noValidate
          className="mt-10 w-full max-w-[1010px] rounded-[24px] border border-line bg-card px-5 py-9 shadow-[0_8px_30px_rgba(91,62,46,0.08)] sm:px-[64px] sm:py-[60px]"
        >
          {/* 1 기본 정보 */}
          <Section step={1} title="기본 정보">
            <label htmlFor="onboarding-name" className="mt-7 block text-[16px] font-bold text-ink sm:text-[18px]">
              닉네임
            </label>
            <div className="relative mt-3">
              <input
                id="onboarding-name"
                type="text"
                autoComplete="off"
                spellCheck={false}
                maxLength={SITE_NAME_MAX_LENGTH}
                value={siteName}
                onChange={(event) => setSiteName(event.target.value)}
                aria-describedby="onboarding-name-help"
                aria-invalid={['invalid', 'taken'].includes(nameCheck.status)}
                className={`${inputClass} pr-20`}
              />
              <span className="pointer-events-none absolute right-5 top-1/2 -translate-y-1/2 text-[15px] text-ink-soft sm:text-[17px]">
                {siteName.length}/{SITE_NAME_MAX_LENGTH}
              </span>
            </div>
            <p id="onboarding-name-help" aria-live="polite" className={`mt-3 text-[14px] sm:text-[16px] ${nameMessageClass}`}>
              {nameCheck.message || '닉네임은 2~10자로 입력해 주세요.'}
            </p>

            <div className="mt-8 grid gap-6 sm:grid-cols-[minmax(0,268px)_1fr] sm:gap-6">
              <div>
                <label htmlFor="onboarding-year" className="block text-[16px] font-bold text-ink sm:text-[18px]">
                  태어난 해
                </label>
                <div className="relative mt-3">
                  <input
                    id="onboarding-year"
                    type="text"
                    inputMode="numeric"
                    autoComplete="bday-year"
                    maxLength={4}
                    value={birthYear}
                    onChange={(event) => setBirthYear(event.target.value.replace(/\D/g, ''))}
                    aria-invalid={birthYearInvalid}
                    aria-describedby={birthYearInvalid ? 'onboarding-year-error' : undefined}
                    className={`${inputClass} pr-12`}
                  />
                  <span className="pointer-events-none absolute right-5 top-1/2 -translate-y-1/2 text-[17px] text-ink-soft">
                    년
                  </span>
                </div>
                {birthYearInvalid && (
                  <p id="onboarding-year-error" className="mt-2 text-[14px] text-accent">
                    1900~{CURRENT_YEAR} 사이로 입력해 주세요.
                  </p>
                )}
              </div>

              <fieldset>
                <legend className="text-[16px] font-bold text-ink sm:text-[18px]">성별</legend>
                <div className="mt-3 grid grid-cols-2 gap-3">
                  {[
                    { value: 'female', label: '여성' },
                    { value: 'male', label: '남성' },
                  ].map((option) => (
                    <button
                      key={option.value}
                      type="button"
                      aria-pressed={gender === option.value}
                      onClick={() => setGender(option.value)}
                      className={`${optionClass(gender === option.value)} text-[17px] sm:text-[19px]`}
                    >
                      {option.label}
                    </button>
                  ))}
                </div>
              </fieldset>
            </div>
          </Section>

          <hr className="my-10 border-line sm:my-[60px]" />

          {/* 2 일기 글씨체 */}
          <Section step={2} title="일기 글씨체" description="일기를 읽고 쓸 때 보이는 글씨체예요.">
            {fonts.status === 'loading' ? (
              <p className="mt-6 text-[15px] text-ink-soft">글씨체를 불러오는 중…</p>
            ) : fonts.status === 'error' ? (
              <LoadError label="글씨체" onRetry={loadFonts} />
            ) : (
              <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4 sm:gap-4">
                {fonts.items.map((font) => (
                  <button
                    key={font.id}
                    type="button"
                    aria-pressed={fontId === font.id}
                    onClick={() => setFontId(font.id)}
                    style={{ fontFamily: toCssFontFamily(font.family) }}
                    className={`${optionClass(fontId === font.id)} ${
                      isLargeFont(font.family) ? 'text-[27px]' : 'text-[19px]'
                    } !font-normal`}
                  >
                    {font.name}
                  </button>
                ))}
              </div>
            )}
          </Section>

          <hr className="my-10 border-line sm:my-[60px]" />

          {/* 3 그림체 */}
          <Section step={3} title="그림체" description="일기 그림과 한 주 만화가 이 그림체로 그려져요.">
            {themes.status === 'loading' ? (
              <p className="mt-6 text-[15px] text-ink-soft">그림체를 불러오는 중…</p>
            ) : themes.status === 'error' ? (
              <LoadError label="그림체" onRetry={loadThemes} />
            ) : (
              <div className="mt-6 grid grid-cols-3 gap-3 sm:grid-cols-5 sm:gap-4">
                {themes.items.map((theme) => (
                  <button
                    key={theme.id}
                    type="button"
                    aria-pressed={themeId === theme.id}
                    onClick={() => setThemeId(theme.id)}
                    className={`${optionClass(themeId === theme.id)} text-[16px] sm:text-[19px]`}
                  >
                    {theme.img_type}
                  </button>
                ))}
              </div>
            )}
          </Section>

          <button
            type="submit"
            disabled={!canSubmit}
            className="mt-12 h-[60px] w-full rounded-xl bg-brown text-[18px] font-bold text-white transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:cursor-not-allowed disabled:opacity-50 sm:mt-[60px] sm:h-[72px] sm:text-[21px]"
          >
            {submitting ? '저장하는 중…' : 'Drewary 시작하기'}
          </button>
          <p className="mt-6 text-center text-[14px] text-ink-soft sm:text-[16px]">
            글씨체와 그림체는 마이페이지 › 계정 설정에서 언제든 바꿀 수 있어요.
          </p>
        </form>
      </main>

      <Footer />
    </div>
  );
}

function Section({ step, title, description, children }) {
  return (
    <section aria-labelledby={`onboarding-step-${step}`}>
      <div className="flex items-center gap-3">
        <span
          aria-hidden="true"
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-slide text-[16px] font-bold text-ink sm:h-10 sm:w-10 sm:text-[18px]"
        >
          {step}
        </span>
        <h2 id={`onboarding-step-${step}`} className="font-serif text-[22px] font-bold text-ink sm:text-[26px]">
          {title}
        </h2>
      </div>
      {description && <p className="mt-1 text-[14px] text-ink-soft sm:text-[16px]">{description}</p>}
      {children}
    </section>
  );
}

function LoadError({ label, onRetry }) {
  return (
    <div className="mt-6 flex flex-wrap items-center gap-3">
      <p className="text-[15px] text-accent">{label}를 불러오지 못했어요.</p>
      <button
        type="button"
        onClick={onRetry}
        className="h-10 rounded-full border border-line bg-white px-4 text-[15px] text-ink hover:border-ink-soft"
      >
        다시 시도
      </button>
    </div>
  );
}
