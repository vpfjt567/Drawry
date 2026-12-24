import { useEffect, useState } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { getFriendDiary } from '../api/friendApi.js';
import DiaryDetailContent from '../components/diary/DiaryDetailContent.jsx';
import DiaryLoadState from '../components/diary/DiaryLoadState.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import ChatbotButton from '../components/chat/ChatbotButton.jsx';
import useReturnTo from '../hooks/useReturnTo.js';
import { mergeImageUrls, useImageRefresh } from '../utils/imageRefresh.js';

export default function FriendDiaryDetailPage() {
  const { friendId, diaryId } = useParams();
  const back = useReturnTo();
  // 친구 마이페이지로 돌아갈 때, 그 화면을 처음 연 곳(메인·마이페이지)도 다시 넘긴다
  const { friendFrom, backToFriendList } = useLocation().state ?? {};
  const backState = { from: friendFrom, backToFriendList };
  const [diary, setDiary] = useState(null);
  const [status, setStatus] = useState('loading');
  const [error, setError] = useState(null);
  const [retryKey, setRetryKey] = useState(0);

  useEffect(() => {
    let active = true;
    setStatus('loading');
    setError(null);
    getFriendDiary(friendId, diaryId)
      .then((item) => {
        if (active) {
          setDiary(item);
          setStatus('succeeded');
        }
      })
      .catch((loadError) => {
        if (active) {
          setError(loadError);
          setStatus('failed');
        }
      });
    return () => {
      active = false;
    };
  }, [friendId, diaryId, retryKey]);

  // 그림 주소가 만료되면 주소만 새로 받는다
  useImageRefresh(async () => {
    const fresh = await getFriendDiary(friendId, diaryId);
    setDiary((current) => current && mergeImageUrls([current], [fresh])[0]);
  });

  if (status !== 'succeeded' || !diary) {
    return (
      <MainLayout>
        <DiaryLoadState
          status={status === 'failed' ? 'failed' : 'loading'}
          error={error}
          onRetry={() => setRetryKey((key) => key + 1)}
        />
        {status === 'failed' && (
          <div className="mt-4 text-center">
            <Link to={back.returnTo} state={backState} className="text-[15px] text-ink underline underline-offset-4">
              친구 일기 목록으로 돌아가기
            </Link>
          </div>
        )}
      </MainLayout>
    );
  }

  return (
    <MainLayout>
      <DiaryDetailContent
        diary={diary}
        backTo={back.returnTo}
        backLabel={back.label}
        backState={backState}
        showPrivateStatus={false}
        showAiReview={false}
      />
      <ChatbotButton />
    </MainLayout>
  );
}
