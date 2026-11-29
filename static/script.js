const fileInput = document.getElementById("file");
const drop = document.getElementById("drop");
const dropInner = document.getElementById("dropInner");
const dropText = document.getElementById("dropText");
const preview = document.getElementById("preview");
const previewWrap = document.getElementById("previewWrap");
const changeBtn = document.getElementById("changeBtn");
const goBtn = document.getElementById("go");
const statusEl = document.getElementById("status");
const results = document.getElementById("results");

let selected = null;
let currentAudio = null;
let selectedLevel = "Mild";

document.querySelectorAll(".level-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".level-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    selectedLevel = btn.dataset.level;
  });
});

function setStatus(msg, isError = false) {
  statusEl.textContent = msg;
  statusEl.classList.toggle("error", isError);
}

function pick(file) {
  if (!file) return;
  if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
    setStatus("Use a PNG, JPG or WEBP image.", true);
    return;
  }
  if (file.size > 5 * 1024 * 1024) {
    setStatus("Image is larger than 5 MB.", true);
    return;
  }
  selected = file;
  preview.src = URL.createObjectURL(file);
  previewWrap.hidden = false;
  drop.hidden = true;
  goBtn.disabled = false;
  setStatus("");
}

changeBtn.addEventListener("click", () => {
  selected = null;
  preview.src = "";
  previewWrap.hidden = true;
  drop.hidden = false;
  goBtn.disabled = true;
  fileInput.value = "";
  setStatus("");
});

fileInput.addEventListener("change", () => pick(fileInput.files[0]));

["dragover", "dragenter"].forEach((ev) =>
  drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); })
);
["dragleave", "drop"].forEach((ev) =>
  drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); })
);
drop.addEventListener("drop", (e) => pick(e.dataTransfer.files[0]));

goBtn.addEventListener("click", async () => {
  if (!selected) return;
  goBtn.disabled = true;
  setStatus("Reading your design and sharpening the insults...");
  results.innerHTML = "";

  const form = new FormData();
  form.append("file", selected);
  form.append("level", selectedLevel);

  try {
    const res = await fetch("/api/roast", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Something went wrong.");
    render(data.roast);
    setStatus("Done. Press the speaker buttons to hear it.");
  } catch (err) {
    setStatus(err.message, true);
  } finally {
    goBtn.disabled = false;
  }
});

function render(r) {
  results.innerHTML = "";
  const card = document.createElement("article");
  card.className = "card";
  card.dataset.level = r.level;
  card.innerHTML = `
    <div class="card-head">${escapeHtml(r.level)} Roast</div>
    ${langBlock("PASHTO", "ps", r.pashto)}
    ${langBlock("URDU", "ur", r.urdu)}
    <p class="en">${escapeHtml(r.english || "")}</p>
  `;
  results.appendChild(card);
  results.querySelectorAll(".say").forEach((btn) => {
    btn.addEventListener("click", () => speak(btn));
  });
}

function langBlock(name, code, text) {
  return `
    <div class="lang">
      <div class="lang-row">
        <span class="lang-name">${name}</span>
        <button class="say" data-lang="${code}" data-text="${escapeAttr(text)}">Play voice</button>
      </div>
      <p class="roast-text" lang="${code}">${escapeHtml(text)}</p>
    </div>`;
}

async function speak(btn) {
  if (currentAudio) currentAudio.pause();
  const label = btn.textContent;
  btn.disabled = true;
  btn.textContent = "Loading...";

  try {
    const res = await fetch("/api/speak", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: btn.dataset.text, lang: btn.dataset.lang }),
    });
    if (!res.ok) throw new Error("TTS failed");
    const blob = await res.blob();
    currentAudio = new Audio(URL.createObjectURL(blob));
    await currentAudio.play();
  } catch (err) {
    // Fallback to the browser voice if the Google voice fails
    const u = new SpeechSynthesisUtterance(btn.dataset.text);
    u.lang = btn.dataset.lang === "ps" ? "ps-AF" : "ur-PK";
    speechSynthesis.cancel();
    speechSynthesis.speak(u);
    setStatus("Google voice failed. Using the browser voice instead.", true);
  } finally {
    btn.disabled = false;
    btn.textContent = label;
  }
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}
function escapeAttr(s) { return escapeHtml(s); }
