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
  // Image
  if (q.pokemon.image_file) {
    const img = document.createElement("img");
    img.src = `/images/${q.pokemon.image_file}`;
    img.alt = q.pokemon.name;
    img.style.maxWidth = "200px";
    container.appendChild(img);
  }
  // Question
  const qtext = document.createElement("h2");
  qtext.textContent = q.question;
  container.appendChild(qtext);
  // Options
  q.options.forEach((opt) => {
    const btn = document.createElement("button");
    btn.textContent = opt;
    btn.onclick = () => {
      if (btn.disabled) return;
      btn.disabled = true;
      if (opt === q.answer) {
        score += pistaUsada && q.type === "type" ? 0.5 : 1;
        btn.style.background = "#8f8";
      } else {
        btn.style.background = "#f88";
      }
      document.getElementById("next-btn").style.display = "inline";
      Array.from(container.querySelectorAll("button")).forEach((b) => (b.disabled = true));
      updateScore();
    };
    container.appendChild(btn);
  });
  // Pista para tipo
  if (q.type === "type") {
    const pistaBtn = document.createElement("button");
    pistaBtn.textContent = "Pedir pista (ver tipos del Pokémon)";
    pistaBtn.onclick = () => {
      pistaUsada = true;
      pistaBtn.disabled = true;
      const tipos = q.pokemon.types ? q.pokemon.types.join(", ") : "Desconocido";
      const pistaDiv = document.createElement("div");
      pistaDiv.textContent = `Tipos del Pokémon: ${tipos}`;
      container.appendChild(pistaDiv);
    };
    container.appendChild(pistaBtn);
  }
  document.getElementById("next-btn").style.display = "none";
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
