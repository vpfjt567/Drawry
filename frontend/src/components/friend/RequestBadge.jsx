// 받은 친구 요청 수 숫자 배지. 오른쪽 메뉴 '친구 추가'(layout/SideMenu.jsx)와 친구 추가 팝업의 '친구 요청' 탭(FriendAddModal.jsx)에서 같이 쓴다

/** 받은 친구 요청 수 배지 (99개 넘으면 99+). 보이는 방식(inline-flex/hidden)은 className으로 */
export default function RequestBadge({ count, className = '' }) {
  return (
    <span
      aria-hidden="true"
      className={`h-[18px] min-w-[18px] items-center justify-center rounded-full bg-accent px-1 text-[11px] font-bold leading-none text-white ${className}`}
    >
      {count > 99 ? '99+' : count}
    </span>
  );
}
