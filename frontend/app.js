const BACKEND_URL = "https://voici-fonix-gh.onrender.com";

const fileInput = document.getElementById("file-input");
const dropzone = document.getElementById("dropzone");
const dropLabel = document.getElementById("drop-label");
const analyzeBtn = document.getElementById("analyze-btn");
const statusEl = document.getElementById("status");
const resultEl = document.getElementById("result");
const engineStatusEl = document.getElementById("engine-status");

let selectedFile = null;

function setStatus(message, isError) {
  statusEl.hidden = !message;
  statusEl.textContent = message || "";
  statusEl.classList.toggle("error", Boolean(isError));
}

fileInput.addEventListener("change", () => {
  selectedFile = fileInput.files && fileInput.files[0];
  if (selectedFile) {
    dropLabel.textContent = selectedFile.name;
    dropzone.classList.add("has-file");
    analyzeBtn.disabled = false;
  } else {
    dropLabel.textContent = "Choose an audio file (wav, mp3, m4a…)";
    dropzone.classList.remove("has-file");
    analyzeBtn.disabled = true;
  }
  resultEl.hidden = true;
  setStatus("");
});

analyzeBtn.addEventListener("click", async () => {
  if (!selectedFile) return;

  analyzeBtn.disabled = true;
  resultEl.hidden = true;
  setStatus("Analyzing…");

  const formData = new FormData();
  formData.append("file", selectedFile);

  try {
    const response = await fetch(`${BACKEND_URL}/api/analyze`, {
      method: "POST",
      body: formData,
    });

    if (response.status === 429) {
      setStatus("Too many requests — wait a moment and try again.", true);
      return;
    }
    if (response.status === 413) {
      setStatus("That file is larger than the 25MB limit.", true);
      return;
    }
    if (!response.ok) {
      setStatus(`Analysis failed (HTTP ${response.status}).`, true);
      return;
    }

    const data = await response.json();
    renderResult(data);
    setStatus("");
  } catch (err) {
    setStatus("Couldn't reach the audio engine. Check your connection and try again.", true);
  } finally {
    analyzeBtn.disabled = false;
  }
});

function renderResult(data) {
  const pitch = data.pitch || {};
  document.getElementById("r-note").textContent = pitch.note || "—";
  document.getElementById("r-hz").textContent = pitch.mean_hz ? `${pitch.mean_hz} Hz` : "—";
  document.getElementById("r-key").textContent = data.key || "—";
  document.getElementById("r-dur").textContent = data.duration_sec ? `${data.duration_sec}s` : "—";

  const confidence = pitch.confidence || 0;
  document.getElementById("r-conf-fill").style.width = `${Math.round(confidence * 100)}%`;
  document.getElementById("r-conf-text").textContent = `${Math.round(confidence * 100)}%`;

  resultEl.hidden = false;
}

async function checkEngine() {
  try {
    const response = await fetch(`${BACKEND_URL}/health`);
    const data = await response.json();
    engineStatusEl.textContent = data.status === "online"
      ? "audio engine online"
      : "audio engine degraded";
  } catch (err) {
    engineStatusEl.textContent = "audio engine unreachable";
  }
}

checkEngine();
