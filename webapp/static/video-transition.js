// video-transition.js - Maneja la transición animada del video al abrir el quiz

document.addEventListener('DOMContentLoaded', function () {
    // Verificar si venimos de una transición
    const isTransitioning = sessionStorage.getItem('videoTransition');

    if (isTransitioning === 'true') {
        handleQuizPageLoad();
        sessionStorage.removeItem('videoTransition');
        return;
    }

    // Solo ejecutar en la página index
    const indexVideo = document.getElementById('index-video');
    if (!indexVideo) return;

    // Interceptar clics en los enlaces del quiz
    const quizLinks = document.querySelectorAll('a[href="/quiz.html"]');

    quizLinks.forEach(link => {
        link.addEventListener('click', function (e) {
            e.preventDefault();
            animateVideoExpansion();
        });
    });
});

function animateVideoExpansion() {
    const video = document.getElementById('index-video');
    const mainContent = document.querySelector('.main-content');

    // Guardar el tiempo actual del video para sincronizarlo en la siguiente página
    sessionStorage.setItem('videoTime', video.currentTime.toString());

    // Obtener posición y tamaño actual del video
    const rect = video.getBoundingClientRect();

    // Ocultar el video original inmediatamente
    video.style.opacity = '0';

    // Crear un clon del video para la animación
    const videoClone = video.cloneNode(true);
    videoClone.id = 'expanding-video';
    videoClone.style.position = 'fixed';
    videoClone.style.top = rect.top + 'px';
    videoClone.style.left = rect.left + 'px';
    videoClone.style.width = rect.width + 'px';
    videoClone.style.height = rect.height + 'px';
    videoClone.style.zIndex = '9999';
    videoClone.style.transition = 'all 0.9s cubic-bezier(0.25, 0.1, 0.25, 1)';
    videoClone.style.borderRadius = '1rem';
    videoClone.style.border = '2px solid #1e90ff';
    videoClone.style.boxShadow = '0 8px 30px rgba(0, 0, 0, 0.6)';
    videoClone.style.filter = 'brightness(1)';
    videoClone.style.objectFit = 'cover';
    videoClone.style.opacity = '1';

    document.body.appendChild(videoClone);

    // Sincronizar el tiempo del video clonado con el original
    setTimeout(() => {
        videoClone.currentTime = video.currentTime;
        videoClone.play().catch(() => {
            videoClone.play();
        });
    }, 10);

    // Fade out del contenido actual
    mainContent.style.transition = 'opacity 0.3s ease-out';
    mainContent.style.opacity = '0';

    // Marcar que estamos en transición
    sessionStorage.setItem('videoTransition', 'true');

    // Pequeño delay para asegurar que el navegador renderiza el estado inicial
    requestAnimationFrame(() => {
        requestAnimationFrame(() => {
            // Expandir el video a pantalla completa y oscurecerlo
            videoClone.style.top = '0';
            videoClone.style.left = '0';
            videoClone.style.width = '100vw';
            videoClone.style.height = '100vh';
            videoClone.style.borderRadius = '0';
            videoClone.style.border = 'none';
            videoClone.style.boxShadow = 'none';
            videoClone.style.filter = 'brightness(0.4) blur(2px)';

            // Navegar justo cuando termina la animación
            setTimeout(() => {
                window.location.href = '/quiz.html';
            }, 920);
        });
    });
}

function handleQuizPageLoad() {
    const videoBackground = document.querySelector('.quiz-video-background');
    const quizVideo = document.getElementById('quiz-background-video');
    const mainContent = document.querySelector('.main-content');

    if (videoBackground) {
        // El video de fondo aparece inmediatamente (sin animación)
        videoBackground.style.animation = 'none';
        videoBackground.style.opacity = '1';
    }

    // Sincronizar el tiempo del video
    if (quizVideo) {
        const savedTime = sessionStorage.getItem('videoTime');
        if (savedTime) {
            // Ajustar el tiempo considerando el tiempo de la animación (0.92s)
            const adjustedTime = parseFloat(savedTime) + 0.92;

            // Función para sincronizar el video
            const syncVideo = () => {
                quizVideo.currentTime = adjustedTime;
                // Asegurar que el video se reproduce
                quizVideo.play().catch(() => { });
                sessionStorage.removeItem('videoTime');
            };

            // Esperar a que el video esté listo
            if (quizVideo.readyState >= 2) {
                // Ya está cargado
                syncVideo();
            } else {
                // Esperar a que cargue
                quizVideo.addEventListener('loadedmetadata', syncVideo, { once: true });
                // También intentar cuando tenga suficientes datos
                quizVideo.addEventListener('canplay', syncVideo, { once: true });
            }
        }
    }

    if (mainContent) {
        // El contenido hace fade-in suave
        mainContent.style.opacity = '0';
        mainContent.style.transition = 'opacity 0.8s ease-in-out';

        // Delay más corto para que aparezca más rápido
        setTimeout(() => {
            mainContent.style.opacity = '1';
        }, 50);
    }
}
