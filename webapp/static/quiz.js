let questions = [];
let current = 0;
let score = 0;
let pistaUsada = false;

function renderQuestion() {
  const q = questions[current];
  const container = document.getElementById("quiz-container");
  container.innerHTML = "";
  pistaUsada = false;
  if (!q) return;

  // Marcador de pregunta arriba
  let marcador = document.getElementById("question-marker");
  if (!marcador) {
    marcador = document.createElement("div");
    marcador.id = "question-marker";
  }
  marcador.textContent = `Pregunta: ${current + 1} / ${questions.length}`;
  container.appendChild(marcador);

  // Question
  const qtext = document.createElement("h2");
  qtext.textContent = q.question;
  container.appendChild(qtext);

  // Image (wait for load before showing rest)
  if (q.pokemon.image_file) {
    const img = document.createElement("img");
    img.src = `/images/${q.pokemon.image_file}`;
    img.alt = q.pokemon.name;
    img.style.maxWidth = "200px";
    img.style.display = "none";
    img.onload = () => {
      img.style.display = "block";
      showRest();
    };
    container.appendChild(img);
  } else {
    showRest();
  }

  function showRest() {
    // Pista para tipo
    if (q.type === "type") {
      const pistaBtn = document.createElement("button");
      pistaBtn.id = "hint-btn";
      pistaBtn.textContent = "Pedir pista (ver tipos del Pokémon)";
      pistaBtn.onclick = () => {
        pistaUsada = true;
        pistaBtn.disabled = true;
        pistaBtn.textContent = "Tipos del Pokémon: ";
        pistaBtn.style.border = "none";
        if (q.pokemon.types && q.pokemon.types.length > 0) {
          q.pokemon.types.forEach((tipo) => {
            const span = document.createElement("span");
            span.textContent = tipo;
            span.style.display = "inline-block";
            span.style.margin = "0 0.5em";
            span.style.padding = "0.2em 0.7em";
            span.style.borderRadius = "1em";
            span.style.color = "#fff";
            span.style.fontWeight = "bold";
            span.style.background = getTypeColor(tipo);
            pistaBtn.appendChild(span);
          });
        } else {
          pistaBtn.textContent += "Desconocido";
        }
      };
      container.appendChild(pistaBtn);
    }
    // Options
    const optionsDiv = document.createElement("div");
    optionsDiv.id = "quiz-options";
    q.options.forEach((opt) => {
      const btn = document.createElement("button");
      btn.textContent = opt;
      btn.onclick = () => {
        if (btn.disabled) return;
        btn.disabled = true;
        btn.classList.add("selected");
        if (opt === q.answer) {
          score += pistaUsada && q.type === "type" ? 0.5 : 1;
          btn.style.background = "#228B22";
          btn.style.transform = "scale(1.1)";
        } else {
          btn.style.background = "#B22222";
          btn.style.transform = "scale(1.1)";
          // Marcar en verde la opción correcta
          Array.from(optionsDiv.querySelectorAll("button")).forEach((b) => {
            if (b.textContent === q.answer) {
              b.style.background = "#228B22";
              b.classList.remove("selected"); // Quitar borde azul de la correcta
            }
          });
        }
        document.getElementById("next-btn").style.display = "inline";
        Array.from(optionsDiv.querySelectorAll("button")).forEach((b) => (b.disabled = true));
        updateScore();
      };
      optionsDiv.appendChild(btn);
    });
    container.appendChild(optionsDiv);
    document.getElementById("next-btn").style.display = "none";
  }
}

function updateScore() {
  document.getElementById("score-container").textContent = `Puntuación: ${score} / ${questions.length}`;
}

function nextQuestion() {
  current++;
  if (current < questions.length) {
    renderQuestion();
  } else {
    document.getElementById(
      "quiz-container"
    ).innerHTML = `<h2>¡Quiz terminado!</h2><p>Puntuación final: ${score} / ${questions.length}</p>`;
    document.getElementById("next-btn").style.display = "none";
  }
  updateScore();
}

document.getElementById("next-btn").onclick = nextQuestion;

fetch("/api/generate-questions")
  .then((r) => r.json())
  .then((data) => {
    questions = data.questions || [];
    current = 0;
    score = 0;
    renderQuestion();
    updateScore();
  });

function getTypeColor(type) {
  switch (type.toUpperCase()) {
    case "NORMAL":
      return "#A8A77A";
    case "FIRE":
      return "#EE8130";
    case "WATER":
      return "#6390F0";
    case "ELECTRIC":
      return "#F7D02C";
    case "GRASS":
      return "#7AC74C";
    case "ICE":
      return "#96D9D6";
    case "FIGHTING":
      return "#C22E28";
    case "POISON":
      return "#A33EA1";
    case "GROUND":
      return "#E2BF65";
    case "FLYING":
      return "#A98FF3";
    case "PSYCHIC":
      return "#F95587";
    case "BUG":
      return "#A6B91A";
    case "ROCK":
      return "#B6A136";
    case "GHOST":
      return "#735797";
    case "DRAGON":
      return "#6F35FC";
    case "DARK":
      return "#705746";
    case "STEEL":
      return "#B7B7CE";
    case "FAIRY":
      return "#D685AD";
    default:
      return "#666";
  }
}
