/*
 * Fayllar holatini har 2 soniyada yangilab turish (polling).
 * Server: GET /hujjatlar/holat/ -> {documents: [...], models: {...}}
 * Hech bir fayl "navbatda"/"ishlanmoqda" bo'lmasa va modellar yuklanmayotgan
 * bo'lsa, so'rov yuborish to'xtatiladi.
 */
(function () {
  const POLL_MS = 2000;
  let timer = null;

  function hasPending() {
    return document.querySelector('.doc[data-pending="1"]') !== null;
  }

  function renderModelBanner(models) {
    const banner = document.getElementById("model-banner");
    const loading = Object.values(models).filter(m => m.status === "loading");
    const failed = Object.values(models).filter(m => m.status === "error");
    if (loading.length) {
      banner.textContent = "Modellar yuklanmoqda: " + loading.map(m => m.detail).join(", ") +
        ". Birinchi ishga tushirishda bu bir necha daqiqa davom etadi.";
      banner.hidden = false;
    } else if (failed.length) {
      banner.textContent = "Modelni yuklab bo'lmadi: " + failed.map(m => m.detail).join("; ");
      banner.hidden = false;
    } else {
      banner.hidden = true;
    }
    return loading.length > 0;
  }

  async function poll() {
    let data;
    try {
      const res = await fetch(window.STATUS_URL, { headers: { "Accept": "application/json" } });
      data = await res.json();
    } catch (e) {
      timer = setTimeout(poll, POLL_MS * 2); // tarmoq xatosi: biroz kutib qayta urinamiz
      return;
    }

    let becameReady = false;
    for (const d of data.documents) {
      const li = document.querySelector(`.doc[data-doc-id="${d.id}"]`);
      if (!li) continue;
      const wasPending = li.dataset.pending === "1";
      li.dataset.pending = d.pending ? "1" : "0";
      const badge = li.querySelector("[data-status]");
      badge.textContent = d.status_text;
      badge.className = "status status-" + d.status;
      const meta = [];
      if (d.page_count) meta.push(d.page_count + " sahifa");
      if (d.chunk_count) meta.push(d.chunk_count + " bo'lak");
      li.querySelector("[data-meta]").textContent = meta.join(" · ");
      if (wasPending && d.status === "ready") becameReady = true;
    }
    const modelsLoading = renderModelBanner(data.models || {});

    // Yangi fayl tayyor bo'lsa va foydalanuvchi hozir hech narsa yozmayotgan bo'lsa,
    // sahifani yangilaymiz: filtr ro'yxatida yangi hujjat paydo bo'ladi.
    if (becameReady && !hasPending() && document.activeElement?.name !== "q") {
      location.reload();
      return;
    }
    if (hasPending() || modelsLoading) timer = setTimeout(poll, POLL_MS);
  }

  // Sahifa ochilganda bir marta tekshiramiz (modellar holati uchun ham).
  poll();

  // Yuklash tugmasi: fayl yuborilayotganini ko'rsatish.
  const uploadForm = document.getElementById("upload-form");
  if (uploadForm) {
    uploadForm.addEventListener("submit", () => {
      const btn = uploadForm.querySelector("button");
      btn.disabled = true;
      btn.textContent = "Yuklanmoqda…";
    });
  }
})();
