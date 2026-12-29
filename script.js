document.addEventListener("DOMContentLoaded", () => {
  const appsGrid = document.getElementById("apps-grid");
  const searchInput = document.getElementById("app-search");
  const emptyMessage = document.getElementById("apps-empty");
  const tabButtons = document.querySelectorAll(".tab-btn");

  if (!appsGrid) return;

  const cards = Array.prototype.slice.call(appsGrid.querySelectorAll(".app-card"));
  let activeFilter = "all";

  function searchText(card) {
    if (card.dataset.search) return card.dataset.search.toLowerCase();
    return (card.textContent || "").toLowerCase();
  }

  function applyFilter() {
    const query = (searchInput ? searchInput.value : "").trim().toLowerCase();
    let visible = 0;

    cards.forEach((card) => {
      const matchesCategory = activeFilter === "all" || card.dataset.category === activeFilter;
      const matchesQuery = !query || searchText(card).indexOf(query) !== -1;
      const show = matchesCategory && matchesQuery;
      card.hidden = !show;
      if (show) visible += 1;
    });

    if (emptyMessage) emptyMessage.hidden = visible !== 0;
  }

  tabButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      tabButtons.forEach((b) => {
        b.classList.remove("active");
        b.setAttribute("aria-selected", "false");
      });
      btn.classList.add("active");
      btn.setAttribute("aria-selected", "true");
      activeFilter = btn.dataset.filter || "all";
      applyFilter();
    });
  });

  if (searchInput) {
    searchInput.addEventListener("input", applyFilter);
    searchInput.addEventListener("search", applyFilter);
  }

  applyFilter();
});
