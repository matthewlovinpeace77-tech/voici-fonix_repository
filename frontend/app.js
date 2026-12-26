const fileInput = document.querySelector("#audio-file");
const fileLabel = document.querySelector("#file-label");
const analyzeButton = document.querySelector("#analyze-button");
const splitButton = document.querySelector("#split-button");
const status = document.querySelector("#status");
const analysisResult = document.querySelector("#analysis-result");
const partsResult = document.querySelector("#parts-result");

let selectedFile = null;

function setStatus(message, kind = "info") {
  status.textContent = message;
  status.dataset.kind = kind;
}

function apiUrl(path) {
  const base = window.VOICIFONIX_API_BASE;
  if (!base) {
    throw new Error("The audio API URL is not configured for this deployment.");
  }
  return `${base}${path}`;
}

async function request(path, formData) {
  const response = await fetch(apiUrl(path), { method: "POST", body: formData });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || `The audio service returned ${response.status}.`);
  }
  return payload;
}

fileInput.addEventListener("change", () => {
  selectedFile = fileInput.files?.[0] || null;
  fileLabel.textContent = selectedFile ? selectedFile.name : "Choose an audio file";
  analyzeButton.disabled = !selectedFile;
  splitButton.disabled = !selectedFile;
  analysisResult.hidden = true;
  partsResult.hidden = true;
  setStatus(selectedFile ? "Ready when you are." : "Choose a track to get started.");
});

analyzeButton.addEventListener("click", async () => {
  if (!selectedFile) return;
  analyzeButton.disabled = true;
  setStatus("Listening for pitch and key…");
  try {
    const form = new FormData();
    form.append("file", selectedFile);
    const result = await request("/api/analyze", form);
    document.querySelector("#pitch-value").textContent = result.pitch.note || "No pitch detected";
    document.querySelector("#key-value").textContent = result.key || "—";
    document.querySelector("#duration-value").textContent = `${result.duration_sec}s`;
    analysisResult.hidden = false;
    setStatus("Analysis complete.");
  } catch (error) {
    setStatus(error.message, "error");
  } finally {
    analyzeButton.disabled = !selectedFile;
  }
});

splitButton.addEventListener("click", async () => {
  if (!selectedFile) return;
  splitButton.disabled = true;
  setStatus("Creating your four voice parts… this may take a moment.");
  try {
    const form = new FormData();
    form.append("file", selectedFile);
    form.append("user_id", getUserId());
    form.append("audio_file_id", crypto.randomUUID());
    const result = await request("/api/split", form);
    if (result.status !== "success") {
      throw new Error(result.detail || "The voice parts could not be saved.");
    }
    document.querySelector("#parts-key-value").textContent = result.detected_key || "—";
    const links = document.querySelector("#parts-links");
    links.replaceChildren();
    for (const part of ["soprano", "alto", "tenor", "bass"]) {
      const url = result.urls?.[part];
      if (!url) continue;
      const link = document.createElement("a");
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = `Listen · ${part[0].toUpperCase()}${part.slice(1)}`;
      links.append(link);
    }
    partsResult.hidden = false;
    setStatus("Your SATB parts are ready.");
  } catch (error) {
    setStatus(error.message, "error");
  } finally {
    splitButton.disabled = !selectedFile;
  }
});

function getUserId() {
  const key = "voicifonix-user-id";
  let userId = localStorage.getItem(key);
  if (!userId) {
    userId = crypto.randomUUID();
    localStorage.setItem(key, userId);
  }
  return userId;
}
