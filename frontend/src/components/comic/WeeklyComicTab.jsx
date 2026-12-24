import { useCallback, useEffect, useState } from 'react';
import { deleteWeeklyComic, listWeeklyComics, updateWeeklyComicVisibility } from '../../api/weeklyComicApi.js';
import { useAlert, useConfirm } from '../AlertDialog.jsx';
import { mergeImageUrls, useImageRefresh } from '../../utils/imageRefresh.js';
import ComicGrid from './ComicGrid.jsx';
import WeeklyComicCreateModal from './WeeklyComicCreateModal.jsx';

export default function WeeklyComicTab() {
  const showAlert = useAlert();
  const confirm = useConfirm();
  const [comics, setComics] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [createOpen, setCreateOpen] = useState(false);
  const [createDate, setCreateDate] = useState(null);
  const [createVisibility, setCreateVisibility] = useState(true);
  const [analyzeImmediately, setAnalyzeImmediately] = useState(false);
  const [openComicId, setOpenComicId] = useState(null);

  const refresh = useCallback(async () => {
    try {
      setComics(await listWeeklyComics());
      setError('');
    } catch {
      setError('한주 만화를 불러오지 못했어요.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  // 그림 주소가 만료되면 주소만 새로 받는다
  useImageRefresh(async () => {
    const fresh = await listWeeklyComics();
    setComics((items) => mergeImageUrls(items, fresh));
  });

  async function changeVisibility(comic, visibility) {
    try {
      const updated = await updateWeeklyComicVisibility(comic.id, visibility);
      setComics((items) => items.map((item) => item.id === updated.id ? updated : item));
    } catch (err) {
      showAlert({ title: '공개 설정을 바꾸지 못했어요', message: err?.message ?? '잠시 후 다시 시도해 주세요.' });
    }
  }

  async function removeComic(comic) {
    const accepted = await confirm({
      title: '한주만화를 삭제할까요?',
      message: '만화와 저장된 이미지가 함께 삭제됩니다.',
      confirmLabel: '삭제하기',
      danger: true,
    });
    if (!accepted) return;
    try {
      await deleteWeeklyComic(comic.id);
      setComics((items) => items.filter((item) => item.id !== comic.id));
    } catch (err) {
      showAlert({ title: '삭제하지 못했어요', message: err?.message ?? '잠시 후 다시 시도해 주세요.' });
    }
  }

  function regenerate(comic) {
    setCreateDate(comic.startDate);
    setCreateVisibility(comic.visibility);
    setAnalyzeImmediately(true);
    setCreateOpen(true);
  }

  return (
    <section aria-label="저장된 한주 만화">
      {error && <p role="alert" className="mb-4 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-800">{error} <button type="button" onClick={refresh} className="ml-2 underline">다시 시도</button></p>}
      {loading ? <p className="flex min-h-[220px] items-center justify-center text-ink-soft">한주 만화를 불러오는 중…</p> : (
        <ComicGrid
          comics={comics}
          emptyMessage={
            // 모바일(640px 미만)에서만 두 문장을 두 줄로 나눈다. PC에서는 한 줄
            <>
              저장된 한주만화가 아직 없어요. <br className="sm:hidden" />
              메인 화면에서 한주만화를 만들 수 있어요.
            </>
          }
          onVisibilityChange={changeVisibility}
          onDelete={removeComic}
          onRegenerate={regenerate}
          openComicId={openComicId}
          onModalOpened={() => setOpenComicId(null)}
        />
      )}
      <WeeklyComicCreateModal
        open={createOpen}
        initialDate={createDate}
        initialVisibility={createVisibility}
        analyzeImmediately={analyzeImmediately}
        onClose={() => setCreateOpen(false)}
        onSaved={(comic) => {
          setComics((items) => [comic, ...items.filter((item) => item.id !== comic.id && item.startDate !== comic.startDate)]);
          setOpenComicId(comic.id);
          setCreateOpen(false);
        }}
      />
    </section>
  );
}
