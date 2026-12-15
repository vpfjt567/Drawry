import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { CloseIcon } from './icons.jsx';

/**
 * 디자인에 맞춘 알림창·확인창. 브라우저 기본 <dialog>를 사용해 Esc·포커스 이동을 기본으로 지원한다.
 * - 알림: const showAlert = useAlert(); showAlert({ title: '...', message: '...' });
 * - 확인: const confirm = useConfirm();
 *         if (await confirm({ title, message, confirmLabel: '삭제하기', danger: true })) { ... }
 *         [확인 버튼] → true, [취소] → false, [닫기·Esc] → dismissValue (기본 false)
 */
const AlertContext = createContext(() => {});
const ConfirmContext = createContext(async () => false);

export function useAlert() {
  return useContext(AlertContext);
}

export function useConfirm() {
  return useContext(ConfirmContext);
}

export function AlertProvider({ children }) {
  // 알림: { title, message } / 확인: { title, message, confirmLabel, cancelLabel, danger, resolve }
  const [dialog, setDialog] = useState(null);
  const showAlert = useCallback(
    (next) =>
      setDialog((current) => {
        current?.resolve?.(false); // 열려 있던 확인창은 취소로 처리
        return next;
      }),
    [],
  );
  const confirm = useCallback(
    (options) =>
      new Promise((resolve) => {
        setDialog({ ...options, resolve });
      }),
    [],
  );

  // 닫힐 때 확인창이면 결과(true/false)를 돌려준다
  const close = useCallback((result = false) => {
    setDialog((current) => {
      current?.resolve?.(result);
      return null;
    });
  }, []);

  return (
    <AlertContext.Provider value={showAlert}>
      <ConfirmContext.Provider value={confirm}>
        {children}
        <AlertDialog dialog={dialog} onClose={close} />
      </ConfirmContext.Provider>
    </AlertContext.Provider>
  );
}

function AlertDialog({ dialog, onClose }) {
  const dialogRef = useRef(null);
  const isConfirm = Boolean(dialog?.resolve);
  const dismissValue = dialog && Object.hasOwn(dialog, 'dismissValue') ? dialog.dismissValue : false;

  useEffect(() => {
    const element = dialogRef.current;
    if (!element) return;
    if (dialog && !element.open) element.showModal();
    if (!dialog && element.open) element.close();
  }, [dialog]);

  return (
    <dialog
      ref={dialogRef}
      className="app-dialog m-auto w-[calc(100%-32px)] max-w-[360px] rounded-[20px] border border-line bg-card p-0 text-ink shadow-[0_12px_40px_rgba(59,42,32,0.18)]"
      aria-labelledby="alert-title"
      aria-describedby="alert-message"
      // Esc로 닫힌 경우. 확인창을 닫자마자 다른 알림창을 띄우면(예: 탈퇴하기 → "탈퇴했어요")
      // 늦게 도착한 close 이벤트가 새 알림창을 닫지 않도록, 실제로 닫혀 있을 때만 처리
      onClose={(event) => {
        if (!event.currentTarget.open) onClose(dismissValue);
      }}
    >
      {dialog && (
        <div className="relative px-7 pb-6 pt-8 text-center">
          <button
            type="button"
            aria-label="알림창 닫기"
            onClick={() => onClose(dismissValue)}
            className="absolute right-3 top-3 flex h-9 w-9 items-center justify-center rounded-full text-ink-soft transition hover:bg-slide hover:text-ink focus-visible:outline-2 focus-visible:outline-brown"
          >
            <CloseIcon className="h-5 w-5" />
          </button>
          <h2 id="alert-title" className="font-serif text-[20px] font-bold">
            {dialog.title}
          </h2>
          {dialog.message && (
            <p id="alert-message" className="mt-3 whitespace-pre-line text-[15px] leading-[1.6] text-ink-soft">
              {dialog.message}
            </p>
          )}
          {isConfirm ? (
            // 확인창: [취소] [확인]. 실수로 Enter를 눌러도 되돌릴 수 없는 동작이 실행되지 않게 취소에 먼저 포커스
            <div className="mt-6 flex gap-2.5">
              <button
                type="button"
                autoFocus
                onClick={() => onClose(false)}
                className="h-11 flex-1 rounded-xl border border-line bg-white text-[15px] font-medium text-ink transition hover:bg-slide focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown"
              >
                {dialog.cancelLabel ?? '취소'}
              </button>
              <button
                type="button"
                onClick={() => onClose(true)}
                className={`h-11 flex-1 rounded-xl text-[15px] font-medium text-white transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown ${
                  dialog.danger ? 'bg-accent hover:brightness-95' : 'bg-brown hover:bg-brown-hover'
                }`}
              >
                {dialog.confirmLabel ?? '확인'}
              </button>
            </div>
          ) : (
            <button
              type="button"
              autoFocus
              onClick={() => onClose()}
              className="mt-6 h-11 w-full rounded-xl bg-brown text-[15px] font-medium text-white transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown"
            >
              확인
            </button>
          )}
        </div>
      )}
    </dialog>
  );
}
