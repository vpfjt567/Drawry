import { useEffect, useRef, useState } from 'react';
import { isValidSiteName } from '../api/friendApi.js';
import { checkSiteName } from '../api/userApi.js';

const CHECK_DELAY_MS = 400; // 닉네임 입력을 멈추고 이만큼 지나면 중복 확인

/**
 * 드루어리 닉네임(site_name) 확인 (가입 설정·계정 설정 공용).
 * 형식이 맞으면 입력을 멈춘 뒤 GET /users/site-name/check 로 중복 확인 (늦게 온 이전 결과는 버린다).
 * currentName: 지금 내 닉네임. 같으면 확인 없이 "사용 가능"으로 본다 (계정 설정에서 안 바꾼 경우).
 * @returns {{ status: 'idle'|'invalid'|'checking'|'available'|'taken'|'error', message: string, setResult }}
 *  - setResult: 저장 응답이 SITE_NAME_TAKEN일 때 화면에 반영
 */
export default function useSiteNameCheck(siteName, currentName = null) {
  const [result, setResult] = useState({ status: 'idle', message: '' });
  const checkIdRef = useRef(0);

  useEffect(() => {
    const name = siteName.trim();
    const checkId = ++checkIdRef.current;
    if (!name) {
      setResult({ status: 'idle', message: '' });
      return undefined;
    }
    if (currentName && name === currentName) {
      setResult({ status: 'available', message: '' });
      return undefined;
    }
    if (!isValidSiteName(name)) {
      setResult({ status: 'invalid', message: '한글 2~10자로 입력해 주세요. (띄어쓰기·영문·숫자는 쓸 수 없어요)' });
      return undefined;
    }
    setResult({ status: 'checking', message: '사용할 수 있는지 확인하고 있어요…' });
    const timer = setTimeout(async () => {
      try {
        const response = await checkSiteName(name);
        if (checkId !== checkIdRef.current) return;
        if (response.available) setResult({ status: 'available', message: '사용할 수 있는 닉네임이에요.' });
        else setResult({ status: response.reason === 'TAKEN' ? 'taken' : 'invalid', message: response.message });
      } catch (error) {
        console.error('[Drewary] 닉네임 확인 실패', error);
        if (checkId === checkIdRef.current) {
          setResult({ status: 'error', message: '닉네임을 확인하지 못했어요. 잠시 후 다시 시도해 주세요.' });
        }
      }
    }, CHECK_DELAY_MS);
    return () => clearTimeout(timer);
  }, [siteName, currentName]);

  return { ...result, setResult };
}
