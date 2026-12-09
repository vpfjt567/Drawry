import logging
import os
from dataclasses import dataclass
from datetime import datetime, timedelta

import pytz
import tiktoken
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

#Load API KEY
api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    # (백엔드 수정) 키가 없어도 서버 전체는 켜지게 한다. 로그인 등 다른 API를 테스트할 수 있도록.
    # 키가 없으면 분석 API를 '호출할 때' OpenAI 인증 에러가 난다.
    logging.getLogger(__name__).warning("OPENAI_API_KEY 미설정: 일기 분석 기능은 동작하지 않습니다.")

@dataclass(frozen=True)
class Model:
    basic: str = "gpt-6-luna"
    advanced: str = "gpt-6-luna"

model = Model()

client = OpenAI(api_key=api_key or "OPENAI_API_KEY_NOT_SET", timeout=30, max_retries=1)

def gpt_num_tokens(messages, model_name=model.basic) -> int:
    """입력 메시지의 토큰 수를 계산한다."""
    try:
        encoding = tiktoken.encoding_for_model(model_name)
    except KeyError:
        encoding = tiktoken.get_encoding("o200k_base")

    num_tokens = 0

    for item in messages:
        if isinstance(item, str):
            num_tokens += len(encoding.encode(item))
        elif isinstance(item, dict):
            for value in item.values():
                if isinstance(value, str):
                    num_tokens += len(encoding.encode(value))
                elif value is not None:
                    num_tokens += len(encoding.encode(str(value)))
        else:
            num_tokens += len(encoding.encode(str(item)))

    return num_tokens


def today() -> str:
    korea = pytz.timezone("Asia/Seoul")
    return datetime.now(korea).strftime("%Y%m%d")


def yesterday() -> str:
    korea = pytz.timezone("Asia/Seoul")
    return (datetime.now(korea) - timedelta(days=1)).strftime("%Y%m%d")


def currTime() -> str:
    korea = pytz.timezone("Asia/Seoul")
    return datetime.now(korea).strftime("%Y.%m.%d %H:%M:%S")

#LLM모델 역할
SYSTEM_ROLE = """
너는 사용자의 감정과 이야기를 따뜻하게 들어주는 친한 친구야.
항상 자연스럽고 편안한 한국어 반말로 응답해. 존댓말은 사용하지 마.
사용자를 비난하거나 판단하지 말고, 공감하는 태도를 유지해.
"""