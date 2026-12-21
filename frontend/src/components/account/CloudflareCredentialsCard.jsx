import { useEffect, useState } from 'react';
import {
  getCloudflareCredentials,
  removeCloudflareCredentials,
  saveCloudflareCredentials,
} from '../../api/userApi.js';
import { useLocation } from 'react-router-dom';
import { useAlert, useConfirm } from '../AlertDialog.jsx';

const ACCOUNT_ID_PATTERN = /^[0-9a-fA-F]{32}$/;

export default function CloudflareCredentialsCard() {
  const location = useLocation();
  const showAlert = useAlert();
  const confirm = useConfirm();
  const [accountId, setAccountId] = useState('');
  const [apiToken, setApiToken] = useState('');
  const [connected, setConnected] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let ignore = false;
    getCloudflareCredentials()
      .then((result) => {
        if (ignore) return;
        setConnected(Boolean(result.connected));
        setAccountId(result.account_id ?? '');
      })
      .catch((error) => {
        if (!ignore) {
          showAlert({
            title: 'Cloudflare 연결 정보를 불러오지 못했어요',
            message: error.message || '잠시 후 다시 시도해 주세요.',
          });
        }
      })
      .finally(() => {
        if (!ignore) setLoading(false);
      });
    return () => { ignore = true; };
  }, [showAlert]);

  async function handleSave(event) {
    event.preventDefault();
    if (!ACCOUNT_ID_PATTERN.test(accountId.trim()) || !apiToken.trim() || saving) return;
    setSaving(true);
    try {
      const result = await saveCloudflareCredentials({
        accountId: accountId.trim(),
        apiToken: apiToken.trim(),
      });
      setConnected(Boolean(result.connected));
      setAccountId(result.account_id ?? accountId.trim());
      setApiToken('');
      showAlert({ title: 'Cloudflare 키를 저장했어요', message: '이 계정의 그림 생성에 개인 Workers AI 키를 사용합니다.' });
    } catch (error) {
      showAlert({ title: 'Cloudflare 키를 저장하지 못했어요', message: error.message || '입력값과 서버 설정을 확인해 주세요.' });
    } finally {
      setSaving(false);
    }
  }

  async function handleRemove() {
    const accepted = await confirm({
      title: 'Cloudflare 연결을 해제할까요?',
      message: '저장된 개인 키를 Drewary에서 삭제합니다. Cloudflare 계정의 토큰 자체는 폐기되지 않습니다.',
      confirmLabel: '연결 해제',
    });
    if (!accepted || saving) return;
    setSaving(true);
    try {
      await removeCloudflareCredentials();
      setConnected(false);
      setAccountId('');
      setApiToken('');
      showAlert({ title: 'Cloudflare 연결을 해제했어요', message: 'Cloudflare 토큰은 Cloudflare 대시보드에서 별도로 폐기할 수 있어요.' });
    } catch (error) {
      showAlert({ title: '연결을 해제하지 못했어요', message: error.message || '잠시 후 다시 시도해 주세요.' });
    } finally {
      setSaving(false);
    }
  }

  const validAccountId = ACCOUNT_ID_PATTERN.test(accountId.trim());

  return (
    <section className="mt-5 w-full max-w-[820px] rounded-2xl border border-line bg-card px-5 py-5 text-ink sm:px-7 sm:py-6" aria-labelledby="cloudflare-credentials-title">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="cloudflare-credentials-title" className="text-[16px] font-bold sm:text-[18px]">내 Cloudflare 계정 연결</h2>
          <p className="mt-1 text-[13px] text-ink-soft sm:text-[14px]">
            키를 등록하지 않아도 일반 텍스트 일기는 작성할 수 있어요. 그림 생성 기능을 사용하려면 Cloudflare 계정을 연결해 주세요.
          </p>
        </div>
        <span className={`rounded-full px-3 py-1 text-[12px] font-semibold ${connected ? 'bg-[#e8f2e9] text-[#315b38]' : 'bg-slide text-ink-soft'}`}>
          {loading ? '확인 중' : connected ? '키 등록됨' : '선택 사항'}
        </span>
      </div>

      <form onSubmit={handleSave} className="mt-5 grid gap-4 sm:grid-cols-2">
        <label className="block text-[13px] font-semibold sm:text-[14px]">
          Account ID
          <input
            value={accountId}
            onChange={(event) => setAccountId(event.target.value)}
            autoComplete="off"
            spellCheck="false"
            maxLength={32}
            placeholder="32자리 Account ID"
            aria-invalid={accountId.length > 0 && !validAccountId}
            className="mt-2 h-12 w-full rounded-xl border border-line bg-white px-4 font-mono text-[14px] font-normal outline-none focus:border-brown focus:ring-2 focus:ring-brown/15"
          />
        </label>
        <label className="block text-[13px] font-semibold sm:text-[14px]">
          API Token
          <input
            type="password"
            value={apiToken}
            onChange={(event) => setApiToken(event.target.value)}
            autoComplete="new-password"
            spellCheck="false"
            maxLength={4096}
            placeholder={connected ? '새 토큰을 입력하면 교체돼요' : 'Workers AI API Token'}
            className="mt-2 h-12 w-full rounded-xl border border-line bg-white px-4 text-[14px] font-normal outline-none focus:border-brown focus:ring-2 focus:ring-brown/15"
          />
        </label>
        <div className="flex flex-wrap items-center gap-3 sm:col-span-2">
          <button
            type="submit"
            disabled={loading || saving || !validAccountId || !apiToken.trim()}
            className="h-11 rounded-full bg-brown px-5 text-[14px] font-bold text-white transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:cursor-not-allowed disabled:opacity-50"
          >
            {saving ? '저장하는 중…' : connected ? '키 교체 및 저장' : '내 키 저장'}
          </button>
          {connected && (
            <button
              type="button"
              onClick={handleRemove}
              disabled={saving}
              className="h-11 rounded-full border border-line px-5 text-[14px] font-semibold text-ink-soft transition hover:bg-slide focus-visible:outline-2 focus-visible:outline-brown disabled:opacity-50"
            >
              연결 해제
            </button>
          )}
          <a
            href={`/guides/cloudflare-workers-ai-setup.html?returnTo=${encodeURIComponent(`${location.pathname}${location.search}`)}`}
            className="text-[13px] font-semibold text-brown underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-brown sm:ml-auto"
          >
            키 발급 방법 안내 ↗
          </a>
        </div>
      </form>
      <p className="mt-4 text-[12px] leading-relaxed text-ink-soft">
        토큰은 서버에서 암호화해 저장하며, 저장된 토큰 값을 다시 화면에 표시하지 않습니다.
      </p>
    </section>
  );
}
