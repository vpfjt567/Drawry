import { Link } from 'react-router-dom';
import Footer from '../Footer.jsx';
import MainHeaderIntro from '../main/MainHeaderIntro.jsx';
import SideMenu from './SideMenu.jsx';

/** 로그인 후 공통 화면 틀: 로고 + 소개 문구·기록 요약 + 본문(한지 배경) + 오른쪽 메뉴 + 푸터 */
export default function MainLayout({ children }) {
  return (
    // 1024px 미만: 메뉴가 화면 아래 고정 바(약 67px)라서, 그만큼 아래 여백을 둬 푸터가 가려지지 않게 한다
    <div className="flex min-h-dvh flex-col pb-[calc(72px+env(safe-area-inset-bottom))] lg:pb-0">
      {/* overflow-x-clip: 오른쪽 메뉴가 넓어지는 0.2초 동안 화면 밖으로 넘치는 메뉴 내용을 가려 가로 스크롤이 생기지 않게 한다.
          (hidden을 쓰면 메뉴의 sticky가 풀리므로 clip) */}
      <div className="flex flex-1 flex-col lg:flex-row lg:overflow-x-clip">
        <div className="hanji-bg flex min-w-0 flex-1 flex-col">
          <header className="flex flex-col items-center pb-10 pt-5 lg:pb-12">
            <Link to="/" aria-label="Drewary 메인으로" className="rounded-lg focus-visible:outline-2 focus-visible:outline-brown">
              <img src="/img/logo-main.png" alt="Drewary" className="h-auto w-[200px] lg:w-[232px]" />
            </Link>
            <MainHeaderIntro />
          </header>
          {/* 본문이 짧아도 화면 아래까지 채운다 (챗봇 버튼이 화면 아래에 오도록). 푸터 위 여백: 1024px 미만 32px, 이상 64px */}
          <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 pb-8 sm:px-8 lg:px-[54px] lg:pb-16">{children}</main>
        </div>
        <SideMenu />
      </div>
      <Footer />
    </div>
  );
}
