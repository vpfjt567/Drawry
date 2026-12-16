import { useEffect, useState } from 'react';
import { useSelector } from 'react-redux';
import { Navigate, useSearchParams } from 'react-router-dom';
import { signInWithProvider } from '../api/supabaseClient.js';
import { hasPendingWithdraw } from '../api/withdrawFlow.js';
import Footer from '../components/Footer.jsx';
import LoadingScreen from '../components/LoadingScreen.jsx';
import SocialLoginButton from '../components/auth/SocialLoginButton.jsx';

/**
 * 로그인 실패 후 돌아온 주소(?error=... 또는 #error=...)에서 오류 정보를 꺼낸다.
 * Supabase는 실패 사유를 error / error_code / error_description 으로 붙여 준다.
 */
function readOAuthError(searchParams) {
  const hashParams = new URLSearchParams(window.location.hash.replace(/^#/, ''));
  const get = (key) => searchParams.get(key) || hashParams.get(key) || '';
  const error = get('error');
  if (!error) return null;
  return { error, code: get('error_code'), description: get('error_description') };
}

function toLoginErrorMessage({ error }) {
  if (error === 'access_denied') return '로그인이 취소되었어요. 다시 시도해 주세요.';
  return '로그인하지 못했어요. 잠시 후 다시 시도해 주세요.';
}

export default function LoginPage() {
  const sessionStatus = useSelector((state) => state.auth.sessionStatus);
  const [searchParams, setSearchParams] = useSearchParams();
  const [pendingProvider, setPendingProvider] = useState(null);
  const [message, setMessage] = useState('');

  // 소셜 로그인 실패로 돌아왔으면 안내 문구를 보여 주고, 새로고침 시 다시 뜨지 않도록 주소를 정리한다
  useEffect(() => {
    const oauthError = readOAuthError(searchParams);
    if (!oauthError) return;
    console.warn('[Drewary] 소셜 로그인 실패', oauthError);
    setMessage(toLoginErrorMessage(oauthError));
    window.history.replaceState(null, '', window.location.pathname); // # 부분까지 제거
    setSearchParams({}, { replace: true });
  }, [searchParams, setSearchParams]);

  // 소셜 로그인 화면으로 갔다가 브라우저 [뒤로가기]로 돌아오면, 브라우저가 떠나기 직전 화면(“이동 중…”)을
  // 그대로 되살린다(bfcache). 그때 버튼을 다시 누를 수 있게 상태를 초기화한다.
  useEffect(() => {
    function handlePageShow(event) {
      if (event.persisted) setPendingProvider(null);
    }
    window.addEventListener('pageshow', handlePageShow);
    return () => window.removeEventListener('pageshow', handlePageShow);
  }, []);

  if (sessionStatus === 'loading') return <LoadingScreen />;
  // 탈퇴 본인 확인(재로그인)으로 돌아온 경우에는 계정 설정으로 보내 탈퇴를 이어 간다
  if (sessionStatus === 'signedIn') return <Navigate to={hasPendingWithdraw() ? '/mypage/settings?withdraw=1' : '/'} replace />;

  async function handleLogin(provider) {
    setMessage('');
    setPendingProvider(provider);
    try {
      await signInWithProvider(provider); // 성공하면 카카오/네이버/구글 페이지로 이동
    } catch (error) {
      console.error('[Drewary] 소셜 로그인 시작 실패', error);
      setMessage(error.message || '로그인을 시작하지 못했어요. 잠시 후 다시 시도해 주세요.');
      setPendingProvider(null);
    }
  }

  return (
    <div className="hanji-bg flex min-h-dvh flex-col">
      <main className="flex flex-1 flex-col items-center px-4 pb-16 pt-10 sm:pt-12">
        <h1>
          <img src="/img/logo-main.png" alt="Drewary" className="h-auto w-[240px] sm:w-[280px]" />
        </h1>

        <p className="mt-6 font-sans text-[16px] text-ink-soft">그림으로 남기는 하루</p>
        <h2 className="mt-4 text-center font-serif text-[30px] font-bold leading-[1.45] text-ink sm:text-[34px]">
          오늘의 이야기를
          <br />한 장의 그림으로
        </h2>
        <p className="mt-5 text-center font-sans text-[15px] leading-[1.75] text-ink-soft sm:text-[16px]">
          일기를 쓰면 그림이 되고, 한 주가 모이면 만화가 돼요.
          <br />
          친구와 함께 서로의 하루를 나눠보세요.
        </p>

        <section
          aria-labelledby="login-title"
          className="mt-10 w-full max-w-[420px] rounded-[24px] border border-line bg-card px-6 py-10 shadow-[0_8px_30px_rgba(91,62,46,0.08)] sm:px-9"
        >
          <h3 id="login-title" className="text-center font-serif text-[24px] font-bold text-ink">
            시작하기
          </h3>
          <p className="mt-4 text-center font-sans text-[15px] leading-[1.6] text-ink-soft">
            소셜 계정으로 간편하게 로그인하세요.
            <br />
            처음이라면 자동으로 가입돼요.
          </p>

          <div className="mt-8 flex flex-col gap-3">
            {['kakao', 'naver', 'google'].map((provider) => (
              <SocialLoginButton
                key={provider}
                provider={provider}
                onClick={handleLogin}
                disabled={pendingProvider !== null}
                loading={pendingProvider === provider}
              />
            ))}
          </div>

          {/* 안내 문구 영역은 항상 두어 스크린리더가 변경을 읽게 하고, 비어 있을 때는 공간을 차지하지 않게 한다 */}
          <p role="status" aria-live="polite" className="text-center text-[14px] leading-[1.5] text-accent empty:hidden">
            {message && <span className="mt-4 block">{message}</span>}
          </p>
        </section>
      </main>

      <Footer />
    </div>
  );
}
