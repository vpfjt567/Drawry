import { Link } from 'react-router-dom';
import Footer from '../Footer.jsx';
import SideMenu from './SideMenu.jsx';

/** 로그인 후 공통 화면 틀: 로고 + 본문(한지 배경) + 오른쪽 메뉴 + 푸터 */
export default function MainLayout({ children }) {
  return (
    // 1024px 미만: 메뉴가 화면 아래 고정 바(약 67px)라서, 그만큼 아래 여백을 둬 푸터가 가려지지 않게 한다
    <div className="flex min-h-dvh flex-col pb-[calc(72px+env(safe-area-inset-bottom))] lg:pb-0">
      <div className="flex flex-1 flex-col lg:flex-row">
        <div className="hanji-bg min-w-0 flex-1">
          <header className="flex justify-center pb-12 pt-5 lg:pb-[72px] lg:pt-5">
            <Link to="/" aria-label="Drewary 메인으로" className="rounded-lg focus-visible:outline-2 focus-visible:outline-brown">
              <img src="/img/logo-main.png" alt="Drewary" className="h-auto w-[200px] lg:w-[256px]" />
            </Link>
          </header>
          <main className="mx-auto w-full max-w-[1440px] px-4 pb-16 sm:px-8 lg:px-[54px]">{children}</main>
        </div>
        <SideMenu />
      </div>
      <Footer />
    </div>
  );
}
