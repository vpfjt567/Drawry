const materialsContainer = document.querySelector("#material-options");
const selectedMaterialText = document.querySelector("#selected-material");
const diaryInput = document.querySelector("#diary-text");
const apiUrl = document.querySelector("#api-url");
const button = document.querySelector("#generate-button");
const statusBox = document.querySelector("#status");
const result = document.querySelector("#result");

function apiBase() {
  return apiUrl.value.trim().replace(/\/+$/, "");
}

function currentMaterial() {
  return document.querySelector('input[name="material"]:checked')?.value || "";
}

function renderMaterials(materials) {
  materialsContainer.replaceChildren();
  for (const material of materials) {
    const label = document.createElement("label");
    label.className = "material-option";
    const input = document.createElement("input");
    input.type = "radio";
    input.name = "material";
    input.value = material;
    input.addEventListener("change", () => {
      selectedMaterialText.textContent = `선택한 재료: ${material}`;
      statusBox.textContent = "";
      statusBox.className = "status";
    });
    const card = document.createElement("span");
    card.className = "material-card";
    const icon = document.createElement("span");
    icon.className = "material-icon";
    icon.setAttribute("aria-hidden", "true");
    icon.textContent = ({ 크레파스: "🖍️", 수채화: "🎨", 색연필: "✏️", 파스텔: "🟣", 유화: "🖌️" })[material] || "🎨";
    const name = document.createElement("strong");
    name.textContent = material;
    card.append(icon, name);
    label.append(input, card);
    materialsContainer.append(label);
  }
}

async function loadMaterials() {
  materialsContainer.replaceChildren();
  const loading = document.createElement("p");
  loading.className = "muted";
  loading.textContent = "재료 목록을 불러오는 중…";
  materialsContainer.append(loading);
  try {
    const response = await fetch(`${apiBase()}/api/v1/theme/options`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error?.message || data.detail || "재료 목록을 불러오지 못했습니다.");
    renderMaterials(data.materials);
  } catch (error) {
    materialsContainer.replaceChildren();
    const message = document.createElement("p");
    message.className = "status error";
    message.textContent = `${error.message || "백엔드 연결에 실패했습니다."} 주소와 CORS 설정을 확인해 주세요.`;
    materialsContainer.append(message);
  }
}

async function copyText(selector) {
  try {
    await navigator.clipboard.writeText(document.querySelector(selector).textContent);
    statusBox.textContent = "프롬프트를 복사했습니다.";
    statusBox.className = "status success";
  } catch {
    statusBox.textContent = "복사할 수 없습니다. 결과 텍스트를 직접 선택해 주세요.";
    statusBox.className = "status error";
  }
}

button.addEventListener("click", async () => {
  const content = diaryInput.value.trim();
  const material = currentMaterial();
  if (!content) {
    statusBox.textContent = "일기 내용을 입력해 주세요.";
    statusBox.className = "status error";
    diaryInput.focus();
    return;
  }
  if (!material) {
    statusBox.textContent = "그림 재료를 하나 선택해 주세요.";
    statusBox.className = "status error";
    return;
  }

  button.disabled = true;
  result.hidden = true;
  statusBox.textContent = "일기 장면을 분석하고 선택한 재료의 고정 프롬프트로 그림을 생성하고 있습니다…";
  statusBox.className = "status loading";

  try {
    const response = await fetch(`${apiBase()}/api/v1/theme/generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content, material }),
    });
    let data;
    try {
      data = await response.json();
    } catch {
      throw new Error(`서버 응답을 읽지 못했습니다 (HTTP ${response.status}).`);
    }
    if (!response.ok) {
      throw new Error(data.error?.message || data.detail || `요청 실패 (HTTP ${response.status})`);
    }

    const generatedImage = document.querySelector("#generated-image");
    if (typeof data.image_url !== "string" || !data.image_url) {
      throw new Error("이미지 업로드는 완료됐지만 표시할 이미지 URL이 없습니다.");
    }
    generatedImage.onerror = () => {
      statusBox.textContent = "이미지는 업로드됐지만 서명 URL로 불러오지 못했습니다. 버킷 접근 권한을 확인해 주세요.";
      statusBox.className = "status error";
    };
    generatedImage.onload = () => {
      statusBox.textContent = `${data.material} 그림을 Storage에서 불러왔습니다.`;
      statusBox.className = "status success";
    };
    generatedImage.src = data.image_url;
    document.querySelector("#result-material").textContent = `선택한 재료: ${data.material}`;
    document.querySelector("#style-prompt").textContent = data.style_prompt;
    document.querySelector("#image-prompt").textContent = data.image_prompt;
    document.querySelector("#diary-summary").textContent = data.ai_summaries;
    result.hidden = false;
    statusBox.textContent = `${data.material} 전용 프롬프트로 그림을 생성했습니다.`;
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
apiUrl.addEventListener("change", loadMaterials);
loadMaterials();
