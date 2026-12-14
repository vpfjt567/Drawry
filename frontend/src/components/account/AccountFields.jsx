import { SITE_NAME_MAX_LENGTH } from '../../api/friendApi.js';

// 가입 설정(/onboarding)과 계정 설정(/mypage/settings)이 같이 쓰는 입력 칸·선택 버튼
// 선택 버튼 모양(optionClass)은 일기 글씨체·그림체 버튼(components/diary/DiaryStyleOptions.jsx)도 같이 쓴다

export const CURRENT_YEAR = new Date().getFullYear();

export function isValidBirthYear(value) {
  const year = Number(value);
  return /^\d{4}$/.test(value) && year >= 1900 && year <= CURRENT_YEAR;
}

export const inputClass =
  'h-14 w-full rounded-xl border border-line bg-white px-5 text-[17px] text-ink outline-none transition focus:border-brown focus:ring-1 focus:ring-brown sm:h-[60px]';
export const labelClass = 'block text-[16px] font-bold text-ink sm:text-[18px]';

const optionBase =
  'h-14 rounded-xl border px-3 transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown sm:h-[60px]';
export function optionClass(selected) {
  return `${optionBase} ${
    selected ? 'border-brown bg-brown font-bold text-white' : 'border-line bg-white text-ink hover:border-ink-soft'
  }`;
}

/** 닉네임 입력 + 글자 수 + 안내/확인 문구. check: useSiteNameCheck 결과 */
export function NicknameField({ id, value, onChange, check }) {
  const messageClass =
    check.status === 'available' && check.message
      ? 'text-[#4f7a3a]'
      : ['invalid', 'taken', 'error'].includes(check.status)
        ? 'text-accent'
        : 'text-ink-soft';
  return (
    <div>
      <label htmlFor={id} className={labelClass}>
        닉네임
      </label>
      <div className="relative mt-3">
        <input
          id={id}
          type="text"
          autoComplete="off"
          spellCheck={false}
          maxLength={SITE_NAME_MAX_LENGTH}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          aria-describedby={`${id}-help`}
          aria-invalid={['invalid', 'taken'].includes(check.status)}
          className={`${inputClass} pr-20`}
        />
        <span className="pointer-events-none absolute right-5 top-1/2 -translate-y-1/2 text-[15px] text-ink-soft sm:text-[17px]">
          {value.length}/{SITE_NAME_MAX_LENGTH}
        </span>
      </div>
      <p id={`${id}-help`} aria-live="polite" className={`mt-3 text-[14px] sm:text-[16px] ${messageClass}`}>
        {check.message || '닉네임은 2~10자로 입력해 주세요.'}
      </p>
    </div>
  );
}

/** 태어난 해 (숫자 4자리 + "년") */
export function BirthYearField({ id, value, onChange }) {
  const invalid = value.length === 4 && !isValidBirthYear(value);
  return (
    <div>
      <label htmlFor={id} className={labelClass}>
        태어난 해
      </label>
      <div className="relative mt-3">
        <input
          id={id}
          type="text"
          inputMode="numeric"
          autoComplete="bday-year"
          maxLength={4}
          value={value}
          onChange={(event) => onChange(event.target.value.replace(/\D/g, ''))}
          aria-invalid={invalid}
          aria-describedby={invalid ? `${id}-error` : undefined}
          className={`${inputClass} pr-12`}
        />
        <span className="pointer-events-none absolute right-5 top-1/2 -translate-y-1/2 text-[17px] text-ink-soft">년</span>
      </div>
      {invalid && (
        <p id={`${id}-error`} className="mt-2 text-[14px] text-accent">
          1900~{CURRENT_YEAR} 사이로 입력해 주세요.
        </p>
      )}
    </div>
  );
}

const GENDERS = [
  { value: 'female', label: '여성' },
  { value: 'male', label: '남성' },
];

/** 성별 (여성 / 남성) */
export function GenderField({ value, onChange }) {
  return (
    <fieldset>
      <legend className={labelClass}>성별</legend>
      <div className="mt-3 grid grid-cols-2 gap-3">
        {GENDERS.map((option) => (
          <button
            key={option.value}
            type="button"
            aria-pressed={value === option.value}
            onClick={() => onChange(option.value)}
            className={`${optionClass(value === option.value)} text-[16px] sm:text-[17px]`}
          >
            {option.label}
          </button>
        ))}
      </div>
    </fieldset>
  );
}
