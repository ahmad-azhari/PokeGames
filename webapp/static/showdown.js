// Cliente JS para interactuar con /api/ask-model y mostrar resultado en showdown.html

document.addEventListener("DOMContentLoaded", () => {
  const container = document.querySelector(".main-content") || document.body;

  // Panel UI (centrado, texto en negro)
  const panel = document.createElement("div");
  panel.className = "llm-panel";
  panel.style =
    "margin:16px auto; padding:12px; border:1px solid #ddd; border-radius:6px; background:#fff; max-width:900px; color:#000; box-shadow:0 2px 6px rgba(0,0,0,0.04);";

  panel.innerHTML = `
    <h2 style="text-align:center;margin-top:0;">Asistente LLM - Completa equipos / preguntas</h2>
    <textarea id="llm-question" rows="3" style="width:100%; color:#000; background:#fff; border:1px solid #ccc; padding:8px;" placeholder="Escribe tu pregunta aquí (ej: Completa mi equipo: Infernape, Sceptile, Scizor)"></textarea>
    <div style="display:flex;gap:8px;align-items:center;margin-top:8px; justify-content:center;">
      <label for="llm-topn">Num de pokemon en contexto:</label>
      <input id="llm-topn" type="number" value="1025" min="0" max="1025" step="10" style="width:100px;">
      <button id="llm-submit" style="padding:6px 12px;">Preguntar</button>
      <button id="llm-clear" style="padding:6px 12px;">Limpiar</button>
      <span id="llm-status" style="margin-left:8px;color:#666;"></span>
    </div>
    <pre id="llm-output" style="white-space:pre-wrap;margin-top:12px;background:#f7f7f7;padding:10px;border-radius:4px;min-height:120px;color:#000;"></pre>
  `;

  // Insertar el panel justo después del título <h1> para que quede debajo y centrado
  const title = container.querySelector("h1");
  if (title && title.parentElement) {
    title.insertAdjacentElement("afterend", panel);
  } else {
    container.prepend(panel);
  }

  const questionEl = panel.querySelector("#llm-question");
  const topnEl = panel.querySelector("#llm-topn");
  const submitBtn = panel.querySelector("#llm-submit");
  const clearBtn = panel.querySelector("#llm-clear");
  const outputEl = panel.querySelector("#llm-output");
  const statusEl = panel.querySelector("#llm-status");

  async function askModel() {
    const question = questionEl.value.trim();
    // si ponemos 0 en la UI, se enviará 0 (el servidor interpreta 0 o null como "incluir todo")
    const top_n = Number.isNaN(parseInt(topnEl.value, 10))
      ? 1025
      : parseInt(topnEl.value, 10);
    if (!question) {
      outputEl.textContent = "Escribe una pregunta.";
      return;
    }
    statusEl.textContent = "Consultando modelo...";
    submitBtn.disabled = true;
    try {
      const res = await fetch("/api/ask-model", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, top_n }),
      });
      const data = await res.json();
      if (!res.ok) {
        outputEl.textContent = data.error || JSON.stringify(data, null, 2);
      } else {
        outputEl.textContent = data.answer || "(sin respuesta)";
      }
    } catch (err) {
      outputEl.textContent = "Error de red: " + String(err);
    } finally {
      statusEl.textContent = "";
      submitBtn.disabled = false;
    }
  }

  submitBtn.addEventListener("click", askModel);
  questionEl.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") askModel();
  });
  clearBtn.addEventListener("click", () => {
    questionEl.value = "";
    outputEl.textContent = "";
  });

  // Asegurar que todo texto interno del panel sea negro (por si hay reglas CSS globales)
  panel.querySelectorAll("*").forEach((el) => {
    if (el.style) el.style.color = el.style.color || "#000";
  });
});
