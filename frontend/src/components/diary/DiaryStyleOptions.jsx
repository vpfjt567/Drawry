import { isLargeFont, toCssFontFamily } from '../../api/fontApi.js';
import { optionClass } from '../account/AccountFields.jsx';
import { themeIcon } from '../../utils/themeIcons.js';

// 일기 글씨체·그림체 선택 버튼 (일기 쓰기 화면)
// 가입 설정에 있던 것을 옮겨 왔다. 앞으로 백엔드에서 일기마다 글씨체·그림체(font_id·theme_id)를 저장할 예정

/** 일기 글씨체 버튼들 (각 버튼은 그 글씨체로 보여 준다). fonts: { status: 'loading'|'done'|'error', items: [{ id, name, family }] } */
export function FontOptions({ fonts, value, onChange, onRetry, className = 'mt-6', disabled = false }) {
  if (fonts.status === 'loading') return <p className={`${className} text-[15px] text-ink-soft`}>글씨체를 불러오는 중…</p>;
  if (fonts.status === 'error') return <LoadError className={className} label="글씨체" onRetry={onRetry} />;
  return (
    <div className={`${className} grid grid-cols-2 gap-3 sm:grid-cols-4 sm:gap-4`}>
      {fonts.items.map((font) => (
        <button
          key={font.id}
          type="button"
          aria-pressed={value === font.id}
          onClick={() => onChange(font.id)}
          disabled={disabled}
          style={{ fontFamily: toCssFontFamily(font.family) }}
          className={`${optionClass(value === font.id)} ${isLargeFont(font.family) ? 'text-[24px]' : 'text-[17px]'} !font-normal disabled:cursor-not-allowed disabled:opacity-60`}
        >
          {font.name}
        </button>
      ))}
    </div>
  );
}

/** 그림체 버튼들. themes: { status, items: [{ id, img_type }] } */
export function ThemeOptions({ themes, value, onChange, onRetry, className = 'mt-6', disabled = false }) {
  if (themes.status === 'loading') return <p className={`${className} text-[15px] text-ink-soft`}>그림체를 불러오는 중…</p>;
  if (themes.status === 'error') return <LoadError className={className} label="그림체" onRetry={onRetry} />;
  return (
    // 카드 모양은 한주 만화 만들기의 재료 선택과 같게 (선택: 연한 살구색 배경 + 갈색 테두리)
    <div className={`${className} grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-5`}>
      {themes.items.map((theme) => (
        <button
          key={theme.id}
          type="button"
          aria-pressed={value === theme.id}
          onClick={() => onChange(theme.id)}
          disabled={disabled}
          className={`flex min-h-[96px] flex-col items-center justify-center gap-2 rounded-[14px] border p-3 text-center transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:cursor-not-allowed disabled:opacity-60 ${
            value === theme.id
              ? 'border-brown bg-[#fbede5] text-[#8d472b] shadow-[0_0_0_1px_#a95e3d]'
              : 'border-[#e4ddd4] bg-white text-ink hover:border-brown'
          }`}
        >
          <span aria-hidden="true" className="text-2xl">{themeIcon(theme.img_type)}</span>
          <strong className="text-sm">{theme.img_type}</strong>
        </button>
      ))}
    </div>
  );
}

function LoadError({ label, onRetry, className }) {
  return (
    <div className={`${className} flex flex-wrap items-center gap-3`}>
      <p className="text-[15px] text-accent">{label}를 불러오지 못했어요.</p>
      <button
        type="button"
        onClick={onRetry}
        className="h-10 rounded-full border border-line bg-white px-4 text-[15px] text-ink hover:border-ink-soft"
      >
        다시 시도
      </button>
    </div>
  );
}
