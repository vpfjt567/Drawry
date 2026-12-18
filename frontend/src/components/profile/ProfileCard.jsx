/**
 * 마이페이지 맨 위 프로필 카드 (나의 마이페이지·친구 마이페이지 공용)
 * [이름] [action]                       [숫자 | 숫자]
 *                                        친구   토큰
 * - action: 이름 옆에 둘 버튼 (나: 계정 설정, 친구: 없음)
 * - stats: [{ label, value, onClick? }] — onClick이 있으면 버튼으로 (예: 친구 → 친구 목록)
 * - trailing: 오른쪽 끝에 둘 요소 (친구 마이페이지: [✓ 친구 ▾] 메뉴)
 */
export default function ProfileCard({ name, action = null, stats = [], trailing = null }) {
  return (
    <section
      aria-label="프로필"
      // 모바일(640px 미만): 이름 줄과 숫자를 위아래로 쌓고 가운데 정렬. trailing만 있으면(친구 마이페이지) 모바일에서도 이름과 한 줄
      className={`flex gap-5 rounded-[20px] border border-line bg-card px-6 py-6 sm:flex-row sm:items-center sm:justify-between sm:px-8 sm:py-6 ${
        trailing && stats.length === 0 ? 'flex-row items-center justify-between' : 'flex-col items-center'
      }`}
    >
      <div className="flex min-w-0 flex-wrap items-center justify-center gap-3 sm:justify-start sm:gap-4">
        <h1 className="min-w-0 break-all font-serif text-[26px] font-bold text-ink lg:text-[30px]">{name}</h1>
        {action}
      </div>
      {trailing}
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
      <span className="font-serif text-[22px] leading-tight text-ink sm:text-[24px]">{value}</span>
      <span className="mt-1 text-[14px] text-ink-soft sm:text-[15px]">{label}</span>
    </>
  );
  return (
    <li className="flex min-w-[88px] flex-col items-center px-4 first:pl-0 last:pr-0 sm:px-6">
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
