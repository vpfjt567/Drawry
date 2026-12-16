// 팀원 (팀장이 맨 앞). 이름·역할을 바꾸려면 여기만 고치면 된다
const TEAM = [
  { name: '최병일', role: '팀장' },
  { name: '최형승', role: 'AI' },
  { name: '김유진', role: '프론트엔드' },
  { name: '신정욱', role: '백엔드' },
];

export default function Footer() {
  return (
    <footer className="border-t border-line bg-paper-strong">
      <div className="flex flex-wrap items-baseline justify-between gap-x-8 gap-y-3 px-4 py-6 sm:px-10 lg:px-[42px]">
        <div className="flex flex-wrap items-baseline gap-x-5 gap-y-1">
          <span className="font-serif text-[20px] text-ink">Drewary</span>
          <span className="font-sans text-[16px] text-ink-soft">일기와 함께 나를 그려간다</span>
        </div>
        <p className="flex flex-wrap items-baseline gap-x-2 gap-y-1 text-[14px] text-ink-soft">
          <span>© 2026 Team Drewary ·</span>
          {TEAM.map((member, index) => (
            <span key={member.name} className="whitespace-nowrap">
              <span className="text-ink">{member.name}</span>
              <span className="ml-1 text-[12px]">{member.role}</span>
              {index < TEAM.length - 1 && <span className="ml-2" aria-hidden="true">·</span>}
            </span>
          ))}
        </p>
      </div>
    </footer>
  );
}
