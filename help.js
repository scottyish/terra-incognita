// How-to-use guide: opens on the first visit and from the "How to use" button.
const help = document.getElementById("help");
document.getElementById("help-open").addEventListener("click", () => help.showModal());
document.getElementById("help-close").addEventListener("click", () => help.close());
help.addEventListener("click", (e) => { if (e.target === help) help.close(); });
try {
  if (!localStorage.getItem("ti-help-seen")) { help.showModal(); localStorage.setItem("ti-help-seen", "1"); }
} catch { /* storage blocked: just don't auto-open */ }
