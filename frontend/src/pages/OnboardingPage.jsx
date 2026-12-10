import { useEffect, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { Navigate, useNavigate } from 'react-router-dom';
import { updateMe } from '../api/userApi.js';
import {
  BirthYearField,
  FontOptions,
  GenderField,
  isValidBirthYear,
  NicknameField,
  ThemeOptions,
} from '../components/account/AccountFields.jsx';
import { useAlert } from '../components/AlertDialog.jsx';
import Footer from '../components/Footer.jsx';
import useSiteNameCheck from '../hooks/useSiteNameCheck.js';
import useStyleOptions from '../hooks/useStyleOptions.js';
import { profileUpdated } from '../store/authSlice.js';

const DEFAULT_THEME_NAME = '수채화'; // 시안 기본 선택

/**
 * 가입 설정 (/onboarding) — 소셜 로그인 후 처음 한 번.
 * 1 기본 정보(닉네임·태어난 해·성별) 2 일기 글씨체 3 그림체 → [Drewary 시작하기]
 * 저장: PATCH /users/me { site_name, birth_year, gender, theme_id, font_id, onboarding_completed: true }
 * 입력 칸·선택 버튼은 계정 설정 화면과 같이 쓴다 (components/account/AccountFields.jsx)
 */
export default function OnboardingPage() {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const showAlert = useAlert();
  const profile = useSelector((state) => state.auth.profile);

  const [siteName, setSiteName] = useState(profile?.site_name ?? '');
  const nameCheck = useSiteNameCheck(siteName);
  const [birthYear, setBirthYear] = useState(profile?.birth_year ? String(profile.birth_year) : '');
  const [gender, setGender] = useState(profile?.gender ?? null);
  const { fonts, themes, reloadFonts, reloadThemes } = useStyleOptions();
  const [fontId, setFontId] = useState(profile?.font_id ?? null);
  const [themeId, setThemeId] = useState(profile?.theme_id ?? null);
  const [submitting, setSubmitting] = useState(false);

  // 목록을 받으면 기본 선택: 글씨체는 첫 번째(고운바탕), 그림체는 수채화
  useEffect(() => {
    if (fonts.status !== 'done') return;
    setFontId((current) => (fonts.items.some((item) => item.id === current) ? current : (fonts.items[0]?.id ?? null)));
  }, [fonts]);
  useEffect(() => {
    if (themes.status !== 'done') return;
    setThemeId((current) => {
      if (themes.items.some((item) => item.id === current)) return current;
      return (themes.items.find((item) => item.img_type === DEFAULT_THEME_NAME) ?? themes.items[0])?.id ?? null;
    });
  }, [themes]);

  // 이미 가입 설정을 마친 사용자는 메인으로
  if (profile?.onboarding_completed) return <Navigate to="/" replace />;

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
        nameCheck.setResult({ status: 'taken', message: error.message });
      }
      showAlert({ title: '저장하지 못했어요', message: error.message || '잠시 후 다시 시도해 주세요.' });
      setSubmitting(false);
    }
  }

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
            <div className="mt-7">
              <NicknameField id="onboarding-name" value={siteName} onChange={setSiteName} check={nameCheck} />
            </div>
            <div className="mt-8 grid gap-6 sm:grid-cols-[minmax(0,268px)_1fr] sm:gap-6">
              <BirthYearField id="onboarding-year" value={birthYear} onChange={setBirthYear} />
              <GenderField value={gender} onChange={setGender} />
            </div>
          </Section>

          <hr className="my-10 border-line sm:my-[60px]" />

          {/* 2 일기 글씨체 */}
          <Section step={2} title="일기 글씨체" description="일기를 읽고 쓸 때 보이는 글씨체예요.">
            <FontOptions fonts={fonts} value={fontId} onChange={setFontId} onRetry={reloadFonts} />
          </Section>

          <hr className="my-10 border-line sm:my-[60px]" />

          {/* 3 그림체 */}
          <Section step={3} title="그림체" description="일기 그림과 한 주 만화가 이 그림체로 그려져요.">
            <ThemeOptions themes={themes} value={themeId} onChange={setThemeId} onRetry={reloadThemes} />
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
