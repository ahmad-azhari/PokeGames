// Cliente JS para interactuar con /api/ask-model y mostrar resultado en showdown.html

document.addEventListener("DOMContentLoaded", () => {
  // Elimina paneles LLM inyectados previamente (legacy)
  document.querySelectorAll(".llm-panel, .llm-panel-wrapper").forEach((el) => el.remove());
});
