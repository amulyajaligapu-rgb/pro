document.addEventListener("DOMContentLoaded", () => {
  const passwordToggle = document.querySelector("[data-password-toggle]");
  if (passwordToggle) {
    passwordToggle.addEventListener("click", () => {
      const password = document.querySelector("#password");
      const visible = password.type === "password";
      password.type = visible ? "text" : "password";
      passwordToggle.textContent = visible ? "Hide" : "Show";
      passwordToggle.setAttribute("aria-label", visible ? "Hide password" : "Show password");
    });
  }

  document.querySelectorAll("[data-dismiss]").forEach((button) => {
    button.addEventListener("click", () => button.closest(".flash").remove());
  });

  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  });

  const menuToggle = document.querySelector("[data-menu-toggle]");
  const sidebar = document.querySelector("#sidebar");
  if (menuToggle && sidebar) {
    menuToggle.addEventListener("click", () => sidebar.classList.toggle("open"));
    document.addEventListener("click", (event) => {
      if (!sidebar.contains(event.target) && !menuToggle.contains(event.target)) {
        sidebar.classList.remove("open");
      }
    });
  }

  const clock = document.querySelector("[data-live-clock]");
  const dateLabel = document.querySelector("[data-live-date]");
  const updateClock = () => {
    const now = new Date();
    if (clock) clock.textContent = now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    if (dateLabel) dateLabel.textContent = now.toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" });
  };
  if (clock || dateLabel) {
    updateClock();
    window.setInterval(updateClock, 1000);
  }

  const leaveStart = document.querySelector("#leave-start");
  const leaveEnd = document.querySelector("#leave-end");
  if (leaveStart && leaveEnd) {
    leaveStart.addEventListener("change", () => {
      leaveEnd.min = leaveStart.value || leaveEnd.min;
      if (leaveEnd.value && leaveEnd.value < leaveStart.value) leaveEnd.value = leaveStart.value;
    });
  }
});
