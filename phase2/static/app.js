"use strict";

const $ = (id) => document.getElementById(id);
const svgNs = "http://www.w3.org/2000/svg";
// GitHub Pages provides a static frontend only. A configured HTTPS API is required
// for real inference; never silently substitute synthetic predictions.
const configuredApi = document.querySelector('meta[name="pcb-api-base"]')?.content.trim() || "";
const onGithubPages = window.location.hostname.endsWith(".github.io");
const API_BASE = configuredApi
  ? (/^https:\/\/[^\s/]+(?:\:\d+)?$/.test(configuredApi) ? configuredApi.replace(/\/$/, "") : null)
  : (onGithubPages ? null : "");
function apiUrl(path) {
  if (API_BASE === null) throw new Error(
    "Inference backend is not configured. The website is online, but AI detection requires a deployed Python API."
  );
  return API_BASE + path;
}

const supported = new Set(["image/png", "image/jpeg", "image/webp"]);
const maxFileBytes = 12 * 1024 * 1024;
const classColors = ["#059669", "#2563eb", "#d97706", "#e11d48", "#7c3aed", "#0891b2"];

let currentFile = null;
let currentFileUrl = null;
let analysis = null;
let selectedId = null;
let modelAvailable = null;
let running = false;
let activeController = null;
let requestSequence = 0;

const els = {
  drop: $("dropzone"),
  input: $("file-input"),
  fileCard: $("picked-file"),
  thumb: $("file-thumb"),
  fileName: $("file-name"),
  fileSize: $("file-size"),
  removeFile: $("remove-file"),
  sample: $("sample-btn"),
  confidence: $("confidence"),
  confidenceValue: $("confidence-value"),
  analyze: $("analyze"),
  analyzeLabel: $("analyze-label"),
  error: $("error"),
  modelIndicator: $("model-indicator"),
  modelStatus: $("model-status"),
  status: $("result-status"),
  empty: $("empty-result"),
  loading: $("loading"),
  imageContent: $("image-content"),
  surface: $("image-surface"),
  image: $("board-image"),
  overlay: $("boxes-overlay"),
  watermark: $("image-watermark"),
  showBoxes: $("show-boxes"),
  zoom: $("zoom-toggle"),
  fullscreen: $("fullscreen"),
  stage: $("image-stage"),
  count: $("detection-count"),
  classes: $("class-count"),
  inference: $("inference-time"),
  imageSize: $("image-size"),
  list: $("detection-list"),
  downloadImage: $("download-image"),
  downloadJson: $("download-json")
};

function message(text = "") {
  els.error.textContent = text;
  els.error.hidden = !text;
}

function setStatus(text, state = "") {
  els.status.textContent = text;
  els.status.className = "status-chip" + (state ? " " + state : "");
}

function currentThreshold() {
  return Number(els.confidence.value) / 100;
}

function updateAction() {
  els.analyze.disabled = !currentFile || running || modelAvailable === false;
  els.analyzeLabel.textContent = running
    ? "Running inference…"
    : modelAvailable === false
      ? (API_BASE === null ? "Cloud inference not connected" : "Inference backend unavailable")
      : currentFile
        ? "Analyze PCB image"
        : "Select an image to continue";
}

function cancelInFlight() {
  requestSequence += 1;
  if (activeController) {
    activeController.abort();
    activeController = null;
  }
  running = false;
}

function resetAnalysis() {
  analysis = null;
  selectedId = null;
  els.image.removeAttribute("src");
  els.overlay.replaceChildren();
  els.overlay.removeAttribute("viewBox");
  els.imageContent.hidden = true;
  els.empty.hidden = false;
  els.loading.hidden = true;
  els.watermark.hidden = true;
  els.imageContent.classList.remove("zoomed");
  els.zoom.textContent = "Zoom 1×";
  els.zoom.setAttribute("aria-pressed", "false");
  els.zoom.disabled = true;
  els.fullscreen.disabled = true;
  els.downloadImage.disabled = true;
  els.downloadJson.disabled = true;
  els.count.textContent = "—";
  els.classes.textContent = "—";
  els.inference.textContent = "—";
  els.imageSize.textContent = "—";
  els.list.replaceChildren();
  const p = document.createElement("p");
  p.className = "quiet";
  p.textContent = "Run an inspection to view detected regions.";
  els.list.appendChild(p);
  setStatus("No analysis yet");
}

function selectFile(file) {
  if (!file) return;
  if (!supported.has(file.type)) {
    message("Unsupported file type. Choose JPG, PNG, or WebP.");
    return;
  }
  if (file.size > maxFileBytes) {
    message("File is larger than 12 MB. Resize or compress it before uploading.");
    return;
  }
  if (file.size === 0) {
    message("The image file is empty.");
    return;
  }
  cancelInFlight();
  if (currentFileUrl) URL.revokeObjectURL(currentFileUrl);
  currentFile = file;
  currentFileUrl = URL.createObjectURL(file);
  els.thumb.src = currentFileUrl;
  els.fileName.textContent = file.name;
  els.fileSize.textContent = (file.size / (1024 * 1024)).toFixed(2) + " MB";
  els.fileCard.hidden = false;
  message();
  resetAnalysis();
  updateAction();
}

function clearFile() {
  cancelInFlight();
  currentFile = null;
  els.input.value = "";
  if (currentFileUrl) URL.revokeObjectURL(currentFileUrl);
  currentFileUrl = null;
  els.thumb.removeAttribute("src");
  els.fileCard.hidden = true;
  message();
  resetAnalysis();
  updateAction();
}

els.drop.addEventListener("click", () => els.input.click());
els.drop.addEventListener("keydown", (event) => {
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    els.input.click();
  }
});
els.input.addEventListener("change", () => {
  selectFile(els.input.files[0]);
  // Allow re-selecting the same file in the next interaction.
  els.input.value = "";
});
els.removeFile.addEventListener("click", clearFile);
els.drop.addEventListener("dragenter", (event) => {
  event.preventDefault();
  els.drop.classList.add("dragover");
});
els.drop.addEventListener("dragover", (event) => {
  event.preventDefault();
  els.drop.classList.add("dragover");
});
els.drop.addEventListener("dragleave", (event) => {
  if (!els.drop.contains(event.relatedTarget)) els.drop.classList.remove("dragover");
});
els.drop.addEventListener("drop", (event) => {
  event.preventDefault();
  els.drop.classList.remove("dragover");
  selectFile(event.dataTransfer?.files?.[0]);
});
window.addEventListener("dragover", (event) => {
  if (Array.from(event.dataTransfer?.types || []).includes("Files")) event.preventDefault();
});
window.addEventListener("drop", (event) => {
  if (event.dataTransfer?.files?.length) event.preventDefault();
});

els.sample.addEventListener("click", async () => {
  els.sample.disabled = true;
  message();
  try {
    const res = await fetch(apiUrl("/api/sample/missing-hole"), {cache: "no-store"});
    if (!res.ok) throw new Error("Bundled sample not found. Select a test-set image from your dataset.");
    const blob = await res.blob();
    selectFile(new File([blob], "sample_missing_hole.jpg", {type: "image/jpeg"}));
  } catch (error) {
    message(error.message || "Sample failed to load.");
  } finally {
    els.sample.disabled = false;
  }
});

function visibleDetections() {
  if (!analysis) return [];
  const threshold = currentThreshold();
  return analysis.detections.filter((d) => d.confidence + 0.000001 >= threshold);
}

function svgElement(tag, attrs = {}) {
  const el = document.createElementNS(svgNs, tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, String(value));
  return el;
}

function fitImageToStage() {
  if (!analysis) return;
  const availableW = Math.max(120, els.stage.clientWidth - 24);
  const availableH = Math.max(110, els.stage.clientHeight - 24);
  const fitScale = Math.min(availableW / analysis.width, availableH / analysis.height);
  const zoomed = els.imageContent.classList.contains("zoomed");
  const displayW = Math.max(1, Math.round(analysis.width * fitScale * (zoomed ? 1.7 : 1)));
  els.surface.style.width = displayW + "px";
}

window.addEventListener("resize", () => { fitImageToStage(); renderResults(); });
document.addEventListener("fullscreenchange", () => { fitImageToStage(); renderResults(); });

function drawBoxes(detections) {
  els.overlay.replaceChildren();
  els.overlay.setAttribute("viewBox", "0 0 " + analysis.width + " " + analysis.height);
  els.overlay.setAttribute("preserveAspectRatio", "none");
  const size = Math.min(analysis.width, analysis.height);
  // Keep text about 13 screen pixels regardless of input resolution.
  const displayedWidth = els.surface.getBoundingClientRect().width || analysis.width;
  const fontsize = Math.max(1.5, Math.round(13 * analysis.width / displayedWidth * 10) / 10);
  const boxHeight = fontsize * 1.65;
  const minX = (n) => Math.max(0, Math.min(n, analysis.width));

  for (const detection of detections) {
    const [x1, y1, x2, y2] = detection.box;
    const color = classColors[detection.class_id] || "#059669";
    const group = svgElement("g", {"class": "region" + (detection.id === selectedId ? " active" : ""), "role": "button", "tabindex": "0", "aria-label": detection.label + ", " + Math.round(detection.confidence * 100) + "% confidence"});
    const rect = svgElement("rect", {
      "class": "region-rect", x: x1, y: y1,
      width: Math.max(1, x2 - x1),
      height: Math.max(1, y2 - y1),
      rx: Math.max(2, size / 230),
      stroke: color
    });
    const labelText = detection.label + "  " + Math.round(detection.confidence * 100) + "%";
    const labelWidth = Math.min(analysis.width, Math.round(labelText.length * fontsize * 0.58 + fontsize * 1.1));
    const lx = minX(Math.min(x1, analysis.width - labelWidth));
    const ly = Math.max(0, y1 - boxHeight);
    const back = svgElement("rect", {x: lx, y: ly, width: labelWidth, height: boxHeight, rx: fontsize * 0.2, fill: color});
    const text = svgElement("text", {
      x: lx + fontsize * 0.55,
      y: ly + boxHeight * 0.67,
      "class": "region-label",
      "font-size": fontsize,
      fill: "#fff"
    });
    text.textContent = labelText;
    group.append(rect, back, text);
    group.addEventListener("click", () => chooseDetection(detection.id));
    group.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        chooseDetection(detection.id);
      }
    });
    els.overlay.appendChild(group);
  }
  els.overlay.style.display = els.showBoxes.checked ? "" : "none";
}

function chooseDetection(id) {
  selectedId = selectedId === id ? null : id;
  renderResults();
  if (selectedId && window.matchMedia("(max-width: 940px)").matches) {
    els.stage.scrollIntoView({behavior: "smooth", block: "center"});
  }
}

function renderResults() {
  if (!analysis) return;
  const filtered = visibleDetections();
  if (selectedId && !filtered.some((d) => d.id === selectedId)) selectedId = null;
  els.count.textContent = String(filtered.length);
  els.classes.textContent = String(new Set(filtered.map((d) => d.class_id)).size);
  els.inference.textContent = analysis.inference_ms + " ms";
  els.imageSize.textContent = analysis.width + " × " + analysis.height;
  els.list.replaceChildren();

  if (filtered.length === 0) {
    const p = document.createElement("p");
    p.className = "no-findings";
    p.textContent = "No candidate regions above " + els.confidence.value + "%. This does not establish a defect-free PCB. Try lowering the threshold or using a labeled dataset image.";
    els.list.appendChild(p);
  } else {
    for (const [index, detection] of filtered.entries()) {
      const row = document.createElement("button");
      row.type = "button";
      row.className = "detection-row" + (selectedId === detection.id ? " active" : "");
      row.setAttribute("aria-pressed", String(selectedId === detection.id));
      const n = document.createElement("span");
      n.className = "row-index";
      n.textContent = String(index + 1).padStart(2, "0");
      const sw = document.createElement("i");
      sw.className = "swatch";
      sw.style.backgroundColor = classColors[detection.class_id] || "#059669";
      const name = document.createElement("span");
      name.className = "row-name";
      name.textContent = detection.label;
      const meta = document.createElement("span");
      meta.className = "row-meta";
      meta.textContent = "candidate";
      const conf = document.createElement("span");
      conf.className = "row-conf";
      conf.textContent = Math.round(detection.confidence * 100) + "%";
      row.append(n, sw, name, meta, conf);
      row.addEventListener("click", () => chooseDetection(detection.id));
      els.list.appendChild(row);
    }
  }
  drawBoxes(filtered);
}

els.confidence.addEventListener("input", () => {
  els.confidenceValue.textContent = els.confidence.value + "%";
  renderResults();
});
els.showBoxes.addEventListener("change", () => {
  els.overlay.style.display = els.showBoxes.checked ? "" : "none";
});

async function checkHealth() {
  if (API_BASE === null) {
    modelAvailable = false;
    els.modelStatus.textContent = "Backend setup required";
    els.modelIndicator.classList.add("offline");
    message("The public interface is ready. Live AI predictions require a cloud Python service and your trained best.pt checkpoint.");
    updateAction();
    return;
  }
  try {
    const response = await fetch(apiUrl("/api/health"), {cache: "no-store"});
    if (!response.ok) throw new Error("unavailable");
    const info = await response.json();
    modelAvailable = info.model_available === true;
    els.modelStatus.textContent = modelAvailable ? "Local model available" : "Checkpoint missing";
    els.modelIndicator.classList.toggle("offline", !modelAvailable);
    if (!modelAvailable) message("The inference service is online but its trained model checkpoint is missing.");
  } catch {
    modelAvailable = false;
    els.modelStatus.textContent = "Server unavailable";
    els.modelIndicator.classList.add("offline");
    message("Cannot reach the inference service. If this is a cloud deployment, check backend status and CORS settings.");
  }
  updateAction();
}

els.analyze.addEventListener("click", async () => {
  if (!currentFile || running || modelAvailable === false) return;
  const fileAtStart = currentFile;
  const currentSequence = ++requestSequence;
  activeController = new AbortController();
  running = true;
  updateAction();
  message();
  els.empty.hidden = true;
  els.imageContent.hidden = true;
  els.loading.hidden = false;
  els.watermark.hidden = true;
  els.downloadImage.disabled = true;
  els.downloadJson.disabled = true;
  setStatus("Analyzing image", "processing");
  const data = new FormData();
  data.append("file", fileAtStart);

  try {
    const response = await fetch(apiUrl("/api/predict"), {
      method: "POST", body: data, signal: activeController.signal, cache: "no-store"
    });
    let result;
    try { result = await response.json(); }
    catch { throw new Error("Invalid server response. Review the PowerShell logs."); }
    if (!response.ok) {
      throw new Error(typeof result.detail === "string" ? result.detail : "Image analysis failed.");
    }
    if (currentSequence !== requestSequence || fileAtStart !== currentFile) return;
    if (!result.preview || !Array.isArray(result.detections)) {
      throw new Error("Server response is missing expected prediction data.");
    }
    analysis = result;
    selectedId = null;
    els.image.src = result.preview;
    await els.image.decode();
    if (currentSequence !== requestSequence || fileAtStart !== currentFile) return;
    els.empty.hidden = true;
    els.loading.hidden = true;
    els.imageContent.hidden = false;
    fitImageToStage();
    els.watermark.hidden = false;
    els.zoom.disabled = false;
    els.fullscreen.disabled = false;
    els.downloadImage.disabled = false;
    els.downloadJson.disabled = false;
    setStatus("Analysis complete", "success");
    renderResults();
    document.getElementById("report").scrollIntoView({behavior: "smooth", block: "nearest"});
  } catch (error) {
    if (currentSequence !== requestSequence || error.name === "AbortError") return;
    analysis = null;
    els.loading.hidden = true;
    els.empty.hidden = false;
    setStatus("Analysis failed", "error-state");
    message(error.message || "Unable to analyze image.");
  } finally {
    if (currentSequence === requestSequence) {
      running = false;
      activeController = null;
      updateAction();
    }
  }
});

els.zoom.addEventListener("click", () => {
  const zoomed = els.imageContent.classList.toggle("zoomed");
  els.zoom.textContent = zoomed ? "Zoom 1.7×" : "Zoom 1×";
  els.zoom.setAttribute("aria-pressed", String(zoomed));
  fitImageToStage();
  renderResults();
});
els.fullscreen.addEventListener("click", async () => {
  try {
    if (document.fullscreenElement === els.stage) await document.exitFullscreen();
    else if (els.stage.requestFullscreen) await els.stage.requestFullscreen();
    else message("Full screen is not supported in this browser.");
  } catch { message("The browser blocked full-screen display."); }
});

function initiateDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 3000);
}

function renderExportCanvas() {
  const canvas = document.createElement("canvas");
  canvas.width = analysis.width;
  canvas.height = analysis.height;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("Canvas export is unavailable.");
  if (!els.image.complete || !els.image.naturalWidth) {
    throw new Error("Inspection image has not finished loading.");
  }
  ctx.drawImage(els.image, 0, 0, analysis.width, analysis.height);
  const fontsize = Math.min(40, Math.max(11, Math.round(Math.min(analysis.width, analysis.height) / 30)));
  const lineWidth = Math.max(3, Math.round(Math.min(analysis.width, analysis.height) / 260));
  const barHeight = Math.ceil(fontsize * 1.6);
  ctx.font = "bold " + fontsize + "px Arial, sans-serif";
  ctx.textBaseline = "middle";
  for (const detection of visibleDetections()) {
    const [x1, y1, x2, y2] = detection.box;
    const color = classColors[detection.class_id] || "#059669";
    ctx.strokeStyle = color;
    ctx.lineWidth = lineWidth;
    ctx.strokeRect(x1, y1, Math.max(1, x2 - x1), Math.max(1, y2 - y1));
    const label = detection.label + "  " + Math.round(detection.confidence * 100) + "%";
    const width = Math.min(analysis.width, Math.ceil(ctx.measureText(label).width + 20));
    const tx = Math.max(0, Math.min(x1, analysis.width - width));
    const ty = Math.max(0, y1 - barHeight);
    ctx.fillStyle = color;
    ctx.fillRect(tx, ty, width, barHeight);
    ctx.fillStyle = "#fff";
    ctx.fillText(label, tx + 10, ty + barHeight / 2);
  }
  return canvas;
}

els.downloadImage.addEventListener("click", async () => {
  if (!analysis) return;
  try {
    const canvas = renderExportCanvas();
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
    if (!blob) throw new Error("Could not create PNG export.");
    initiateDownload(blob, "pcb-vision-inspection.png");
  } catch (error) { message(error.message || "Image export failed."); }
});

els.downloadJson.addEventListener("click", () => {
  if (!analysis) return;
  const report = {
    application: "PCB Vision Inspector",
    generated_at: new Date().toISOString(),
    source_filename: currentFile?.name || "unknown",
    model: analysis.model,
    candidate_floor: analysis.candidate_floor,
    confidence_threshold: currentThreshold(),
    visible_count: visibleDetections().length,
    image: {
      processed_width: analysis.width,
      processed_height: analysis.height,
      original_width: analysis.original_width,
      original_height: analysis.original_height,
    },
    inference_ms: analysis.inference_ms,
    detections: visibleDetections().map((d) => ({
      class_id: d.class_id,
      label: d.label,
      confidence: d.confidence,
      box_xyxy: d.box
    })),
    limitations: "Experimental detection output; not certified PCB QA.",
  };
  initiateDownload(
    new Blob([JSON.stringify(report, null, 2)], {type: "application/json"}),
    "pcb-vision-inspection.json"
  );
});

window.addEventListener("beforeunload", () => {
  if (currentFileUrl) URL.revokeObjectURL(currentFileUrl);
});
resetAnalysis();
updateAction();
checkHealth();
