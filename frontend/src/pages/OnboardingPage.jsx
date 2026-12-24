import { useEffect, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { Navigate, useNavigate } from 'react-router-dom';
import { updateMe } from '../api/userApi.js';
import { signOut } from '../api/supabaseClient.js';
import {
  BirthYearField,
  GenderField,
  isValidBirthYear,
  NicknameField,
} from '../components/account/AccountFields.jsx';
import CloudflareCredentialsCard from '../components/account/CloudflareCredentialsCard.jsx';
import { useAlert } from '../components/AlertDialog.jsx';
import Footer from '../components/Footer.jsx';
import useSiteNameCheck from '../hooks/useSiteNameCheck.js';
import { profileUpdated } from '../store/authSlice.js';

function readDraft(key) {
  if (!key) return {};
  try {
    return JSON.parse(sessionStorage.getItem(key) || '{}') || {};
  } catch {
    return {};
  }
}

function clearDraft(key) {
  if (!key) return;
  try { sessionStorage.removeItem(key); } catch { /* Storage may be unavailable. */ }
}

/**
 * 가입 설정 (/onboarding) — 소셜 로그인 후 처음 한 번.
 * 1 기본 정보(닉네임·태어난 해·성별) → [Drewary 시작하기]
 * 저장: PATCH /users/me { site_name, birth_year, gender, onboarding_completed: true }
 * 일기 글씨체·그림체 선택은 뺐다 (그림체는 일기 쓰기 화면에서 고름, 글씨체도 나중에 일기 쓰기 화면에서 고를 예정)
 * 기본 그림체(theme_id)는 저장하지 않는다. 그림체는 일기와 한주 만화를 만들 때마다 그 화면에서 고른다
 * 입력 칸·선택 버튼은 계정 설정 화면과 같이 쓴다 (components/account/AccountFields.jsx)
 */
export default function OnboardingPage() {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const showAlert = useAlert();
  const profile = useSelector((state) => state.auth.profile);
  const profileId = profile?.id ?? profile?.user_id;
  const draftKey = profileId ? `drawry:onboarding-draft:${profileId}` : null;
  const [draft] = useState(() => readDraft(draftKey));

  const [siteName, setSiteName] = useState(draft.siteName ?? profile?.site_name ?? '');
  const nameCheck = useSiteNameCheck(siteName);
  const [birthYear, setBirthYear] = useState(draft.birthYear ?? (profile?.birth_year ? String(profile.birth_year) : ''));
  const [gender, setGender] = useState(draft.gender ?? profile?.gender ?? null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!draftKey) return;
    try {
      sessionStorage.setItem(draftKey, JSON.stringify({ siteName, birthYear, gender }));
    } catch { /* Storage may be unavailable. */ }
  }, [draftKey, siteName, birthYear, gender]);

  // 이미 가입 설정을 마친 사용자는 메인으로
  if (profile?.onboarding_completed) return <Navigate to="/" replace />;

  const canSubmit =
    nameCheck.status === 'available' &&
    isValidBirthYear(birthYear) &&
    gender &&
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
        onboarding_completed: true,
      });
      clearDraft(draftKey);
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
        <div className="w-full max-w-[820px]">
          <button
            type="button"
            disabled={submitting}
            onClick={async () => {
              try {
                // 현재 브라우저 세션만 종료해 로그인 시작 화면에서 소셜 계정을 다시 고를 수 있게 한다.
                await signOut({ scope: 'local' });
                clearDraft(draftKey);
                navigate('/login', { replace: true });
              } catch (error) {
                console.error('[Drewary] 로그인 화면으로 돌아가기 실패', error);
                showAlert({ title: '돌아가지 못했어요', message: '잠시 후 다시 시도해 주세요.' });
              }
            }}
            className="mb-5 inline-flex items-center gap-2 rounded-lg px-2 py-2 text-[15px] font-medium text-ink-soft transition hover:bg-card hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:opacity-50"
          >
            <span aria-hidden="true" className="text-xl leading-none">←</span>
            처음으로 돌아가기
          </button>
        </div>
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
          className="mt-10 w-full max-w-[820px] rounded-[20px] border border-line bg-card px-5 py-8 sm:px-12 sm:py-11"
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


          <button
            type="submit"
            disabled={!canSubmit}
            className="mt-12 h-[60px] w-full rounded-xl bg-brown text-[17px] font-bold text-white transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:cursor-not-allowed disabled:opacity-50 sm:mt-[60px] sm:h-[72px] sm:text-[18px]"
          >
            {submitting ? '저장하는 중…' : 'Drewary 시작하기'}
          </button>
        </form>

        <CloudflareCredentialsCard />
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
