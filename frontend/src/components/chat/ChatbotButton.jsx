import { useState } from 'react';
import ChatbotModal from './ChatbotModal.jsx';

/**
 * 오른쪽 아래 챗봇 버튼. 스크롤해도 화면 아래쪽에 따라온다(sticky).
 * - 넓은 화면(1808px 이상): 본문 오른쪽 바깥 여백(본문 ~ 오른쪽 메뉴 사이) 한가운데에 떠서 내용을 가리지 않는다.
 *   여백 너비 = 본문 안쪽 여백 54px + 본문 바깥 여백 (100vw - 오른쪽 메뉴 268px - 본문 최대 너비 1440px) / 2
 *   1808px부터 여백이 104px 이상이라 80px 버튼이 들어간다.
 * - 그보다 좁으면: 본문 오른쪽 끝에 맞춰 내용 위에 겹쳐 뜬다.
 * - 1024px 미만: 하단 메뉴 바(약 67px) 13px 위에 뜬다. 1024px 이상은 화면 아래에서 32px.
 * - top과 bottom을 함께 줘서 본문이 짧아도 화면 아래에 붙는다 (top = 화면 높이 - bottom 여백 - 버튼 높이).
 *   MainLayout의 <main>이 화면 높이를 채워야 동작한다.
 */
export default function ChatbotButton() {
  const [open, setOpen] = useState(false);

  return (
    <>
      {/* 위아래 여백: 1024px 미만은 마지막 카드와 푸터 사이 96px의 가운데에 오도록 위 16px·아래 16px
          (아래는 MainLayout 본문 여백 32px에서 16px을 당긴다). 1024px 이상은 위 40px */}
      <div className="pointer-events-none sticky top-[calc(100dvh_-_80px_-_env(safe-area-inset-bottom)_-_64px)] bottom-[calc(80px+env(safe-area-inset-bottom))] flex justify-end lg:top-[calc(100dvh_-_32px_-_80px)] lg:bottom-8 max-lg:mt-4 max-lg:-mb-4 lg:mt-10">
        <button
          type="button"
          aria-label="AI 챗봇과 대화하기"
          onClick={() => setOpen(true)}
          className="pointer-events-auto flex h-16 w-16 items-center justify-center rounded-full border border-line bg-paper shadow-[0_8px_24px_rgba(59,42,32,0.28)] transition hover:scale-105 hover:bg-slide focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown lg:h-20 lg:w-20 min-[1808px]:translate-x-[calc((54px_+_(100vw_-_1708px)_/_2)_/_2_+_40px)]"
        >
          {/* 챗봇 캐릭터 그림 (public/img/drawy.png) */}
          <img src="/img/drawy.png" alt="" className="h-11 w-11 object-contain lg:h-14 lg:w-14" draggable={false} />
        </button>
      </div>
      {open && <ChatbotModal onClose={() => setOpen(false)} />}
    </>
  );
}
