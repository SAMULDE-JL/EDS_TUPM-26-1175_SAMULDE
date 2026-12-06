document.addEventListener("DOMContentLoaded", () => {
  // Smooth staggered reveal for cards and panels
  const revealEls = document.querySelectorAll(".reveal-item");
  if ("IntersectionObserver" in window && revealEls.length > 0) {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry, idx) => {
          if (entry.isIntersecting) {
            setTimeout(() => {
              entry.target.classList.add("is-visible");
            }, Math.min(idx * 65, 320));
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08 }
    );
    revealEls.forEach((el) => observer.observe(el));
  } else {
    revealEls.forEach((el) => el.classList.add("is-visible"));
  }

  // Subtle button feedback on pipeline refresh
  const refreshForms = document.querySelectorAll("form[data-refresh-pipeline='true']");
  refreshForms.forEach((form) => {
    form.addEventListener("submit", () => {
      const btn = form.querySelector("button[type='submit']");
      if (btn) {
        btn.disabled = true;
        btn.dataset.originalText = btn.textContent;
        btn.textContent = "Running Pipeline...";
      }
    });
  });
});