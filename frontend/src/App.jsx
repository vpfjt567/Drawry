import { useEffect, useRef, useState } from 'react';
import './App.css';

const API_URL = `${import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'}/api/v1/chat`;

export default function App() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const conversationRef = useRef(null);

  useEffect(() => {
    const conversation = conversationRef.current;
    if (conversation) {
      conversation.scrollTo({ top: conversation.scrollHeight, behavior: 'smooth' });
    }
  }, [messages, loading]);

  async function sendMessage(event) {
    event.preventDefault();
    const content = input.trim();
    if (!content || loading) return;

    const nextMessages = [...messages, { role: 'user', content }];
    setMessages(nextMessages);
    setInput('');
    setError('');
    setLoading(true);

    try {
      const response = await fetch(API_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ messages: nextMessages }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.detail || data.error?.message || `요청 실패 (${response.status})`);
      }
      if (typeof data.reply !== 'string') throw new Error('서버 응답에 reply가 없습니다.');
      setMessages([...nextMessages, { role: 'assistant', content: data.reply }]);
    } catch (err) {
      setError(`${err.message} — 백엔드 서버와 /api/v1/chat 경로를 확인해 주세요.`);
    } finally {
      setLoading(false);
    }
  }

  function clearChat() {
    if (loading) return;
    setMessages([]);
    setError('');
  }

  return (
    <main className="chat-page">
      <section className="chat-shell" aria-label="챗봇 테스트">
        <header className="chat-header">
          <div className="brand-mark" aria-hidden="true">드</div>
          <div className="brand-copy">
            <p className="eyebrow">AI DIARY · PLAYGROUND</p>
            <h1>마음 대화 테스트</h1>
          </div>
          <button className="clear-button" type="button" onClick={clearChat} disabled={loading}>
            대화 지우기
          </button>
        </header>

        <div className="connection-line"><span /> 백엔드 API · {API_URL}</div>

        <section ref={conversationRef} className="conversation" aria-live="polite" aria-label="대화 내용">
          {messages.length === 0 ? (
            <div className="welcome-card">
              <div className="welcome-sparkle" aria-hidden="true">✳</div>
              <p className="welcome-label">오늘의 마음을 들려주세요</p>
              <h2>안녕하세요!<br />어떤 하루를 보냈나요?</h2>
              <p className="welcome-hint">메시지를 보내면 챗봇 API 응답이 여기에 표시됩니다.</p>
            </div>
          ) : (
            <div className="message-list">
              {messages.map((message, index) => (
                <article className={`message-row ${message.role}`} key={`${index}-${message.role}`}>
                  {message.role === 'assistant' && <div className="message-avatar" aria-hidden="true">드</div>}
                  <div className="message-bubble">{message.content}</div>
                </article>
              ))}
              {loading && (
                <div className="message-row assistant">
                  <div className="message-avatar" aria-hidden="true">드</div>
                  <div className="message-bubble typing" aria-label="답변 생성 중"><i /><i /><i /></div>
                </div>
              )}
            </div>
          )}
        </section>

        {error && <p className="error-message" role="alert">{error}</p>}

        <form className="composer" onSubmit={sendMessage}>
          <label className="sr-only" htmlFor="chat-input">메시지 입력</label>
          <textarea
            id="chat-input"
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault();
                event.currentTarget.form.requestSubmit();
              }
            }}
            placeholder="오늘 있었던 일을 편하게 적어보세요…"
            rows={1}
            maxLength={4000}
            disabled={loading}
          />
          <button className="send-button" type="submit" disabled={loading || !input.trim()} aria-label="메시지 보내기">
            {loading ? '…' : '↑'}
          </button>
          <span className="input-note">Enter로 전송 · Shift + Enter로 줄바꿈</span>
        </form>
        <footer className="chat-footer">테스트 화면 · 대화 내용은 새로고침하면 사라집니다</footer>
      </section>
    </main>
  );
}
