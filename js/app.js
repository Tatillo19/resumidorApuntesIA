const API_BASE = "http://127.0.0.1:8000";

const SAMPLE_GUIDE = {
  title: "Sistemas operativos: procesos, hilos y planificación de CPU",
  sourceLabel: "Ejemplo de estudio · Estructura de guía",
  rawNotes: `1. Concepto de proceso y bloque de control (PCB)
Un proceso es un programa en ejecución que dispone de su propio espacio de direcciones, registros, pila y recursos asignados. El sistema operativo lo gestiona mediante el PCB (Process Control Block), donde guarda su identificador, estado actual y contexto de ejecución.

2. Hilos (threads) dentro de un proceso
Un hilo es la unidad básica de utilización de CPU dentro de un proceso. Varios hilos de un mismo proceso comparten el código, los datos globales y los archivos abiertos, pero cada uno mantiene su propia pila, contador de programa y registros.

3. Estados y planificación a corto plazo
Los procesos transitan entre estados como nuevo, listo, en ejecución, bloqueado y terminado. El planificador a corto plazo decide qué proceso listo pasa a CPU según criterios como el tiempo de respuesta, el rendimiento y la equidad.`,
  overview:
    "Este tema explica cómo el sistema operativo organiza la ejecución concurrente de programas mediante procesos e hilos y cómo asigna la CPU. La idea central es separar la propiedad de recursos del flujo de ejecución para equilibrar eficiencia y respuesta.",
  sections: [
    {
      heading: "1. Proceso y bloque de control (PCB)",
      body: "Un proceso representa un programa activo con espacio de direcciones y recursos propios. Para suspenderlo y reanudarlo con precisión, el sistema operativo registra su estado y contexto en el PCB."
    },
    {
      heading: "2. Hilos dentro de un proceso",
      body: "Los hilos permiten ejecutar tareas concurrentes compartiendo memoria y archivos del proceso, reduciendo el coste frente a crear procesos separados y conservando pila y registros propios."
    },
    {
      heading: "3. Estados y planificación de CPU",
      body: "A lo largo de su ciclo de vida, un proceso pasa por estados como nuevo, listo, en ejecución, bloqueado o terminado. El planificador a corto plazo elige qué proceso listo toma la CPU."
    }
  ],
  glossary: [
    {
      term: "Proceso",
      definition: "Programa en ejecución con espacio de direcciones, contexto y recursos asignados.",
      example: "Un navegador y un editor de texto activos funcionan como procesos distintos."
    },
    {
      term: "PCB",
      definition: "Estructura del sistema operativo que conserva el estado y contexto de un proceso.",
      example: "Permite retomar la ejecución en el punto exacto tras un cambio de contexto."
    },
    {
      term: "Hilo",
      definition: "Unidad de ejecución dentro de un proceso que comparte memoria pero tiene pila propia.",
      example: "Un hilo descarga datos en segundo plano mientras otro responde a la interfaz."
    }
  ],
  flow: ["Programa", "Proceso (PCB)", "Listo", "CPU", "Bloqueado / Terminado"],
  comparison: [
    {
      dimension: "Memoria y recursos",
      left_label: "Proceso",
      right_label: "Hilo",
      left: "Espacio propio y aislado",
      right: "Comparte código, datos y archivos del proceso"
    },
    {
      dimension: "Contexto propio",
      left_label: "Proceso",
      right_label: "Hilo",
      left: "PCB completo",
      right: "Contador de programa, registros y pila"
    }
  ],
  reviewPoints: [
    "Distingue entre poseer recursos (proceso) y ejecutar instrucciones (hilo).",
    "Un proceso en estado bloqueado espera un evento y no entra en el reparto de CPU hasta que este ocurre.",
    "Revisa los criterios de planificación (respuesta, rendimiento y equidad) según el contexto del temario."
  ],
  quiz: [
    {
      question: "¿Qué guarda el sistema operativo en el PCB de un proceso?",
      hint: "Piensa en cómo se suspende y reanuda la ejecución sin perder el hilo.",
      answer: "Guarda su identificador, su estado actual y su contexto de ejecución."
    },
    {
      question: "¿Qué comparten los hilos de un mismo proceso y qué conserva cada uno por separado?",
      hint: "Compara los recursos comunes con lo que necesita cada flujo de ejecución.",
      answer: "Comparten el código, los datos globales y los archivos abiertos; cada hilo conserva su propia pila, contador de programa y registros."
    }
  ]
};

const state = {
  guide: null,
  savedGuides: [],
  selectedFile: null,
  searchQuery: "",
  busy: false
};

const els = {
  themeToggle: document.getElementById("theme-toggle"),
  themeLabel: document.getElementById("theme-label"),
  engineBadge: document.getElementById("engine-badge"),
  toggleKeyPanelBtn: document.getElementById("toggle-key-panel-btn"),
  apiKeyBox: document.getElementById("api-key-box"),
  geminiKeyInput: document.getElementById("gemini-key-input"),
  saveKeyBtn: document.getElementById("save-key-btn"),
  clearKeyBtn: document.getElementById("clear-key-btn"),
  loadExampleBtn: document.getElementById("load-example-btn"),
  wordCount: document.getElementById("word-count"),
  tabPaste: document.getElementById("tab-paste"),
  tabFile: document.getElementById("tab-file"),
  panelPaste: document.getElementById("panel-paste"),
  panelFile: document.getElementById("panel-file"),
  topicTitle: document.getElementById("topic-title"),
  notesInput: document.getElementById("notes-input"),
  fileInput: document.getElementById("file-input"),
  dropzone: document.getElementById("dropzone"),
  fileBadge: document.getElementById("file-badge"),
  uploadGuideBtn: document.getElementById("upload-guide-btn"),
  statusMessage: document.getElementById("status-message"),
  clearBtn: document.getElementById("clear-btn"),
  buildGuideBtn: document.getElementById("build-guide-btn"),
  refreshGuidesBtn: document.getElementById("refresh-guides-btn"),
  searchGuidesInput: document.getElementById("search-guides-input"),
  savedGuidesList: document.getElementById("saved-guides-list"),
  copyBtn: document.getElementById("copy-btn"),
  downloadBtn: document.getElementById("download-btn"),
  printBtn: document.getElementById("print-btn"),
  guideOutput: document.getElementById("guide-output"),
  focusNotesLink: document.getElementById("focus-notes-link")
};

function getSelectedOutputMode() {
  const checked = document.querySelector('input[name="output-mode"]:checked');
  return checked ? checked.value : "full";
}

function escapeText(value) {
  const span = document.createElement("span");
  span.textContent = value ?? "";
  return span.innerHTML;
}

function setStatus(text, kind = "info") {
  els.statusMessage.textContent = text;
  els.statusMessage.className = `status-note is-${kind}`;
  els.statusMessage.hidden = false;
}

function clearStatus() {
  els.statusMessage.hidden = true;
  els.statusMessage.textContent = "";
}

function setBusy(isBusy) {
  state.busy = isBusy;
  els.buildGuideBtn.disabled = isBusy;
  els.uploadGuideBtn.disabled = isBusy;
  els.refreshGuidesBtn.disabled = isBusy;
  els.buildGuideBtn.textContent = isBusy ? "Organizando..." : "Organizar guía";
  els.uploadGuideBtn.textContent = isBusy ? "Procesando archivo..." : "Generar guía desde archivo";
}

function updateWordCounter() {
  const words = els.notesInput.value.trim() ? els.notesInput.value.trim().split(/\s+/).length : 0;
  els.wordCount.textContent = `${words} ${words === 1 ? "palabra" : "palabras"}`;
}

function switchInputTab(mode) {
  const pasteActive = mode === "paste";
  els.tabPaste.classList.toggle("is-active", pasteActive);
  els.tabPaste.setAttribute("aria-selected", String(pasteActive));
  els.tabFile.classList.toggle("is-active", !pasteActive);
  els.tabFile.setAttribute("aria-selected", String(!pasteActive));
  els.panelPaste.hidden = !pasteActive;
  els.panelFile.hidden = pasteActive;
  clearStatus();
}

function renderSavedGuides() {
  const q = state.searchQuery.trim().toLowerCase();
  const filtered = q
    ? state.savedGuides.filter((g) => (g.title || "").toLowerCase().includes(q))
    : state.savedGuides;

  if (!filtered.length) {
    const emptyMsg = q
      ? "No hay guías guardadas que coincidan con ese filtro."
      : "Aún no hay guías guardadas. Organiza un apunte para conservarlo.";
    els.savedGuidesList.innerHTML = `<li class="saved-empty">${escapeText(emptyMsg)}</li>`;
    return;
  }

  els.savedGuidesList.innerHTML = filtered
    .map((item) => {
      const blocksText = `${item.blocks_count} ${item.blocks_count === 1 ? "bloque" : "bloques"}`;
      const safeId = escapeText(String(item.id));
      return `
        <li class="saved-row">
          <button type="button" class="saved-item-btn" data-open-id="${safeId}">
            <span class="saved-item-name">${escapeText(item.title)}</span>
            <span class="saved-item-meta">${escapeText(blocksText)}</span>
          </button>
          <button
            type="button"
            class="saved-delete-btn"
            data-delete-id="${safeId}"
            aria-label="Borrar guía ${escapeText(item.title)}"
          >
            Borrar
          </button>
        </li>
      `;
    })
    .join("");
}

function renderEmptyGuide() {
  if (els.copyBtn) els.copyBtn.disabled = true;
  if (els.downloadBtn) els.downloadBtn.disabled = true;
  if (els.printBtn) els.printBtn.disabled = true;

  els.guideOutput.innerHTML = `
    <div class="guide-header-block">
      <p class="guide-meta-line">Idea principal</p>
      <h3 class="guide-doc-title">Convierte tus apuntes en una guía lista para repasar</h3>
    </div>
    <p class="guide-prose">
      Añade un título y pega tus notas o sube un archivo (.txt, .md, .pdf o .docx) para estructurar el tema sin perder fidelidad al texto.
    </p>
    <div class="preview-pillars" aria-label="Partes de la guía">
      <div class="preview-pillar">Visión general y apartados</div>
      <div class="preview-pillar">Glosario y esquema visual</div>
      <div class="preview-pillar">Puntos clave de repaso</div>
      <div class="preview-pillar">Preguntas de autoevaluación</div>
    </div>
  `;
}

function renderGuide(guide) {
  if (!guide) {
    renderEmptyGuide();
    return;
  }

  if (els.copyBtn) els.copyBtn.disabled = false;
  if (els.downloadBtn) els.downloadBtn.disabled = false;
  if (els.printBtn) els.printBtn.disabled = false;

  const sectionsMarkup = (guide.sections || [])
    .map(
      (sec) => `
      <article class="topic-entry">
        <h4>${escapeText(sec.heading)}</h4>
        <p>${escapeText(sec.body)}</p>
      </article>
    `
    )
    .join("");

  const glossaryMarkup = (guide.glossary || [])
    .map(
      (item) => `
      <div class="glossary-card">
        <dt>${escapeText(item.term)}</dt>
        <dd>${escapeText(item.definition)}</dd>
        ${item.example ? `<dd class="example-line">Ejemplo: ${escapeText(item.example)}</dd>` : ""}
      </div>
    `
    )
    .join("");

  const flowList = guide.flow || [];
  const flowMarkup = flowList
    .map(
      (step, i) => `
      <span class="flow-step">${escapeText(step)}</span>
      ${i < flowList.length - 1 ? '<span class="flow-sep" aria-hidden="true">→</span>' : ""}
    `
    )
    .join("");

  const comparisonRows = guide.comparison || [];
  const firstRow = comparisonRows[0] || {};
  const colLeft = firstRow.left_label || "Apartado inicial";
  const colRight = firstRow.right_label || "Apartado siguiente";

  const rowsMarkup = comparisonRows
    .map(
      (row) => `
      <tr>
        <td><strong>${escapeText(row.dimension)}</strong></td>
        <td>${escapeText(row.left)}</td>
        <td>${escapeText(row.right)}</td>
      </tr>
    `
    )
    .join("");

  const pointsMarkup = (guide.review_points || guide.reviewPoints || [])
    .map((pt) => `<li>${escapeText(pt)}</li>`)
    .join("");

  const quizItems = guide.quiz || [];
  const quizMarkup = quizItems.length
    ? quizItems
        .map(
          (q, idx) => `
        <article class="quiz-card">
          <p class="quiz-question">${idx + 1}. ${escapeText(q.question)}</p>
          ${q.hint ? `<p class="quiz-hint">Pista: ${escapeText(q.hint)}</p>` : ""}
          <div class="quiz-actions">
            <button type="button" class="btn btn-outline btn-sm" data-toggle-answer="quiz-ans-${idx}" aria-expanded="false">
              Ver respuesta
            </button>
          </div>
          <p id="quiz-ans-${idx}" class="quiz-answer" hidden>${escapeText(q.answer)}</p>
        </article>
      `
        )
        .join("")
    : '<p class="saved-empty">No hay preguntas disponibles para esta guía.</p>';

  const rawText = guide.raw_notes || guide.rawNotes || "";
  const sourceBlockMarkup = rawText
    ? `
    <div class="guide-block">
      <details class="source-details">
        <summary class="source-summary">Ver apuntes originales de referencia</summary>
        <pre class="source-raw-text">${escapeText(rawText)}</pre>
      </details>
    </div>
  `
    : "";

  const renameBtnMarkup = guide.id
    ? `<button type="button" id="rename-guide-btn" class="btn btn-quiet">Renombrar</button>`
    : "";

  const isSummaryOnly = (guide.output_mode || guide.outputMode) === "summary";
  const extendedBlocksMarkup = isSummaryOnly
    ? ""
    : `
    <div class="guide-block">
      <h3>Glosario de conceptos clave</h3>
      <dl class="glossary-list">${glossaryMarkup}</dl>
    </div>

    <div class="guide-block">
      <h3>Esquema visual</h3>
      <div class="scheme-box">
        <div class="flow-track" aria-label="Secuencia del tema">${flowMarkup}</div>
        <div class="table-scroll">
          <table class="scheme-table">
            <thead>
              <tr>
                <th>Aspecto</th>
                <th>${escapeText(colLeft)}</th>
                <th>${escapeText(colRight)}</th>
              </tr>
            </thead>
            <tbody>${rowsMarkup}</tbody>
          </table>
        </div>
      </div>
    </div>

    <div class="guide-block">
      <h3>Puntos clave para repasar</h3>
      <ul class="review-points">${pointsMarkup}</ul>
    </div>

    <div class="guide-block">
      <h3>Preguntas de autoevaluación</h3>
      <div class="quiz-list">${quizMarkup}</div>
    </div>
  `;

  els.guideOutput.innerHTML = `
    <div class="guide-header-block">
      <p class="guide-meta-line">${escapeText(guide.source_label || guide.sourceLabel || "Guía de estudio")}</p>
      <div class="saved-header">
        <h3 class="guide-doc-title">${escapeText(guide.title)}</h3>
        ${renameBtnMarkup}
      </div>
    </div>

    <div class="guide-block">
      <h3>${isSummaryOnly ? "Resumen general" : "Visión general"}</h3>
      <p class="guide-prose">${escapeText(guide.overview)}</p>
    </div>

    <div class="guide-block">
      <h3>${isSummaryOnly ? "Ideas principales por partes" : "Resumen por apartados"}</h3>
      ${sectionsMarkup}
    </div>

    ${extendedBlocksMarkup}

    ${sourceBlockMarkup}
  `;

  const renameBtn = document.getElementById("rename-guide-btn");
  if (renameBtn) {
    renameBtn.addEventListener("click", handleRenameActiveGuide);
  }
}

async function handleRenameActiveGuide() {
  if (!state.guide?.id || state.busy) return;
  const currentTitle = state.guide.title || "";
  const nextTitle = window.prompt("Nuevo título para esta guía:", currentTitle);
  if (nextTitle === null) return;
  const trimmed = nextTitle.trim();
  if (!trimmed || trimmed === currentTitle) return;

  setBusy(true);
  try {
    const res = await fetch(`${API_BASE}/api/guides/${encodeURIComponent(state.guide.id)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: trimmed })
    });
    if (!res.ok) {
      throw new Error("No se pudo actualizar el título.");
    }
    const updated = await res.json();
    state.guide = updated;
    renderGuide(state.guide);
    await fetchSavedGuides();
    setStatus("Título actualizado en tu cuaderno guardado.", "info");
  } catch {
    setStatus("No se ha podido cambiar el título de la guía.", "error");
  } finally {
    setBusy(false);
  }
}

async function fetchServiceStatus() {
  try {
    const res = await fetch(`${API_BASE}/api/status`);
    if (!res.ok) throw new Error();
    const info = await res.json();
    if (els.engineBadge) {
      els.engineBadge.textContent = info.mode_label || "Modo local fiel al texto";
    }
  } catch {
    if (els.engineBadge) {
      els.engineBadge.textContent = "Sin conexión local";
    }
  }
}

async function saveApiKeyConfig(explicitKey = null) {
  if (state.busy) return;
  const keyToSave = explicitKey !== null ? explicitKey : (els.geminiKeyInput?.value || "").trim();
  setBusy(true);
  try {
    const res = await fetch(`${API_BASE}/api/config/api-key`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ api_key: keyToSave || null })
    });
    if (!res.ok) throw new Error("No se pudo guardar la configuración.");
    const info = await res.json();
    if (els.engineBadge) {
      els.engineBadge.textContent = info.mode_label || "Modo local fiel al texto";
    }
    if (els.geminiKeyInput) {
      els.geminiKeyInput.value = "";
    }
    setStatus(
      info.ai_configured
        ? "Clave guardada. Las nuevas guías usarán la IA en la nube."
        : "Clave eliminada. Las nuevas guías usarán el modo local fiel al texto.",
      "info"
    );
  } catch {
    setStatus("No se ha podido actualizar la clave de API.", "error");
  } finally {
    setBusy(false);
  }
}

async function fetchSavedGuides() {
  try {
    const res = await fetch(`${API_BASE}/api/guides`);
    if (!res.ok) {
      throw new Error("No se pudo obtener el listado de guías.");
    }
    state.savedGuides = await res.json();
    renderSavedGuides();
  } catch {
    els.savedGuidesList.innerHTML =
      '<li class="saved-empty">Conecta el servidor local en el puerto 8000 para ver guías guardadas.</li>';
  }
}

async function openSavedGuide(guideId) {
  try {
    const res = await fetch(`${API_BASE}/api/guides/${encodeURIComponent(guideId)}`);
    if (!res.ok) {
      throw new Error("No se pudo abrir la guía.");
    }
    const loaded = await res.json();
    state.guide = loaded;
    renderGuide(state.guide);
    setStatus(`Guía «${loaded.title}» cargada desde el cuaderno guardado.`, "info");
  } catch {
    setStatus("No se ha podido reabrir esa guía guardada.", "error");
  }
}

async function deleteSavedGuide(guideId) {
  if (state.busy) return;
  try {
    const res = await fetch(`${API_BASE}/api/guides/${encodeURIComponent(guideId)}`, {
      method: "DELETE"
    });
    if (!res.ok) {
      throw new Error("No se pudo borrar la guía.");
    }

    if (state.guide && String(state.guide.id) === String(guideId)) {
      state.guide = null;
      renderGuide(null);
    }

    await fetchSavedGuides();
    setStatus("Guía eliminada de tu cuaderno guardado.", "info");
  } catch {
    setStatus("No se ha podido eliminar la guía seleccionada.", "error");
  }
}

async function buildGuideFromNotes() {
  if (state.busy) return;
  const raw = els.notesInput.value.trim();
  if (!raw) {
    setStatus("Escribe o pega algún apunte, o pulsa «Cargar ejemplo» para probar.", "error");
    return;
  }

  setBusy(true);
  clearStatus();

  try {
    const res = await fetch(`${API_BASE}/api/guides`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: els.topicTitle.value.trim() || null,
        raw_notes: raw,
        output_mode: getSelectedOutputMode()
      })
    });

    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.detail || "No se pudo organizar la guía.");
    }

    const created = await res.json();
    state.guide = created;
    renderGuide(state.guide);
    await fetchSavedGuides();
    setStatus("Guía organizada y guardada en tu cuaderno.", "info");
  } catch (err) {
    const msg =
      err instanceof TypeError
        ? "No se pudo conectar con el servicio local (127.0.0.1:8000). Comprueba que está activo."
        : err.message;
    setStatus(msg, "error");
  } finally {
    setBusy(false);
  }
}

async function buildGuideFromUploadedFile() {
  if (state.busy) return;
  const file = state.selectedFile || els.fileInput.files?.[0];
  if (!file) {
    setStatus("Selecciona primero un archivo .txt, .md, .pdf o .docx.", "error");
    return;
  }

  setBusy(true);
  clearStatus();

  try {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("output_mode", getSelectedOutputMode());
    const customTitle = els.topicTitle.value.trim();
    if (customTitle) {
      formData.append("title", customTitle);
    }

    const res = await fetch(`${API_BASE}/api/guides/upload`, {
      method: "POST",
      body: formData
    });

    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.detail || "No se pudo procesar el archivo.");
    }

    const created = await res.json();
    state.guide = created;
    renderGuide(state.guide);
    await fetchSavedGuides();
    setStatus(`Guía creada y guardada a partir de «${file.name}».`, "info");
  } catch (err) {
    const msg =
      err instanceof TypeError
        ? "No se pudo conectar con el servicio local (127.0.0.1:8000). Comprueba que está activo."
        : err.message;
    setStatus(msg, "error");
  } finally {
    setBusy(false);
  }
}

function loadExample() {
  els.topicTitle.value = SAMPLE_GUIDE.title;
  els.notesInput.value = SAMPLE_GUIDE.rawNotes;
  state.guide = structuredClone(SAMPLE_GUIDE);
  switchInputTab("paste");
  updateWordCounter();
  renderGuide(state.guide);
  setStatus("Ejemplo cargado. Pulsa «Organizar guía» para guardarlo en tu cuaderno.", "info");
}

function clearForm() {
  els.topicTitle.value = "";
  els.notesInput.value = "";
  els.fileInput.value = "";
  state.selectedFile = null;
  els.fileBadge.hidden = true;
  els.fileBadge.textContent = "";
  updateWordCounter();
  clearStatus();
}

function handleFile(file) {
  if (!file) return;
  if (!/\.(txt|md|pdf|docx)$/i.test(file.name)) {
    setStatus("Formatos compatibles: .txt, .md, .pdf y .docx.", "error");
    return;
  }

  state.selectedFile = file;
  els.fileBadge.textContent = `Archivo listo: ${file.name}`;
  els.fileBadge.hidden = false;

  if (/\.(txt|md)$/i.test(file.name)) {
    const reader = new FileReader();
    reader.onload = (ev) => {
      const text = typeof ev.target?.result === "string" ? ev.target.result : "";
      els.notesInput.value = text;
      if (!els.topicTitle.value.trim()) {
        els.topicTitle.value = file.name.replace(/\.(txt|md)$/i, "");
      }
      updateWordCounter();
    };
    reader.readAsText(file, "UTF-8");
  } else if (!els.topicTitle.value.trim()) {
    els.topicTitle.value = file.name.replace(/\.(pdf|docx)$/i, "");
  }

  setStatus(
    `Archivo «${file.name}» seleccionado. Pulsa «Generar guía desde archivo» para procesarlo.`,
    "info"
  );
}

function guideAsMarkdown(guide) {
  if (!guide) return "";
  const out = [`# ${guide.title}`, "", "## Visión general", guide.overview, "", "## Resumen por apartados"];
  (guide.sections || []).forEach((s) => {
    out.push(`### ${s.heading}`, s.body, "");
  });
  out.push("## Glosario de conceptos clave");
  (guide.glossary || []).forEach((g) => {
    out.push(`- **${g.term}:** ${g.definition}${g.example ? ` — Ejemplo: ${g.example}` : ""}`);
  });
  out.push("", "## Puntos clave para repasar");
  (guide.review_points || guide.reviewPoints || []).forEach((p) => {
    out.push(`- ${p}`);
  });
  if ((guide.quiz || []).length) {
    out.push("", "## Preguntas de autoevaluación");
    guide.quiz.forEach((q, i) => {
      out.push(`${i + 1}. **${q.question}**`, `   - Respuesta: ${q.answer}`);
    });
  }
  return out.join("\n");
}

async function copyGuideText() {
  if (!state.guide) return;
  try {
    await navigator.clipboard.writeText(guideAsMarkdown(state.guide));
    setStatus("Guía copiada al portapapeles.", "info");
  } catch {
    setStatus("No se pudo copiar automáticamente; puedes descargar el archivo .md.", "error");
  }
}

function downloadGuideFile() {
  if (!state.guide) return;
  const md = guideAsMarkdown(state.guide);
  const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  const slug = (state.guide.title || "guia-estudio")
    .toLowerCase()
    .replace(/[^a-z0-9áéíóúñ]+/gi, "-")
    .replace(/^-|-$/g, "");
  a.href = url;
  a.download = `${slug || "guia-estudio"}.md`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
  setStatus("Archivo Markdown descargado.", "info");
}

function getEffectiveDark() {
  const explicit = document.documentElement.getAttribute("data-theme");
  if (explicit === "dark") return true;
  if (explicit === "light") return false;
  return window.matchMedia("(prefers-color-scheme: dark)").matches;
}

function syncThemeButton() {
  const isDark = getEffectiveDark();
  els.themeToggle.setAttribute("aria-pressed", String(isDark));
  els.themeLabel.textContent = isDark ? "Claro" : "Oscuro";
}

function toggleTheme() {
  const nextDark = !getEffectiveDark();
  document.documentElement.setAttribute("data-theme", nextDark ? "dark" : "light");
  syncThemeButton();
}

function initSectionHueShift() {
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const sections = Array.from(document.querySelectorAll("[data-hue-offset]"));
  if (!sections.length || reducedMotion || !("IntersectionObserver" in window)) {
    return;
  }

  const observer = new IntersectionObserver(
    (entries) => {
      const visible = entries
        .filter((e) => e.isIntersecting)
        .sort((a, b) => b.intersectionRatio - a.intersectionRatio);
      if (visible.length > 0) {
        const shift = Number(visible[0].target.getAttribute("data-hue-offset")) || 0;
        document.documentElement.style.setProperty("--hue-shift", String(shift));
      }
    },
    { threshold: [0.25, 0.5, 0.75] }
  );

  sections.forEach((sec) => observer.observe(sec));
}

function initScrollReveal() {
  const items = Array.from(document.querySelectorAll(".reveal"));
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  if (reducedMotion || !("IntersectionObserver" in window)) {
    items.forEach((el) => el.classList.add("is-visible"));
    return;
  }

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.12 }
  );

  items.forEach((el) => observer.observe(el));
}

els.themeToggle.addEventListener("click", toggleTheme);
window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", syncThemeButton);

els.tabPaste.addEventListener("click", () => switchInputTab("paste"));
els.tabFile.addEventListener("click", () => switchInputTab("file"));
els.notesInput.addEventListener("input", updateWordCounter);

if (els.toggleKeyPanelBtn && els.apiKeyBox) {
  els.toggleKeyPanelBtn.addEventListener("click", () => {
    const willOpen = els.apiKeyBox.hidden;
    els.apiKeyBox.hidden = !willOpen;
    els.toggleKeyPanelBtn.setAttribute("aria-expanded", String(willOpen));
    if (willOpen && els.geminiKeyInput) {
      els.geminiKeyInput.focus();
    }
  });
}

if (els.saveKeyBtn) {
  els.saveKeyBtn.addEventListener("click", () => saveApiKeyConfig(null));
}

if (els.clearKeyBtn) {
  els.clearKeyBtn.addEventListener("click", () => saveApiKeyConfig(""));
}

els.loadExampleBtn.addEventListener("click", loadExample);
els.clearBtn.addEventListener("click", clearForm);
els.buildGuideBtn.addEventListener("click", buildGuideFromNotes);
els.uploadGuideBtn.addEventListener("click", buildGuideFromUploadedFile);
els.refreshGuidesBtn.addEventListener("click", fetchSavedGuides);
els.copyBtn.addEventListener("click", copyGuideText);
els.downloadBtn.addEventListener("click", downloadGuideFile);
if (els.printBtn) {
  els.printBtn.addEventListener("click", () => window.print());
}

els.guideOutput.addEventListener("click", (e) => {
  const toggleBtn = e.target.closest("[data-toggle-answer]");
  if (!toggleBtn) return;
  const targetId = toggleBtn.getAttribute("data-toggle-answer");
  const ansEl = targetId ? document.getElementById(targetId) : null;
  if (!ansEl) return;
  const willShow = ansEl.hidden;
  ansEl.hidden = !willShow;
  toggleBtn.setAttribute("aria-expanded", String(willShow));
  toggleBtn.textContent = willShow ? "Ocultar respuesta" : "Ver respuesta";
});

els.searchGuidesInput.addEventListener("input", (e) => {
  state.searchQuery = e.target.value || "";
  renderSavedGuides();
});

els.savedGuidesList.addEventListener("click", (e) => {
  const deleteBtn = e.target.closest("[data-delete-id]");
  if (deleteBtn) {
    deleteSavedGuide(deleteBtn.getAttribute("data-delete-id"));
    return;
  }

  const openBtn = e.target.closest("[data-open-id]");
  if (openBtn) {
    openSavedGuide(openBtn.getAttribute("data-open-id"));
  }
});

els.focusNotesLink.addEventListener("click", () => {
  window.setTimeout(() => els.notesInput.focus(), 250);
});

els.fileInput.addEventListener("change", (e) => {
  handleFile(e.target.files?.[0]);
});

els.dropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  els.dropzone.classList.add("is-dragover");
});

els.dropzone.addEventListener("dragleave", () => {
  els.dropzone.classList.remove("is-dragover");
});

els.dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  els.dropzone.classList.remove("is-dragover");
  handleFile(e.dataTransfer?.files?.[0]);
});

syncThemeButton();
updateWordCounter();
renderGuide(null);
fetchServiceStatus();
fetchSavedGuides();
initSectionHueShift();
initScrollReveal();


