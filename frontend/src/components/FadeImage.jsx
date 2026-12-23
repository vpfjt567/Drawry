import { useEffect, useRef, useState } from 'react';
import { requestImageRefresh } from '../utils/imageRefresh.js';

/**
 * 사용자 그림(일기·한주 만화)용 <img>.
 * - 그림을 받는 동안: 은은하게 반짝이는 로딩 배경 (.img-loading, index.css)
 * - 다 받으면: 부드럽게 나타남 (.img-loaded)
 * - 실패해도 반짝임은 멈춘다. 주소가 만료된 것일 수 있어 새 주소를 요청한다 (utils/imageRefresh.js)
 * 사용법은 <img>와 같다. 이미 받아 둔(캐시된) 그림이면 바로 보인다.
 */
export default function FadeImage({ src, className = '', onLoad, onError, ...props }) {
  const ref = useRef(null);
  const [loaded, setLoaded] = useState(false);

  // 그림 주소가 바뀌면 다시 로딩 상태로 (이미 받아 둔 그림이면 바로 완료)
  useEffect(() => {
    const image = ref.current;
    setLoaded(Boolean(image?.complete && image.naturalWidth > 0));
  }, [src]);

  return (
    <img
      ref={ref}
      src={src}
      className={`${className} ${loaded ? 'img-loaded' : 'img-loading'}`}
      onLoad={(event) => {
        setLoaded(true);
        onLoad?.(event);
      }}
      onError={(event) => {
        setLoaded(true);
        requestImageRefresh();
        onError?.(event);
      }}
      {...props}
    />
  );
}
