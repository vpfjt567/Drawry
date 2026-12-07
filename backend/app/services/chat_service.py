#Chatbot 구현
from backend.app.core.common import SYSTEM_ROLE, client, model
from backend.app.schemas.chat import ChatRequest, ChatResponse

def create_chat_response(request: ChatRequest) -> ChatResponse:
    input_messages = [
        {"role": "system", "content": SYSTEM_ROLE},
        *[
            {"role": message.role, "content": message.content}
            for message in request.messages
        ],
    ]

    response = client.chat.completions.create(
        model=model.basic,
        messages=input_messages,
        max_tokens=500,
    )

    reply = response.choices[0].message.content
    if not reply:
        raise ValueError("챗봇 응답이 비어 있습니다.")

    return ChatResponse(reply=reply)