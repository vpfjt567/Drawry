import { useEffect, useRef, useState } from 'react';
import { removeFriend } from '../../api/friendApi.js';
import { useAlert, useConfirm } from '../AlertDialog.jsx';
import { CheckIcon, ChevronDownIcon } from '../icons.jsx';

/**
 * 친구 마이페이지 프로필 카드 오른쪽의 [✓ 친구 ▾] 버튼. 누르면 "친구 삭제"가 나온다.
 * 바깥을 누르거나 Esc, 포커스가 벗어나면 닫힌다.
 * - onRemoved: 삭제에 성공했을 때. 삭제하는 동안 다른 화면으로 옮겼으면 부르지 않는다.
 */
export default function FriendMenu({ friendId, name, onRemoved }) {
  const showAlert = useAlert();
  const confirm = useConfirm();
  const [open, setOpen] = useState(false);
  const [removing, setRemoving] = useState(false);
  const rootRef = useRef(null);
  const buttonRef = useRef(null);
  const mountedRef = useRef(false);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    if (!open) return undefined;
    const closeOutside = (event) => {
      if (!rootRef.current?.contains(event.target)) setOpen(false);
    };
    const closeOnEscape = (event) => {
      if (event.key !== 'Escape') return;
      setOpen(false);
      buttonRef.current?.focus();
    };
    document.addEventListener('pointerdown', closeOutside);
    document.addEventListener('focusin', closeOutside);
    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.removeEventListener('pointerdown', closeOutside);
      document.removeEventListener('focusin', closeOutside);
      document.removeEventListener('keydown', closeOnEscape);
    };
  }, [open]);

  async function handleRemove() {
    setOpen(false);
    buttonRef.current?.focus(); // 확인창을 닫으면 이 버튼으로 포커스가 돌아오게
    const ok = await confirm({
      title: '친구를 삭제할까요?',
      message: `${name}님과 더 이상 서로의 일기를 볼 수 없어요.`,
      confirmLabel: '삭제하기',
      danger: true,
    });
    if (!ok) return;
    setRemoving(true);
    try {
      await removeFriend(friendId);
      if (mountedRef.current) onRemoved();
    } catch (error) {
      console.error('[Drewary] 친구 삭제 실패', error);
      showAlert({ title: '삭제하지 못했어요', message: error.message || '잠시 후 다시 시도해 주세요.' });
    } finally {
      setRemoving(false);
    }
  }

  return (
    <div ref={rootRef} className="relative shrink-0">
      <button
        ref={buttonRef}
        type="button"
        onClick={() => setOpen((current) => !current)}
        aria-expanded={open}
        disabled={removing}
        className="inline-flex h-10 items-center gap-1.5 rounded-full bg-slide px-4 text-[15px] font-semibold text-ink transition hover:bg-line focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:cursor-wait disabled:opacity-60 sm:text-[16px]"
      >
        <CheckIcon className="h-4 w-4" strokeWidth={2.2} />
        {removing ? '삭제 중…' : '친구'}
        <ChevronDownIcon className={`h-4 w-4 transition-transform ${open ? 'rotate-180' : ''}`} strokeWidth={2.2} />
      </button>
      {open && (
        <div className="absolute right-0 top-full z-20 mt-2 rounded-xl border border-line bg-card p-1.5 shadow-[0_8px_24px_rgba(59,42,32,0.12)]">
          <button
            type="button"
            onClick={handleRemove}
            className="h-10 whitespace-nowrap rounded-lg px-4 text-[15px] text-accent transition hover:bg-slide focus-visible:outline-2 focus-visible:outline-brown"
          >
            친구 삭제
          </button>
        </div>
      )}
    </div>
  );
}
