import { isLargeFont, toCssFontFamily } from '../../api/fontApi.js';
import { optionClass } from '../account/AccountFields.jsx';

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
    <div className={`${className} grid grid-cols-3 gap-3 sm:grid-cols-5 sm:gap-4`}>
      {themes.items.map((theme) => (
        <button
          key={theme.id}
          type="button"
          aria-pressed={value === theme.id}
          onClick={() => onChange(theme.id)}
          disabled={disabled}
          className={`${optionClass(value === theme.id)} text-[16px] sm:text-[17px] disabled:cursor-not-allowed disabled:opacity-60`}
        >
          {theme.img_type}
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
