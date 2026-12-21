import { useEffect, useRef, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { getCurrentSession, getProviderAccessToken, signInWithProvider, signOut, supabase } from '../api/supabaseClient.js';
import { deleteMe, unlinkProvider, updateMe } from '../api/userApi.js';
import { clearWithdrawState, loadWithdrawState, saveWithdrawState } from '../api/withdrawFlow.js';
import {
  BirthYearField,
  GenderField,
  isValidBirthYear,
  NicknameField,
} from '../components/account/AccountFields.jsx';
import CloudflareCredentialsCard from '../components/account/CloudflareCredentialsCard.jsx';
import { useAlert, useConfirm } from '../components/AlertDialog.jsx';
import { ChevronLeftIcon } from '../components/icons.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import ChatbotButton from '../components/chat/ChatbotButton.jsx';
import useSiteNameCheck from '../hooks/useSiteNameCheck.js';
import { profileUpdated, selectEmail } from '../store/authSlice.js';

const PROVIDERS = {
  kakao: { label: '카카오', badge: 'K', className: 'bg-[#FEE500] text-[#191919]' },
  naver: { label: '네이버', badge: 'N', className: 'bg-[#03C75A] text-white' },
  google: { label: 'Google', badge: 'G', className: 'border border-[#DADCE0] bg-white text-[#4285F4]' },
};

const sectionTitle = 'font-serif text-[20px] text-ink sm:text-[22px]';
const readOnlyClass =
  'flex h-14 w-full items-center gap-2.5 rounded-xl border border-line bg-slide/60 px-5 text-[16px] text-ink-soft sm:text-[17px]';

/**
 * 계정 설정 (/mypage/settings) — 마이페이지 [계정 설정] 버튼
 * 계정 정보(보기만): 로그인 방식·이메일·가입일 (소셜 로그인이라 아이디 줄은 뺌)
 * 기본 정보(수정): 닉네임·태어난 해·성별 (테마: 일기 글씨체·그림체 선택은 뺐다)
 * [변경 사항 저장] → PATCH /users/me (바꾼 값만 보냄) → 마이페이지로 이동 + "저장했어요" 알림창
 */
export default function AccountSettingsPage() {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const showAlert = useAlert();
  const confirm = useConfirm();
  const profile = useSelector((state) => state.auth.profile);
  const email = useSelector(selectEmail);
  const joinedAt = useJoinedAt();

  const [siteName, setSiteName] = useState(profile?.site_name ?? '');
  const nameCheck = useSiteNameCheck(siteName, profile?.site_name ?? null);
  const [birthYear, setBirthYear] = useState(profile?.birth_year ? String(profile.birth_year) : '');
  const [gender, setGender] = useState(profile?.gender ?? null);
  const [saving, setSaving] = useState(false);
  const [withdrawing, setWithdrawing] = useState(false);
  const [searchParams, setSearchParams] = useSearchParams();
  const withdrawRunningRef = useRef(false); // 개발 모드(StrictMode)에서 두 번 실행되지 않게

  // 탈퇴 본인 확인(재로그인)을 마치고 돌아왔으면 이어서 진행
  useEffect(() => {
    if (searchParams.get('withdraw') !== '1' || !profile || withdrawRunningRef.current) return;
    withdrawRunningRef.current = true;
    setSearchParams({}, { replace: true }); // 새로고침해도 다시 실행되지 않게 주소 정리
    continueWithdraw();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams, profile]);

  if (!profile) {
    return (
      <MainLayout>
        <p className="mx-auto max-w-[560px] rounded-[24px] border border-line bg-card px-6 py-12 text-center text-[16px] text-ink-soft">
          계정 정보를 불러오지 못했어요. 잠시 후 다시 시도해 주세요.
        </p>
      </MainLayout>
    );
  }

  // 바뀐 값만 보낸다
  const changes = {};
  if (siteName.trim() !== (profile.site_name ?? '')) changes.site_name = siteName.trim();
  if (birthYear !== (profile.birth_year ? String(profile.birth_year) : '')) changes.birth_year = Number(birthYear);
  if (gender !== (profile.gender ?? null)) changes.gender = gender;
  const changed = Object.keys(changes).length > 0;
  const canSave = changed && nameCheck.status === 'available' && isValidBirthYear(birthYear) && gender && !saving;

  async function handleSubmit(event) {
    event.preventDefault();
    if (!canSave) return;
    setSaving(true);
    try {
      const updated = await updateMe(changes);
      dispatch(profileUpdated(updated));
      // 알림창은 화면 전체 공용이라 마이페이지로 넘어가도 그대로 보인다
      showAlert({ title: '저장했어요', message: '바꾼 내용이 계정에 반영됐어요.' });
      navigate('/mypage');
    } catch (error) {
      console.error('[Drewary] 계정 설정 저장 실패', error);
      if (error.code === 'SITE_NAME_TAKEN') nameCheck.setResult({ status: 'taken', message: error.message });
      showAlert({ title: '저장하지 못했어요', message: error.message || '잠시 후 다시 시도해 주세요.' });
      setSaving(false);
    }
  }

  /**
   * 회원 탈퇴 시작: 확인창 → 연결된 소셜마다 한 번씩 다시 로그인(본인 확인, 새 토큰 받기) → continueWithdraw
   * 연결 해제가 모두 성공해야만 계정이 삭제된다. 중간에 실패하면 계정은 그대로 남는다.
   */
  async function handleWithdraw() {
    if (withdrawing) return;
    const queue = (profile.providers ?? []).filter((name) => PROVIDERS[name]);
    const labels = queue.map((name) => PROVIDERS[name].label).join(', ');
    const ok = await confirm({
      title: '정말 탈퇴할까요?',
      message: queue.length
        ? `탈퇴하면 계정과 모든 일기·그림이 삭제되고 되돌릴 수 없어요. 본인 확인과 연결 해제를 위해 ${labels} 로그인을 한 번${queue.length > 1 ? '씩' : ''} 더 진행해요.`
        : '탈퇴하면 계정과 모든 일기·그림이 삭제되고 되돌릴 수 없어요.',
      confirmLabel: '탈퇴하기',
      danger: true,
    });
    if (!ok) return;
    setWithdrawing(true);

    // 소셜 연결이 없는 계정(예외적인 경우)은 바로 삭제
    if (queue.length === 0) {
      await finishWithdraw({ provider: null, token: null });
      return;
    }

    try {
      const session = await getCurrentSession();
      saveWithdrawState({ userId: session.user.id, queue, index: 0, startedAt: Date.now() });
      await signInWithProvider(queue[0]); // 소셜 로그인 화면으로 이동 → 로그인 화면 → ?withdraw=1 로 돌아옴
    } catch (error) {
      clearWithdrawState();
      failWithdraw(error);
    }
  }

  /** 재로그인하고 돌아왔을 때: 같은 사용자·방금 로그인했는지 확인 → 그 수단 연결 해제 → 다음 수단 재로그인 또는 탈퇴 */
  async function continueWithdraw() {
    const state = loadWithdrawState();
    if (!state) return;
    setWithdrawing(true);
    const provider = state.queue[state.index];
    try {
      const session = await getCurrentSession();
      // 다른 소셜 계정으로 로그인했으면 그 계정을 건드리지 않도록 즉시 중단
      if (!session || session.user.id !== state.userId) {
        clearWithdrawState();
        throw new Error('탈퇴하려던 계정과 다른 계정으로 로그인됐어요. 탈퇴를 멈췄어요.');
      }
      // 소셜 로그인 화면에서 취소하고 돌아온 경우 (새로 로그인하지 않음)
      const lastSignIn = Date.parse(session.user.last_sign_in_at ?? '');
      if (!(lastSignIn >= state.startedAt - 5000)) {
        clearWithdrawState();
        throw new Error(`${PROVIDERS[provider].label} 본인 확인이 완료되지 않아 탈퇴를 멈췄어요. 계정은 그대로예요.`);
      }
      const token = await getProviderAccessToken();
      const isLast = state.index === state.queue.length - 1;
      if (!isLast) {
        await unlinkProvider({ provider, providerAccessToken: token });
        const next = { ...state, index: state.index + 1, startedAt: Date.now() };
        saveWithdrawState(next);
        await signInWithProvider(next.queue[next.index]);
        return;
      }
      clearWithdrawState();
      await finishWithdraw({ provider, token });
    } catch (error) {
      clearWithdrawState();
      failWithdraw(error);
    }
  }

  /** 마지막 수단의 연결 해제 + 계정 삭제 (DELETE /users/me) → 이 브라우저 로그아웃 → 로그인 화면으로 */
  async function finishWithdraw({ provider, token }) {
    try {
      await deleteMe({ provider, providerAccessToken: token });
    } catch (error) {
      failWithdraw(error);
      return;
    }
    // 계정은 이미 지워졌으므로 로그아웃이 실패해도 안내는 보여 준다
    await signOut({ scope: 'local' }).catch((error) => console.error('[Drewary] 탈퇴 후 로그아웃 실패', error));
    showAlert({ title: '탈퇴했어요', message: '소셜 연결 해제와 계정 삭제를 모두 마쳤어요. 그동안 Drewary를 이용해 주셔서 고마워요.' });
  }

  function failWithdraw(error) {
    console.error('[Drewary] 회원 탈퇴 실패', error);
    showAlert({ title: '탈퇴하지 못했어요', message: error.message || '잠시 후 다시 시도해 주세요.' });
    setWithdrawing(false);
    withdrawRunningRef.current = false;
  }

  const provider = PROVIDERS[profile.providers?.[0]];

  return (
    <MainLayout>
      <div className="mx-auto max-w-[820px]">
        {/* 머리: 뒤로(마이페이지) + 제목 */}
        <div className="mb-6 flex items-center gap-2 sm:gap-3 lg:mb-8">
          <Link
            to="/mypage"
            aria-label="마이페이지로 돌아가기"
            className="-ml-2 flex h-10 w-10 items-center justify-center rounded-full text-ink transition hover:bg-slide focus-visible:outline-2 focus-visible:outline-brown"
          >
            <ChevronLeftIcon className="h-5 w-5" strokeWidth={2.2} />
          </Link>
          <h1 className="font-serif text-[26px] font-bold text-ink lg:text-[30px]">계정 설정</h1>
        </div>

        <form
          onSubmit={handleSubmit}
          noValidate
          className="rounded-[20px] border border-line bg-card px-5 py-8 sm:px-12 sm:py-11"
        >
          {/* 계정 정보 (보기만) */}
          <section aria-labelledby="account-info-title">
            <h2 id="account-info-title" className={sectionTitle}>
              계정 정보
            </h2>
            <dl className="mt-5 space-y-5">
              <ReadOnlyField label="로그인 방식">
                {provider ? (
                  <>
                    <span
                      aria-hidden="true"
                      className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[12px] font-bold ${provider.className}`}
                    >
                      {provider.badge}
                    </span>
                    {provider.label}
                  </>
                ) : (
                  '–'
                )}
              </ReadOnlyField>
              <ReadOnlyField label="이메일">{email || '–'}</ReadOnlyField>
              <ReadOnlyField label="가입일">{joinedAt || '–'}</ReadOnlyField>
            </dl>
          </section>

          <hr className="my-9 border-line sm:my-10" />

          {/* 기본 정보 */}
          <section aria-labelledby="account-basic-title">
            <h2 id="account-basic-title" className={sectionTitle}>
              기본 정보
            </h2>
            <div className="mt-5">
              <NicknameField id="settings-name" value={siteName} onChange={setSiteName} check={nameCheck} />
            </div>
            <div className="mt-7 grid gap-6 sm:grid-cols-[minmax(0,220px)_1fr]">
              <BirthYearField id="settings-year" value={birthYear} onChange={setBirthYear} />
              <GenderField value={gender} onChange={setGender} />
            </div>
          </section>

          <hr className="my-9 border-line sm:my-10" />

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={!canSave}
              className="h-14 rounded-full bg-brown px-8 text-[17px] font-bold text-white shadow-[0_4px_12px_rgba(59,42,32,0.2)] transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:cursor-not-allowed disabled:opacity-50"
            >
              {saving ? '저장하는 중…' : '변경 사항 저장'}
            </button>
          </div>
        </form>

        <CloudflareCredentialsCard />

        <div className="mt-6 flex justify-end">
          <button
            type="button"
            onClick={handleWithdraw}
            disabled={withdrawing}
            className="rounded text-[15px] text-ink-soft underline underline-offset-4 hover:text-ink focus-visible:outline-2 focus-visible:outline-brown"
          >
            {withdrawing ? '탈퇴하는 중…' : '회원 탈퇴'}
          </button>
        </div>
      </div>
      <ChatbotButton />
    </MainLayout>
  );
}

function ReadOnlyField({ label, children }) {
  return (
    <div>
      <dt className="text-[16px] font-bold text-ink sm:text-[18px]">{label}</dt>
      <dd className={`mt-3 ${readOnlyClass}`}>{children}</dd>
    </div>
  );
}

/** 가입일: 백엔드 프로필에 없어서 로그인 세션(Supabase 사용자 생성 시각)에서 가져온다. "2026년 11월 2일" */
function useJoinedAt() {
  const [joinedAt, setJoinedAt] = useState(null);
  useEffect(() => {
    let ignore = false;
    if (!supabase) return undefined; // Supabase 설정 전(개발 환경)
    supabase.auth
      .getSession()
      .then(({ data }) => {
        const createdAt = data.session?.user?.created_at;
        if (ignore || !createdAt) return;
        const date = new Date(createdAt);
        setJoinedAt(`${date.getFullYear()}년 ${date.getMonth() + 1}월 ${date.getDate()}일`);
      })
      .catch(() => {});
    return () => {
      ignore = true;
    };
  }, []);
  return joinedAt;
}
