export default function LoadingScreen() {
  return (
    <div className="hanji-bg flex min-h-dvh items-center justify-center" role="status" aria-live="polite">
      <p className="font-sans text-ink-soft">불러오는 중이에요…</p>
    </div>
  );
}
