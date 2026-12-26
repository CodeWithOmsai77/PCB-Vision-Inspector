const $ = (id) => document.getElementById(id);
let selectedFile = null;
let lastResult = null;
const accepted = new Set(["image/png", "image/jpeg", "image/webp"]);
const maxSize = 12 * 1024 * 1024;
const colors = ["#34d399", "#60a5fa", "#fbbf24", "#fb7185", "#c4b5fd", "#2dd4bf"];

function showError(message) { $("error").textContent = message; $("error").hidden = !message; }
function setFile(file) {
  showError("");
  if (!file) return;
  if (!accepted.has(file.type)) return showError("Use a PNG, JPEG, or WebP image.");
  if (file.size > maxSize) return showError("Image exceeds the 12 MB size limit.");
  selectedFile = file;
  $("file-name").textContent = file.name + " · " + (file.size / 1024 / 1024).toFixed(2) + " MB";
  $("file-info").hidden = false;
  $("analyze").disabled = false;
  $("analyze-label").textContent = "Analyze PCB image";
}
const drop = $("dropzone");
drop.addEventListener("click", () => $("file-input").click());
drop.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") {e.preventDefault(); $("file-input").click();} });
$("file-input").addEventListener("change", e => setFile(e.target.files[0]));
drop.addEventListener("dragover", e => {e.preventDefault(); drop.classList.add("dragover");});
drop.addEventListener("dragleave", () => drop.classList.remove("dragover"));
drop.addEventListener("drop", e => {e.preventDefault(); drop.classList.remove("dragover"); setFile(e.dataTransfer.files[0]);});
$("clear-file").addEventListener("click", () => {
  selectedFile = null; $("file-input").value = ""; $("file-info").hidden = true;
  $("analyze").disabled = true; $("analyze-label").textContent = "Select image to inspect"; showError("");
});
$("confidence").addEventListener("input", e => $("confidence-value").textContent = e.target.value + "%");
async function checkHealth() {
  try {
    const response = await fetch("/api/health");
    if (!response.ok) throw new Error("Unavailable");
    const health = await response.json();
    const ready = health.model_available;
    $("model-status").textContent = ready ? "Model checkpoint available" : "Model checkpoint missing";
    $("model-status").parentElement.classList.toggle("offline", !ready);
  } catch {
    $("model-status").textContent = "Inference service unavailable";
    $("model-status").parentElement.classList.add("offline");
  }
}
function download(filename, data, mime) {
  const blob = data instanceof Blob ? data : new Blob([data], {type:mime});
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a"); link.href = url; link.download = filename;
  document.body.appendChild(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}
$("download-image").addEventListener("click", async () => {
  if (!lastResult) return;
  const response = await fetch(lastResult.image);
  download("pcb-inspection-annotated.png", await response.blob(), "image/png");
});
$("download-json").addEventListener("click", () => {
  if (!lastResult) return;
  const {image, ...report} = lastResult;
  download("pcb-inspection-report.json", JSON.stringify({...report, threshold:Number($("confidence").value)/100}, null, 2), "application/json");
});
$("analyze").addEventListener("click", async () => {
  if (!selectedFile) return;
  showError(""); lastResult = null;
  $("analyze").disabled = true; $("analyze-label").textContent = "Analyzing…";
  $("empty-result").hidden = true; $("result-body").hidden = true; $("loading").hidden = false;
  $("result-status").textContent = "PROCESSING";
  const form = new FormData();
  form.append("file", selectedFile);
  form.append("confidence", String(Number($("confidence").value) / 100));
  try {
    const response = await fetch("/api/predict", {method:"POST", body:form});
    const result = await response.json();
    if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Analysis failed.");
    lastResult = result;
    $("result-image").src = result.image;
    $("detection-count").textContent = result.total;
    $("class-count").textContent = result.classes_found;
    $("image-size").textContent = result.width + " × " + result.height;
    $("detection-list").replaceChildren();
    if (!result.detections.length) {
      const el = document.createElement("p"); el.className = "no-findings";
      el.textContent = "No detections above the selected threshold. This does not guarantee a defect-free PCB.";
      $("detection-list").appendChild(el);
    }
    for (const detection of result.detections) {
      const row = document.createElement("div"); row.className = "detection-row";
      const swatch = document.createElement("i"); swatch.className = "swatch"; swatch.style.background = colors[detection.class_id];
      const name = document.createElement("span"); name.textContent = detection.label;
      const conf = document.createElement("span"); conf.textContent = Math.round(detection.confidence * 100) + "%";
      row.append(swatch, name, conf); $("detection-list").appendChild(row);
    }
    $("result-body").hidden = false;
    $("result-status").textContent = "ANALYSIS COMPLETE";
  } catch (error) {
    showError(error.message || "Unable to analyze image.");
    $("empty-result").hidden = false;
    $("result-status").textContent = "FAILED";
  } finally {
    $("loading").hidden = true;
    $("analyze").disabled = false; $("analyze-label").textContent = "Analyze PCB image";
  }
});
checkHealth();
