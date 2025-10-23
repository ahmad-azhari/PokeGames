// Cliente JS para interactuar con /api/ask-model y mostrar resultado en showdown.html

document.addEventListener("DOMContentLoaded", () => {
  // Elimina paneles LLM inyectados previamente (legacy)
  document
    .querySelectorAll(".llm-panel, .llm-panel-wrapper")
    .forEach((el) => el.remove());

  // Asegura que el iframe de Gradio tenga tamaño razonable y sea responsivo
  const iframe =
    document.getElementById("gradio-frame") ||
    document.querySelector(".gradio-wrapper iframe");
  if (iframe) {
    iframe.style.width = iframe.style.width || "100%";
    iframe.style.maxWidth = "1000px";
    iframe.style.height = iframe.style.height || "760px";
    iframe.style.border = iframe.style.border || "1px solid #ddd";
    iframe.style.borderRadius = iframe.style.borderRadius || "8px";
    iframe.style.boxShadow =
      iframe.style.boxShadow || "0 2px 8px rgba(0,0,0,0.08)";
  }
});
