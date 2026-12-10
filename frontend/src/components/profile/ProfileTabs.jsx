/**
 * 마이페이지 탭 (나의 일기 / 주간 만화). 선택된 탭은 갈색 밑줄.
 * tabs: [{ id, label }], value: 선택된 탭 id, onChange(id)
 * 탭 내용은 <ProfileTabPanel id=...>로 감싼다 (aria 연결용).
 */
export default function ProfileTabs({ tabs, value, onChange, idPrefix = 'profile' }) {
  function handleKeyDown(event) {
    const index = tabs.findIndex((tab) => tab.id === value);
    let next = null;
    if (event.key === 'ArrowRight') next = (index + 1) % tabs.length;
    if (event.key === 'ArrowLeft') next = (index - 1 + tabs.length) % tabs.length;
    if (next === null) return;
    event.preventDefault();
    onChange(tabs[next].id);
    document.getElementById(`${idPrefix}-tab-${tabs[next].id}`)?.focus();
  }

  return (
    <div role="tablist" aria-label="마이페이지 메뉴" className="flex border-b border-line" onKeyDown={handleKeyDown}>
      {tabs.map((tab) => {
        const selected = tab.id === value;
        return (
          <button
            key={tab.id}
            id={`${idPrefix}-tab-${tab.id}`}
            type="button"
            role="tab"
            aria-selected={selected}
            aria-controls={`${idPrefix}-panel-${tab.id}`}
            tabIndex={selected ? 0 : -1}
            onClick={() => onChange(tab.id)}
            className={`-mb-px flex-1 border-b-[3px] pb-4 pt-2 text-[17px] transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown sm:text-[18px] ${
              selected ? 'border-brown font-bold text-ink' : 'border-transparent text-ink-soft hover:text-ink'
            }`}
          >
            {tab.label}
          </button>
        );
      })}
    </div>
  );
}

export function ProfileTabPanel({ id, idPrefix = 'profile', children }) {
  return (
    <div id={`${idPrefix}-panel-${id}`} role="tabpanel" aria-labelledby={`${idPrefix}-tab-${id}`} className="mt-8">
      {children}
    </div>
  );
}
