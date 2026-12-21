# Alembic이 테이블을 찾을 수 있도록 모든 모델을 여기서 import 한다
from backend.app.models.chat import ChatLog, ChatMessage  # noqa: F401
from backend.app.models.diary import Diary  # noqa: F401
from backend.app.models.diary_analysis import DiaryAnalysisResult  # noqa: F401
from backend.app.models.friendship import Friendship  # noqa: F401
from backend.app.models.font import Font  # noqa: F401
from backend.app.models.image_usage import ImageGenerationUsage  # noqa: F401
from backend.app.models.notification import Notification  # noqa: F401
from backend.app.models.theme import Theme  # noqa: F401
from backend.app.models.user import User  # noqa: F401
from backend.app.models.user_cloudflare_credential import UserCloudflareCredential  # noqa: F401
from backend.app.models.weekly_comic import WeeklyComic, WeeklyComicDiary  # noqa: F401
