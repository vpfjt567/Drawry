/**
 * 마이페이지 맨 위 프로필 카드 (나의 마이페이지·친구 마이페이지 공용)
 * [이름] [action]                       [숫자 | 숫자]
 *                                        친구   토큰
 * - action: 이름 옆에 둘 버튼 (나: 계정 설정, 친구: 없음)
 * - stats: [{ label, value, onClick? }] — onClick이 있으면 버튼으로 (예: 친구 → 친구 목록)
 */
export default function ProfileCard({ name, action = null, stats = [] }) {
  return (
    <section
      aria-label="프로필"
      className="flex flex-col gap-5 rounded-[20px] border border-line bg-card px-6 py-6 sm:flex-row sm:items-center sm:justify-between sm:px-10 sm:py-8"
    >
      <div className="flex min-w-0 flex-wrap items-center gap-3 sm:gap-4">
        <h1 className="min-w-0 break-all font-serif text-[28px] font-bold text-ink sm:text-[32px]">{name}</h1>
        {action}
      </div>
      {stats.length > 0 && (
        <ul className="flex shrink-0 items-center divide-x divide-line">
          {stats.map((stat) => (
            <Stat key={stat.label} {...stat} />
          ))}
        </ul>
      )}
    </section>
  );
}

function Stat({ label, value, onClick }) {
  // 숫자(위) + 이름(아래)
  const content = (
    <>
      <span className="font-serif text-[26px] leading-tight text-ink sm:text-[30px]">{value}</span>
      <span className="mt-1 text-[14px] text-ink-soft sm:text-[15px]">{label}</span>
    </>
  );
  return (
    <li className="flex min-w-[88px] flex-col items-center px-4 first:pl-0 last:pr-0 sm:min-w-[110px] sm:px-6">
      {onClick ? (
        <button
          type="button"
          onClick={onClick}
          aria-label={`${label} ${value}`}
          className="flex flex-col items-center rounded-lg px-2 py-1 transition hover:bg-slide/60 focus-visible:outline-2 focus-visible:outline-brown"
        >
          {content}
        </button>
      ) : (
        content
      )}
    </li>
  );
}
