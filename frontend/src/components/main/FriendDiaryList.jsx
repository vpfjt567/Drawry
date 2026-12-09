import { useSelector } from 'react-redux';
import { useAlert } from '../AlertDialog.jsx';

/** 30 → '30분 전', 60 → '1시간 전', 1440 → '어제', 2880 → '2일 전' */
function formatTimeAgo(minutesAgo) {
  if (minutesAgo < 1) return '방금 전';
  if (minutesAgo < 60) return `${minutesAgo}분 전`;
  const hours = Math.floor(minutesAgo / 60);
  if (hours < 24) return `${hours}시간 전`;
  const days = Math.floor(hours / 24);
  return days === 1 ? '어제' : `${days}일 전`;
}

/**
 * 친구의 일기 목록.
 * 넓은 화면(xl, 1280px 이상)에서는 목록 상자 높이를 옆의 "한주 만화" 슬라이드와 똑같이 맞춘다.
 *  - 목록이 짧아도(예: 3개) 상자는 같은 높이를 유지하고,
 *  - 칸 높이는 상자 높이의 1/5 → 항상 5개가 꽉 차게 보이고, 6번째부터는 상자 안에서 스크롤된다.
 * 좁은 화면(1280px 미만)에서는 칸 높이를 84px로 고정하고, 상자를 5칸 높이(440px)까지만 키운다 → 6번째부터 스크롤.
 * 그래서 상자 자체는 높이를 만들지 않고(absolute), 부모 행(row)의 높이를 따라간다.
 */
export default function FriendDiaryList({ className = '' }) {
  const friendDiaries = useSelector((state) => state.diary.friendDiaries);
  const showAlert = useAlert();

  const notReady = () =>
    showAlert({ title: '준비 중이에요', message: '친구의 일기 보기는 곧 만나볼 수 있어요.' });

  return (
    <div className={`relative rounded-[20px] border border-line bg-card ${className}`}>
      {/* 440px = 칸 84px × 5 + 구분선 1px × 4 + 위아래 여백 16px */}
      <div className="thin-scrollbar max-h-[440px] overflow-y-auto px-3 py-2 xl:absolute xl:inset-0 xl:max-h-none">
        {friendDiaries.length === 0 ? (
          <p className="flex h-full min-h-[200px] items-center justify-center text-[15px] text-ink-soft">
            아직 친구의 새 일기가 없어요.
          </p>
        ) : (
          <ul className="divide-y divide-line xl:grid xl:h-full xl:auto-rows-[20%]">
            {friendDiaries.map((item) => (
              <li key={item.id} className="xl:min-h-0">
                <button
                  type="button"
                  onClick={notReady}
                  className="flex h-[84px] w-full items-center gap-4 rounded-xl px-3 text-left xl:h-full transition hover:bg-slide/50 focus-visible:outline-2 focus-visible:outline-brown"
                >
                  <span
                    aria-hidden="true"
                    className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-slide text-[17px] font-semibold text-ink-soft"
                  >
                    {item.name.slice(0, 1)}
                  </span>
                  <span className="min-w-0">
                    <span className="block text-[14px] text-ink-soft">
                      {item.name} · {formatTimeAgo(item.minutesAgo)}
                    </span>
                    <span className="mt-0.5 block truncate text-[17px] font-normal text-dark">{item.title}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
