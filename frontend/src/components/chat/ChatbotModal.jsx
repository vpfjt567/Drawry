import { Fragment, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { getLatestChatHistory, sendChatMessage } from '../../api/chatApi.js';
import { formatFullDate, formatMonthDayWeekday, toDateKey, todayKey } from '../../utils/date.js';
import { ArrowUpIcon, CloseIcon } from '../icons.jsx';

function extractDiaryDraft(reply) {
  const draftBlock = reply.match(/(?:^|\n)\s*---+\s*\n([\s\S]*?)\n\s*---+\s*(?:\n|$)/);
  if (!draftBlock) return { title: '', content: '' };

  const lines = draftBlock[1]
    .split('\n')
    .filter((line) => !/^\s*(?:\*\*|__)?\s*\d{4}년\s*\d{1,2}월\s*\d{1,2}일\s*(?:\*\*|__)?\s*$/.test(line))
  const titleIndex = lines.findIndex((line) => /^\s*제목\s*[:：]/.test(line));
  const contentIndex = lines.findIndex((line) => /^\s*내용\s*[:：]/.test(line));
  if (titleIndex >= 0 && contentIndex > titleIndex) {
    const title = lines[titleIndex].replace(/^\s*제목\s*[:：]\s*/, '').trim();
    const firstContentLine = lines[contentIndex].replace(/^\s*내용\s*[:：]\s*/, '');
    const content = [firstContentLine, ...lines.slice(contentIndex + 1)].join('\n').trim();
    return { title, content };
  }

  return { title: '', content: lines.join('\n').trim() };
}

function formatChatReply(reply) {
  const draftBlockPattern = /(^|\n)\s*---+\s*\n([\s\S]*?)\n\s*---+\s*(?=\n|$)/;
  return reply.replace(draftBlockPattern, (_match, prefix, draftContent) => {
    const visibleDraft = draftContent
      .split('\n')
      .filter((line) => !/^\s*(?:\*\*|__)?\s*\d{4}년\s*\d{1,2}월\s*\d{1,2}일\s*(?:\*\*|__)?\s*$/.test(line))
      .join('\n')
      .trim();
    return `${prefix}${visibleDraft}`;
  }).trim();
}

const timeFormat = new Intl.DateTimeFormat('ko-KR', { hour: 'numeric', minute: '2-digit' });

/** 대화 시각 → 말풍선 옆 시간 '오후 3:24' */
function formatChatTime(createdAt) {
  return timeFormat.format(new Date(createdAt));
}

/** 날짜 구분선 '2026년 12월 15일 화요일' */
function formatChatDate(dateKey) {
  return `${formatFullDate(dateKey)} ${formatMonthDayWeekday(dateKey).split(' ').pop()}`;
}

export default function ChatbotModal({ onClose }) {
  const navigate = useNavigate();
  const [conversationId, setConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const bottomRef = useRef(null);

  useEffect(() => {
    let active = true;
    getLatestChatHistory()
      .then((history) => {
        if (!active) return;
        setConversationId(history.conversation_id);
        setMessages(history.messages.map(({ role, content, message_id, created_at }) => ({
          id: message_id,
          role,
          content,
          createdAt: created_at,
          actions: [],
        })));
      })
      .catch((loadError) => {
        if (active) setError(loadError.message);
      })
      .finally(() => {
        if (active) setLoadingHistory(false);
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages, sending, loadingHistory]);

  useEffect(() => {
    function closeOnEscape(event) {
      if (event.key === 'Escape') onClose();
    }
    window.addEventListener('keydown', closeOnEscape);
    return () => window.removeEventListener('keydown', closeOnEscape);
  }, [onClose]);

  function startNewConversation() {
    if (sending) return;
    setConversationId(null);
    setMessages([]);
    setError('');
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const content = input.trim();
    if (!content || sending) return;

    // 방금 보내고 받은 대화는 서버 응답에 시각이 없어서 브라우저 시각으로 표시한다 (창을 다시 열면 서버 저장 시각)
    const userMessage = { id: `local-${Date.now()}`, role: 'user', content, createdAt: new Date().toISOString() };
    setMessages((current) => [...current, userMessage]);
    setInput('');
    setError('');
    setSending(true);

    try {
      const response = await sendChatMessage(content, conversationId);
      setConversationId(response.conversation_id);
      setMessages((current) => [
        ...current,
        {
          id: `reply-${Date.now()}`,
          role: 'assistant',
          content: response.reply,
          createdAt: new Date().toISOString(),
          actions: response.actions ?? [],
        },
      ]);
    } catch (sendError) {
      setMessages((current) => current.filter((message) => message.id !== userMessage.id));
      setInput(content);
      setError(sendError.message);
    } finally {
      setSending(false);
    }
  }

  function handleAction(action, reply = '') {
    onClose();
    if (action.type === 'open_diary' && action.diary_id) {
      navigate(`/diary/${action.diary_id}`);
    } else if (action.type === 'write_diary') {
      const targetDate = `?date=${encodeURIComponent(action.diary_date || todayKey())}`;
      const draftContent = extractDiaryDraft(reply);
      navigate(`/diary/new${targetDate}`, {
        state: draftContent.content ? {
          draftTitle: draftContent.title,
          draftContent: draftContent.content,
        } : undefined,
      });
    }
  }

  return (
    <div
      className="chat-modal-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        className="chat-shell chat-modal-shell"
        role="dialog"
        aria-modal="true"
        aria-labelledby="chat-modal-title"
      >
        <header className="chat-header">
          <div className="brand-mark"><img src="/img/drawy.png" alt="" /></div>
          <div className="brand-copy">
            <p className="eyebrow">DREWARY CHATBOT</p>
            <h1 id="chat-modal-title">드로리</h1>
          </div>
          <button
            type="button"
            className="clear-button"
            onClick={startNewConversation}
            disabled={sending}
          >
            새 대화
          </button>
          <button
            type="button"
            className="chat-icon-button"
            onClick={onClose}
            aria-label="챗봇 닫기"
          >
            <CloseIcon className="h-5 w-5" />
          </button>
        </header>

        <div className="connection-line"><span /> 대화는 계정에 자동 저장됩니다</div>

        <div className="conversation thin-scrollbar" aria-live="polite" aria-busy={loadingHistory || sending}>
          {loadingHistory ? (
            <div className="welcome-card"><p className="welcome-hint">이전 대화를 불러오는 중이에요.</p></div>
          ) : messages.length === 0 ? (
            <div className="welcome-card">
              <span className="welcome-sparkle">✦</span>
              <p className="welcome-label">DREWARY AI</p>
              <h2>오늘 마음은 어떤가요?</h2>
              <p className="welcome-hint">일기나 고민을 편하게 나눠보세요.</p>
            </div>
          ) : (
            <div className="message-list">
              {messages.map((message, index) => {
                // 날짜가 바뀌는 곳(첫 대화 포함)에만 날짜 구분선
                const dateKey = message.createdAt ? toDateKey(new Date(message.createdAt)) : null;
                const prev = messages[index - 1];
                const prevDateKey = prev?.createdAt ? toDateKey(new Date(prev.createdAt)) : null;
                const visibleContent = message.role === 'assistant'
                  ? formatChatReply(message.content)
                  : message.content;
                return (
                  <Fragment key={message.id}>
                    {dateKey && dateKey !== prevDateKey && <p className="message-date">{formatChatDate(dateKey)}</p>}
                    <div className={`message-row ${message.role}`}>
                      {message.role === 'assistant' && <div className="message-avatar"><img src="/img/drawy.png" alt="" /></div>}
                      <div className="message-content">
                        <div className="message-line">
                          <div className="message-bubble">{visibleContent}</div>
                          {message.createdAt && (
                            <time className="message-time" dateTime={message.createdAt}>
                              {formatChatTime(message.createdAt)}
                            </time>
                          )}
                        </div>
                        {message.actions?.length > 0 && (
                          <div className="message-actions">
                            {message.actions.map((action, actionIndex) => (
                              <button
                                type="button"
                                className="message-action-button"
                                key={`${action.type}-${action.diary_id ?? actionIndex}`}
                                onClick={() => handleAction(action, message.content)}
                              >
                                {action.label}
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  </Fragment>
                );
              })}
              {sending && (
                <div className="message-row assistant">
                  <div className="message-avatar"><img src="/img/drawy.png" alt="" /></div>
                  <div className="message-bubble typing" aria-label="답변 작성 중">
                    <i /><i /><i />
                  </div>
                </div>
              )}
              <div ref={bottomRef} />
            </div>
          )}
          {error && <p className="error-message" role="alert">{error}</p>}
        </div>

        <form className="composer" onSubmit={handleSubmit}>
          <label className="sr-only" htmlFor="chat-message-input">메시지</label>
          <textarea
            className="thin-scrollbar"
            id="chat-message-input"
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }
            }}
            placeholder="메시지를 입력하세요"
            maxLength={4000}
            rows={2}
            disabled={loadingHistory || sending}
          />
          <button className="send-button" type="submit" disabled={!input.trim() || loadingHistory || sending} aria-label="메시지 보내기">
            <ArrowUpIcon className="h-5 w-5" />
          </button>
          <span className="input-note">Enter 전송 · Shift+Enter 줄바꿈</span>
        </form>
        <footer className="chat-footer">AI 답변은 참고용이며, 모든 대화는 이 계정의 기록으로 저장됩니다.</footer>
      </section>
    </div>
  );
}
