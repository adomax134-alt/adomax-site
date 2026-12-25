document.addEventListener("DOMContentLoaded", () => {
  const appsGrid = document.getElementById("apps-grid");
  const searchInput = document.getElementById("app-search");
  const tabButtons = document.querySelectorAll(".tab-btn");

  let allApps = [];
  let activeFilter = "all";

  function renderApps() {
    if (!appsGrid) return;
    const query = (searchInput ? searchInput.value : "").trim().toLowerCase();

    const filtered = allApps.filter((app) => {
      const matchesCat = activeFilter === "all" || app.category === activeFilter;
      const matchesQuery =
        !query ||
        app.name.toLowerCase().includes(query) ||
        app.description.toLowerCase().includes(query) ||
        app.category_label.toLowerCase().includes(query);
      return matchesCat && matchesQuery;
    });

    if (filtered.length === 0) {
      appsGrid.innerHTML = '<div class="card">لا توجد تطبيقات مطابقة لبحثك حالياً.</div>';
      return;
    }

    appsGrid.innerHTML = "";
    filtered.forEach((app) => {
      const card = document.createElement("article");
      card.className = "card app-card";
      card.innerHTML = `
        <div>
          <div class="app-card-top">
            <span class="app-badge">${app.category_label}</span>
            <span class="app-meta">v${app.version} · ${app.size}</span>
          </div>
          <h3>${app.name}</h3>
          <p>${app.description}</p>
        </div>
        <div class="app-actions">
          <a href="${app.download_url}" download class="btn btn-primary btn-sm">${app.download_label}</a>
          ${
            app.secondary_url
              ? `<a href="${app.secondary_url}" class="btn btn-secondary btn-sm">${app.secondary_label}</a>`
              : ""
          }
        </div>
      `;
      appsGrid.appendChild(card);
    });
  }

  tabButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      tabButtons.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      activeFilter = btn.dataset.filter || "all";
      renderApps();
    });
  });

  if (searchInput) {
    searchInput.addEventListener("input", renderApps);
  }

  fetch("apps.json")
    .then((res) => res.json())
    .then((data) => {
      allApps = Array.isArray(data) ? data : [];
      renderApps();
    })
    .catch(() => {
      if (appsGrid) {
        appsGrid.innerHTML = '<div class="card">تعذر تحميل قائمة التطبيقات، يرجى تحديث الصفحة.</div>';
      }
    });
});
