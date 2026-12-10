import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { getFriendDiary } from '../api/friendApi.js';
import DiaryDetailContent from '../components/diary/DiaryDetailContent.jsx';
import DiaryLoadState from '../components/diary/DiaryLoadState.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import ChatbotButton from '../components/main/ChatbotButton.jsx';
import useReturnTo from '../hooks/useReturnTo.js';

export default function FriendDiaryDetailPage() {
  const { friendId, diaryId } = useParams();
  const back = useReturnTo();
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
            <Link to={back.returnTo} className="text-[15px] text-ink underline underline-offset-4">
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
        showPrivateStatus={false}
        showAiReview={false}
      />
      <ChatbotButton />
    </MainLayout>
  );
}
