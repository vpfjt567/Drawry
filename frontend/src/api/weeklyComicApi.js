import client from './client.js';

function fromApiComic(raw) {
  return {
    id: raw.id,
    userId: raw.user_id,
    title: raw.title ?? '',
    story: raw.summary ?? '',
    storagePath: raw.img_url ?? null,
    imageUrl: raw.image_url ?? null,
    visibility: raw.visibility,
    startDate: raw.start_date,
    endDate: raw.end_date,
  };
}

function fromApiJob(raw) {
  if (!raw) return null;
  return {
    id: raw.job_id,
    startDate: raw.start_date,
    endDate: raw.end_date,
    status: raw.status,
    stage: raw.stage,
    updatedAt: raw.updated_at,
    errorMessage: raw.error_message ?? null,
    storagePath: raw.storage_path ?? null,
    imageUrl: raw.image_url ?? null,
    generationAttempts: raw.generation_attempts ?? 0,
    apiRetries: raw.api_retries ?? 0,
    qualityChecked: raw.quality_checked ?? false,
    qualityPassed: raw.quality_passed ?? null,
    qualityScore: raw.quality_score ?? null,
    qualityReport: raw.quality_report ?? null,
    sceneJson: raw.scene_json ?? null,
    finalPrompt: raw.final_prompt ?? null,
    finalWarning: raw.final_warning ?? null,
    imageDataUri: raw.image_data_uri ?? null,
    panelResults: (raw.panel_results ?? []).map((panel) => ({
      panelNumber: panel.panel_number,
      status: panel.status,
      retryCount: panel.retry_count ?? 0,
      errorMessage: panel.error_message ?? null,
    })),
  };
}

export async function listWeeklyComics() {
  const { data } = await client.get('/weekly-comics');
  return data.items.map(fromApiComic);
}

export async function getWeeklyComicWeek(date) {
  const { data } = await client.get('/weekly-comics/week', { params: date ? { date } : {} });
  return {
    startDate: data.start_date,
    endDate: data.end_date,
    diaryCount: data.diary_count,
    comic: data.comic ? fromApiComic(data.comic) : null,
    job: fromApiJob(data.job),
  };
}

export async function analyzeWeeklyComic(date) {
  const { data } = await client.post('/weekly-comics/analysis', { week_date: date });
  return {
    startDate: data.start_date,
    endDate: data.end_date,
    diaryCount: data.diary_count,
    analysis: data.analysis,
    sourceDiaries: data.source_diaries ?? [],
  };
}

export async function createWeeklyComic({ date, themeId, visibility, analysis, sourceDiaries }) {
  const { data } = await client.post('/weekly-comics/jobs', {
    week_date: date,
    theme_id: themeId,
    visibility,
    analysis,
    source_diaries: sourceDiaries,
  });
  return fromApiJob(data);
}

export async function getWeeklyComicJob(jobId) {
  const { data } = await client.get(`/weekly-comics/jobs/${jobId}`);
  return fromApiJob(data);
}

export async function getWeeklyComicPanelImage(jobId, panelNumber) {
  const response = await client.get(`/weekly-comics/jobs/${jobId}/panels/${panelNumber}/image`, { responseType: 'blob' });
  return URL.createObjectURL(response.data);
}

export async function retryWeeklyComicPanel(jobId, panelNumber) {
  const { data } = await client.post(`/weekly-comics/jobs/${jobId}/panels/${panelNumber}/retry`);
  return fromApiJob(data);
}

export async function saveWeeklyComic(jobId) {
  const { data } = await client.post(`/weekly-comics/jobs/${jobId}/save`);
  return fromApiComic(data);
}

export async function cancelWeeklyComicJob(jobId) {
  await client.delete(`/weekly-comics/jobs/${jobId}`);
}

export async function updateWeeklyComicVisibility(id, visibility) {
  const { data } = await client.patch(`/weekly-comics/${id}`, { visibility });
  return fromApiComic(data);
}

export async function deleteWeeklyComic(id) {
  await client.delete(`/weekly-comics/${id}`);
  window.dispatchEvent(new Event('drawry:weekly-comics-changed'));
}

/** 친구의 공개 한주 만화 목록 (최신 주가 처음). 친구가 아니면 404 FRIEND_NOT_FOUND */
export async function listFriendWeeklyComics(friendId) {
  const { data } = await client.get(`/friends/${friendId}/weekly-comics`);
  return data.items.map(fromApiComic);
}
