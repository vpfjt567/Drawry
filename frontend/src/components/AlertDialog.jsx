import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';

/**
 * 디자인에 맞춘 알림창. 브라우저 기본 <dialog>를 사용해 Esc·포커스 이동을 기본으로 지원한다.
 * 사용: const showAlert = useAlert(); showAlert({ title: '...', message: '...' });
 */
const AlertContext = createContext(() => {});

export function useAlert() {
  return useContext(AlertContext);
}

export function AlertProvider({ children }) {
  const [alert, setAlert] = useState(null); // { title, message }
  const showAlert = useCallback((next) => setAlert(next), []);

  return (
    <AlertContext.Provider value={showAlert}>
      {children}
      <AlertDialog alert={alert} onClose={() => setAlert(null)} />
    </AlertContext.Provider>
  );
}

function AlertDialog({ alert, onClose }) {
  const dialogRef = useRef(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (alert && !dialog.open) dialog.showModal();
    if (!alert && dialog.open) dialog.close();
  }, [alert]);

  return (
    <dialog
      ref={dialogRef}
      className="app-dialog m-auto w-[calc(100%-32px)] max-w-[360px] rounded-[20px] border border-line bg-card p-0 text-ink shadow-[0_12px_40px_rgba(59,42,32,0.18)]"
      aria-labelledby="alert-title"
      aria-describedby="alert-message"
      onClose={onClose} // Esc로 닫힌 경우
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose(); // 바깥(배경) 클릭
      }}
    >
      {alert && (
        <div className="px-7 pb-6 pt-8 text-center">
          <h2 id="alert-title" className="font-serif text-[20px] font-bold">
            {alert.title}
          </h2>
          {alert.message && (
            <p id="alert-message" className="mt-3 text-[15px] leading-[1.6] text-ink-soft">
              {alert.message}
            </p>
          )}
          <button
            type="button"
            autoFocus
            onClick={onClose}
            className="mt-6 h-11 w-full rounded-xl bg-brown text-[15px] font-medium text-white transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown"
          >
            확인
          </button>
        </div>
      )}
    </dialog>
  );
}
