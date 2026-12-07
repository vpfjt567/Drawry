const groupsContainer = document.querySelector("#keyword-groups");
const selectedList = document.querySelector("#selected-keywords");
const selectedCount = document.querySelector("#selected-count");
const diaryInput = document.querySelector("#diary-text");
const apiUrl = document.querySelector("#api-url");
const button = document.querySelector("#generate-button");
const statusBox = document.querySelector("#status");
const result = document.querySelector("#result");
const selected = new Set();

function apiBase() {
  return apiUrl.value.trim().replace(/\/+$/, "");
}

function renderSelected() {
  selectedList.replaceChildren();
  selectedCount.textContent = String(selected.size);
  if (!selected.size) {
    const empty = document.createElement("span");
    empty.className = "empty-note";
    empty.textContent = "아직 선택한 키워드가 없어요.";
    selectedList.append(empty);
    return;
  }

  for (const keyword of selected) {
    const tag = document.createElement("span");
    tag.className = "selected-tag";
    tag.append(document.createTextNode(keyword));
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "remove-tag";
    remove.setAttribute("aria-label", `${keyword} 선택 취소`);
    remove.textContent = "×";
    remove.addEventListener("click", () => setKeyword(keyword, false));
    tag.append(remove);
    selectedList.append(tag);
  }
}

function setKeyword(keyword, isSelected, chip) {
  if (isSelected) selected.add(keyword);
  else selected.delete(keyword);
  if (chip) chip.setAttribute("aria-pressed", String(isSelected));
  else {
    const matchingChip = [...document.querySelectorAll(".keyword-chip")]
      .find((item) => item.dataset.keyword === keyword);
    matchingChip?.setAttribute("aria-pressed", "false");
  }
  renderSelected();
}

function renderGroups(data) {
  groupsContainer.replaceChildren();
  for (const [category, keywords] of Object.entries(data.categories)) {
    const fieldset = document.createElement("fieldset");
    fieldset.className = "keyword-group";
    const legend = document.createElement("legend");
    legend.textContent = category;
    const description = document.createElement("p");
    description.className = "keyword-description";
    description.textContent = data.descriptions[category] || "원하는 표현을 선택해 주세요.";
    const chips = document.createElement("div");
    chips.className = "chips";

    for (const keyword of keywords) {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "keyword-chip";
      chip.dataset.keyword = keyword;
      chip.setAttribute("aria-pressed", String(selected.has(keyword)));
      chip.textContent = keyword;
      chip.addEventListener("click", () => {
        const willSelect = !selected.has(keyword);
        if (willSelect && selected.size >= 20) {
          statusBox.textContent = "한 번에 최대 20개 키워드까지 선택할 수 있습니다.";
          statusBox.className = "status error";
          return;
        }
        statusBox.textContent = "";
        statusBox.className = "status";
        setKeyword(keyword, willSelect, chip);
      });
      chips.append(chip);
    }

    fieldset.append(legend, description, chips);
    groupsContainer.append(fieldset);
  }
}

async function loadGroups() {
  try {
    const response = await fetch(`${apiBase()}/api/v1/theme/options`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error?.message || "테마 선택지를 불러오지 못했습니다.");
    renderGroups(data);
  } catch (error) {
    groupsContainer.innerHTML = "";
    const message = document.createElement("p");
    message.className = "status error";
    message.textContent = `${error.message || "백엔드 연결에 실패했습니다."} 주소와 CORS 설정을 확인해 주세요.`;
    groupsContainer.append(message);
  }
}

function showTags(container, words) {
  container.replaceChildren();
  for (const word of words) {
    const tag = document.createElement("span");
    tag.className = "selected-tag result-tag";
    tag.textContent = word;
    container.append(tag);
  }
}

async function copyText(selector) {
  const text = document.querySelector(selector).textContent;
  try {
    await navigator.clipboard.writeText(text);
    statusBox.textContent = "프롬프트를 복사했습니다.";
    statusBox.className = "status success";
  } catch {
    statusBox.textContent = "복사할 수 없습니다. 결과 텍스트를 직접 선택해 주세요.";
    statusBox.className = "status error";
  }
}

button.addEventListener("click", async () => {
  const content = diaryInput.value.trim();
  if (!content) {
    statusBox.textContent = "일기 내용을 입력해 주세요.";
    statusBox.className = "status error";
    diaryInput.focus();
    return;
  }
  if (!selected.size) {
    statusBox.textContent = "그림체 키워드를 하나 이상 선택해 주세요.";
    statusBox.className = "status error";
    return;
  }

  button.disabled = true;
  result.hidden = true;
  statusBox.textContent = "일기 분석, 스타일 프롬프트 작성, 그림 생성을 진행하고 있습니다…";
  statusBox.className = "status loading";

  try {
    const response = await fetch(`${apiBase()}/api/v1/theme/generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content, keywords: [...selected] }),
    });
    let data;
    try {
      data = await response.json();
    } catch {
      throw new Error(`서버가 읽을 수 없는 응답을 반환했습니다 (HTTP ${response.status}).`);
    }
    if (!response.ok) {
      throw new Error(data.error?.message || data.detail || `요청 실패 (HTTP ${response.status})`);
    }

    document.querySelector("#generated-image").src = data.image_data_uri;
    document.querySelector("#style-prompt").textContent = data.style_prompt;
    document.querySelector("#image-prompt").textContent = data.image_prompt;
    document.querySelector("#diary-summary").textContent = data.ai_summaries;
    showTags(document.querySelector("#used-keywords"), data.used_keywords);
    const warningsBlock = document.querySelector("#warnings-block");
    const warnings = document.querySelector("#warnings");
    warnings.replaceChildren();
    for (const warning of data.warnings) {
      const item = document.createElement("li");
      item.textContent = warning;
      warnings.append(item);
    }
    warningsBlock.hidden = !data.warnings.length;
    result.hidden = false;
    statusBox.textContent = "그림과 테마 프롬프트를 생성했습니다.";
    statusBox.className = "status success";
  } catch (error) {
    statusBox.textContent = error.message || "요청에 실패했습니다.";
    statusBox.className = "status error";
  } finally {
    button.disabled = false;
  }
});

document.querySelector("#copy-style-prompt").addEventListener("click", () => copyText("#style-prompt"));
document.querySelector("#copy-image-prompt").addEventListener("click", () => copyText("#image-prompt"));
apiUrl.addEventListener("change", loadGroups);
renderSelected();
loadGroups();
