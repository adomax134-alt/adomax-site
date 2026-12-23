document.addEventListener("DOMContentLoaded", () => {
  const checkboxes = document.querySelectorAll(".sim-check");
  const meterFill = document.getElementById("meter-fill");
  const meterScore = document.getElementById("meter-score");
  const copyBtn = document.getElementById("copy-cmd-btn");
  const buildCmd = document.getElementById("build-cmd");
  const toast = document.getElementById("copy-toast");
  const heroDownloadBtn = document.getElementById("hero-download-btn");
  const navDownloadBtn = document.getElementById("nav-download-btn");
  const downloadStatus = document.getElementById("download-status");

  let countdownSeconds = 0;

  function updateMeter() {
    if (!meterFill || !meterScore) return;
    const total = checkboxes.length;
    let active = 0;
    checkboxes.forEach((cb) => {
      if (cb.checked) active += 1;
    });
    const pct = total > 0 ? Math.round((active / total) * 100) : 0;
    meterFill.style.width = `${pct}%`;
    meterScore.textContent = `${pct}% جاهزية`;
  }

  checkboxes.forEach((cb) => cb.addEventListener("change", updateMeter));
  updateMeter();

  if (copyBtn && buildCmd && toast) {
    copyBtn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(buildCmd.textContent.trim());
        toast.textContent = "تم نسخ أمر التحويل بنجاح.";
      } catch {
        toast.textContent = "تعذر النسخ التلقائي — يمكنك تحديد الأمر ونسخه يدوياً.";
      }
      setTimeout(() => {
        toast.textContent = "";
      }, 3000);
    });
  }

  function injectAdSlot(elId, html) {
    const el = document.getElementById(elId);
    if (!el) return;
    if (!html || !html.trim()) {
      el.classList.add("hidden");
      return;
    }
    el.innerHTML = html;
    el.classList.remove("hidden");
  }

  async function hydrateFromServer() {
    if (window.location.hostname.endsWith("github.io")) return;
    try {
      const res = await fetch("/api/public-config");
      if (!res.ok) return;
      const data = await res.json();
      const cfg = data.config || {};
      const stats = data.stats || {};

      const titleEl = document.getElementById("hero-title");
      const subEl = document.getElementById("hero-subtitle");
      const verEl = document.getElementById("meta-version");
      const dlEl = document.getElementById("meta-downloads");

      if (titleEl && cfg.hero_title) titleEl.textContent = cfg.hero_title;
      if (subEl && cfg.hero_subtitle) subEl.textContent = cfg.hero_subtitle;
      if (verEl && cfg.version) verEl.textContent = cfg.version;
      if (dlEl && typeof stats.downloads_count === "number") {
        dlEl.textContent = String(stats.downloads_count);
      }

      if (heroDownloadBtn) {
        heroDownloadBtn.setAttribute("href", "/download");
        heroDownloadBtn.removeAttribute("download");
      }
      if (navDownloadBtn) {
        navDownloadBtn.setAttribute("href", "/download");
        navDownloadBtn.removeAttribute("download");
      }

      countdownSeconds = Number(cfg.countdown_seconds || 0);

      if (cfg.ads_enabled) {
        injectAdSlot("ad-slot-top", cfg.ad_top_html);
        injectAdSlot("ad-slot-middle", cfg.ad_middle_html);
        injectAdSlot("ad-slot-footer", cfg.ad_footer_html);
      }
    } catch {
      // Static fallback when opened without server.py
    }
  }

  function handleDownloadClick(e) {
    if (countdownSeconds <= 0) return;
    e.preventDefault();
    let remaining = countdownSeconds;
    if (downloadStatus) {
      downloadStatus.textContent = `جاري تجهيز رابط التحميل خلال ${remaining} ثوانٍ...`;
    }
    const timer = setInterval(() => {
      remaining -= 1;
      if (remaining > 0) {
        if (downloadStatus) {
          downloadStatus.textContent = `جاري تجهيز رابط التحميل خلال ${remaining} ثوانٍ...`;
        }
      } else {
        clearInterval(timer);
        if (downloadStatus) {
          downloadStatus.textContent = "بدأ التحميل الآن!";
        }
        window.location.href = "/download";
      }
    }, 1000);
  }

  if (heroDownloadBtn) heroDownloadBtn.addEventListener("click", handleDownloadClick);
  if (navDownloadBtn) navDownloadBtn.addEventListener("click", handleDownloadClick);

  hydrateFromServer();
});
