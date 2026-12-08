import client from './client.js';

export async function getLatestChatHistory() {
  const { data } = await client.get('/chat/conversations/latest');
  return data;
}

export async function sendChatMessage(content, conversationId) {
  const { data } = await client.post('/chat', {
    content,
    conversation_id: conversationId,
  });
  return data;
}
