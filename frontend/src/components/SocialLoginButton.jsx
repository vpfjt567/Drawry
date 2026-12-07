// 카카오·네이버·구글 로그인 버튼. 각 서비스 브랜드 가이드의 색상을 따른다.

function KakaoIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-6 w-6" aria-hidden="true">
      <path
        fill="#191919"
        d="M12 3.5c-5.25 0-9.5 3.33-9.5 7.44 0 2.66 1.78 4.99 4.46 6.31l-.91 3.33c-.08.3.26.54.52.37l3.97-2.63c.48.06.97.1 1.46.1 5.25 0 9.5-3.33 9.5-7.48S17.25 3.5 12 3.5Z"
      />
    </svg>
  );
}

function NaverIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
      <path fill="#FFFFFF" d="M15.56 12.85 8.15 2.5H2.5v19h5.94V11.15l7.41 10.35h5.65v-19h-5.94v10.35Z" />
    </svg>
  );
}

function GoogleIcon() {
  return (
    <svg viewBox="0 0 48 48" className="h-6 w-6" aria-hidden="true">
      <path
        fill="#EA4335"
        d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5Z"
      />
      <path
        fill="#4285F4"
        d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65Z"
      />
      <path
        fill="#FBBC05"
        d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19Z"
      />
      <path
        fill="#34A853"
        d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48Z"
      />
    </svg>
  );
}

const PROVIDERS = {
  kakao: {
    label: '카카오로 시작하기',
    Icon: KakaoIcon,
    className: 'bg-[#FEE500] text-black/85 hover:brightness-[0.97] focus-visible:outline-[#191919]',
  },
  naver: {
    label: '네이버로 시작하기',
    Icon: NaverIcon,
    className: 'bg-[#03C75A] text-white hover:brightness-[0.95] focus-visible:outline-[#03C75A]',
  },
  google: {
    label: 'Google로 시작하기',
    Icon: GoogleIcon,
    className:
      'border border-[#DADCE0] bg-white text-[#1F1F1F] hover:bg-[#F8F9FA] focus-visible:outline-[#4285F4]',
  },
};

export default function SocialLoginButton({ provider, onClick, disabled = false, loading = false }) {
  const { label, Icon, className } = PROVIDERS[provider];

  return (
    <button
      type="button"
      onClick={() => onClick(provider)}
      disabled={disabled}
      aria-busy={loading}
      className={`relative flex h-[52px] w-full items-center justify-center rounded-xl px-14 font-sans text-[16px] font-medium transition focus-visible:outline-2 focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:opacity-60 ${className}`}
    >
      <span className="absolute left-5 flex h-6 w-6 items-center justify-center">
        <Icon />
      </span>
      {loading ? '이동 중…' : label}
    </button>
  );
}
