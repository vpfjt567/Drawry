/**
 * 전체 화면 로딩 (로그인 확인·프로필 불러오기).
 * 드로리 스피너 + 안내 글. 금방 끝나면 번쩍이지 않도록 0.3초 뒤에 나타난다 (.loading-appear, index.css)
 */
export default function LoadingScreen() {
  return (
    <div className="hanji-bg flex min-h-dvh items-center justify-center" role="status" aria-live="polite">
      <div className="loading-appear flex flex-col items-center gap-4">
        <img src="/img/drori-spinner.svg" alt="" className="h-32 w-32" draggable={false} />
        <p className="font-sans text-ink-soft">불러오는 중이에요…</p>
      </div>
    </div>
  );
}
