import { useCallback, useEffect, useState } from 'react';
import { listDiaryThemes } from '../api/diaryApi.js';
import { listFonts } from '../api/fontApi.js';

/**
 * 일기 글씨체(GET /fonts)·그림체(GET /themes) 목록 (가입 설정·계정 설정 공용).
 * @returns {{ fonts, themes, reloadFonts, reloadThemes }}
 *  - fonts/themes: { status: 'loading'|'done'|'error', items: [] }
 *  - fonts.items: [{ id, name, family }] / themes.items: [{ id, img_type }]
 */
export default function useStyleOptions() {
  const [fonts, setFonts] = useState({ status: 'loading', items: [] });
  const [themes, setThemes] = useState({ status: 'loading', items: [] });

  const reloadFonts = useCallback(() => {
    setFonts({ status: 'loading', items: [] });
    listFonts()
      .then((items) => setFonts({ status: 'done', items }))
      .catch((error) => {
        console.error('[Drewary] 글씨체 목록 실패', error);
        setFonts({ status: 'error', items: [] });
      });
  }, []);

  const reloadThemes = useCallback(() => {
    setThemes({ status: 'loading', items: [] });
    listDiaryThemes()
      .then((items) => setThemes({ status: 'done', items }))
      .catch((error) => {
        console.error('[Drewary] 그림체 목록 실패', error);
        setThemes({ status: 'error', items: [] });
      });
  }, []);

  useEffect(reloadFonts, [reloadFonts]);
  useEffect(reloadThemes, [reloadThemes]);

  return { fonts, themes, reloadFonts, reloadThemes };
}
