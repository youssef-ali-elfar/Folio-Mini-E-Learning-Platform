const quizForm = document.getElementById("quiz-form");
const answered = document.getElementById("answered");
function updateAnswered() {
    answered.textContent = quizForm.querySelectorAll('input[type="radio"]:checked').length;
}
quizForm.addEventListener("change", updateAnswered);
window.addEventListener("pageshow", updateAnswered);
updateAnswered();
