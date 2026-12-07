import { useState } from 'react';
import { useSelector } from 'react-redux';
import { signOut } from '../api/supabaseClient.js';
import Footer from '../components/Footer.jsx';

/** 로그인 후 임시 화면. 메인(캘린더/일기) 화면이 만들어지면 교체한다. */
export default function HomePage() {
  const { profile, profileStatus, profileError, isNewUser } = useSelector((state) => state.auth);
  const [signingOut, setSigningOut] = useState(false);

  async function handleSignOut() {
    setSigningOut(true);
    try {
      await signOut(); // AuthListener가 SIGNED_OUT을 받아 /login 으로 보낸다
    } catch (error) {
      console.error('[Drewary] 로그아웃 실패', error);
      setSigningOut(false);
    }
  }

  return (
    <div className="hanji-bg flex min-h-dvh flex-col">
      <main className="flex flex-1 flex-col items-center px-4 py-12">
        <img src="/img/logo-main.png" alt="Drewary" className="h-auto w-[200px]" />

        <section className="mt-8 w-full max-w-[420px] rounded-[24px] border border-line bg-card px-6 py-8 text-center sm:px-9">
          {profileStatus === 'loading' && <p className="font-sans text-ink-soft">내 정보를 불러오는 중이에요…</p>}

          {profileStatus === 'failed' && (
            <p className="font-sans text-accent">
              로그인은 되었지만 내 정보를 불러오지 못했어요.
              <br />
              <span className="text-[14px] text-ink-soft">{profileError?.message}</span>
            </p>
          )}

          {profileStatus === 'succeeded' && profile && (
            <>
              <h1 className="font-sans text-[24px] font-bold text-ink">{profile.nickname}님, 반가워요!</h1>
              {isNewUser && (
                <p className="mt-2 font-sans text-[15px] text-ink-soft">
                  Drewary에 처음 오셨네요. (닉네임 설정 화면 준비 중)
                </p>
              )}
            </>
          )}

          <button
            type="button"
            onClick={handleSignOut}
            disabled={signingOut}
            className="mt-6 h-11 rounded-xl border border-line bg-white px-6 font-sans text-[15px] text-ink transition hover:bg-paper-strong disabled:opacity-60"
          >
            {signingOut ? '로그아웃 중…' : '로그아웃'}
          </button>
        </section>
      </main>
      <Footer />
    </div>
  );
}
