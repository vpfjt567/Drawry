import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import FriendList from '../components/friend/FriendList.jsx';
import { ChevronLeftIcon } from '../components/icons.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import ChatbotButton from '../components/chat/ChatbotButton.jsx';
import { OPEN_FRIEND_ADD_EVENT } from '../components/main/FriendNewsList.jsx';

/**
 * 친구 목록 (/mypage/friends) — 2026-12-24부터 화면에서 가는 버튼은 없고 주소로만 열린다 (친구 관리 팝업이 대신함)
 * < 친구 목록 N
 * [닉네임 ................ 친구 삭제]  ← 닉네임(site_name)만 보여 준다
 * 목록은 친구 관리 팝업의 "친구 목록" 탭과 같이 쓴다 (friend/FriendList.jsx)
 */
export default function FriendListPage() {
  const navigate = useNavigate();
  const [count, setCount] = useState(null); // 불러오기 전에는 숫자를 숨김

  return (
    <MainLayout>
      <div className="mx-auto max-w-[820px]">
        {/* 머리: 뒤로(마이페이지) + 제목 + 친구 수 */}
        <div className="mb-6 flex items-center gap-2 sm:gap-3 lg:mb-8">
          <Link
            to="/mypage"
            aria-label="마이페이지로 돌아가기"
            className="-ml-2 flex h-10 w-10 items-center justify-center rounded-full text-ink transition hover:bg-slide focus-visible:outline-2 focus-visible:outline-brown"
          >
            <ChevronLeftIcon className="h-5 w-5" strokeWidth={2.2} />
          </Link>
          <h1 className="font-serif text-[26px] font-bold text-ink lg:text-[30px]">
            친구 목록
            {count !== null && <span className="ml-2.5 font-normal">{count}</span>}
          </h1>
        </div>

        <div className="rounded-[20px] border border-line bg-card px-3 py-3 sm:px-8 sm:py-4">
          <FriendList
            onCountChange={setCount}
            onSelect={(friendId) => navigate(`/friends/${friendId}`)}
            // 오른쪽 메뉴의 친구 관리 팝업을 친구 찾기 탭으로 연다 (layout/SideMenu.jsx가 이 이벤트를 듣는다)
            onAdd={() => window.dispatchEvent(new Event(OPEN_FRIEND_ADD_EVENT))}
          />
        </div>
      </div>
      <ChatbotButton />
    </MainLayout>
  );
}
