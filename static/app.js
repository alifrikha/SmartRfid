/* Smart Intake Admin — dashboard interactions & agent-event polling */
(() => {
  "use strict";

  const LOG_TONES = {
    unclear_piece: "warning", missing_info: "info", product_added: "success",
    ready: "ready", product_deleted: "danger", stock_incremented: "success",
    duplicate_sku: "warning", system_seed: "info"
  };
  const LOG_LABELS = {
    unclear_piece: "Pièce floue", missing_info: "Informations requises",
    product_added: "Produit ajouté", ready: "Système prêt",
    product_deleted: "Produit supprimé", stock_incremented: "Stock mis à jour",
    duplicate_sku: "Référence dupliquée", system_seed: "Initialisation"
  };
  const STATUS_TONES = { "En stock": "success", "Stock faible": "warning", "En réappro": "info", "Test": "ready" };
  const TITLES = { general: "Partie générale", produits: "Liste de produits", historique: "Historique", test: "Test & simulation" };
  const GLYPHS = { warning: "!", info: "i", success: "✓", ready: "•" };

  const $ = (selector) => document.querySelector(selector);
  const $$ = (selector) => Array.from(document.querySelectorAll(selector));

  let activeTab = "general";
  let currentState = null;
  let lastLocalUpdateAt = 0;

  /* ------------------------------ helpers ------------------------------ */
  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;").replaceAll("'", "&#39;");
  }

  async function api(url, options = {}) {
    const config = { ...options };
    if (config.body && typeof config.body !== "string") {
      config.body = JSON.stringify(config.body);
    }
    config.headers = { "Content-Type": "application/json", ...(config.headers || {}) };
    const response = await fetch(url, config);
    let data = {};
    try { data = await response.json(); } catch (_) { /* empty response */ }
    if (!response.ok) {
      const detail = data.detail || `Erreur HTTP ${response.status}`;
      const error = new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
      error.status = response.status;
      error.data = data;
      throw error;
    }
    return data;
  }

  function toast(message, tone = "ready") {
    const root = $("#toastRoot");
    const el = document.createElement("div");
    el.className = `toast tone-${tone}`;
    el.textContent = message;
    root.appendChild(el);
    setTimeout(() => el.remove(), 4200);
  }

  function showApiResponse(data) {
    $("#apiResponse").textContent = JSON.stringify(data, null, 2);
  }

  /* --------------------------- notification banner ---------------------- */
  function updateBanner(state, flash = true) {
    if (!state) return;
    currentState = state;
    const banner = $("#notificationBanner");
    banner.className = `notification-banner tone-${state.tone || "ready"}`;
    if (flash) {
      banner.classList.add("is-flash");
      setTimeout(() => banner.classList.remove("is-flash"), 600);
    }
    $("#notificationGlyph").textContent = GLYPHS[state.tone] || "•";
    $("#notificationTitle").textContent = state.message;
    $("#notificationDetail").textContent = state.detail || "";
    $("#stateBadge").textContent = state.badge;
    $("#stateTime").textContent = state.updated_at || "";
    $("#kpiStateText").textContent = state.badge;
    $("#kpiStateMessage").textContent = state.message;
    $("#kpiStateCard").className = `kpi-card kpi-card-state tone-${state.tone || "ready"}`;
  }

  function applyAgentState(state, options = {}) {
    lastLocalUpdateAt = Date.now();
    updateBanner(state, options.flash !== false);
    showApiResponse(state);
    if (options.toast) toast(options.toast, state.tone);
    refreshKpis();
    loadLogs();
  }

  async function refreshKpis() {
    try {
      const k = await api("/api/kpis");
      $("#kpiProducts").textContent = k.total_products;
      $("#kpiQuantity").textContent = k.total_quantity;
      $("#kpiRecent").textContent = k.recent_count;
      $("#navProductCount").textContent = k.total_products;
      $("#lastEventTime").textContent = k.last_event_at;
      if (!currentState || currentState.badge !== k.state_badge) {
        $("#kpiStateText").textContent = k.state_badge;
        $("#kpiStateMessage").textContent = k.state_message;
      }
    } catch (_) { /* polling should stay silent */ }
  }

  /* ------------------------------- products ----------------------------- */
  function productRow(product) {
    const tone = STATUS_TONES[product.status] || "ready";
    return `<tr>
      <td><div class="cell-main">${escapeHtml(product.name)}</div><div class="cell-sub">${escapeHtml(product.sku_or_rfid)}</div></td>
      <td>${escapeHtml(product.category)}</td>
      <td><span class="qty-pill">${escapeHtml(product.quantity)}</span></td>
      <td>${Number(product.price).toFixed(2)} €</td>
      <td><span class="tag tag-${tone}">${escapeHtml(product.status)}</span></td>
      <td class="col-actions">
        <button class="icon-btn" type="button" data-action="increment" data-id="${product.id}" title="Ajouter 1 unité" aria-label="Ajouter 1 unité">+1</button>
        <button class="icon-btn icon-btn-danger" type="button" data-action="delete" data-id="${product.id}" title="Supprimer" aria-label="Supprimer">✕</button>
      </td>
    </tr>`;
  }

  function renderRecent(products) {
    const items = products.slice(0, 5);
    $("#recentList").innerHTML = items.map((p) => `<div class="recent-row">
      <div class="recent-thumb">${escapeHtml(String(p.name).slice(0, 2).toUpperCase())}</div>
      <div class="recent-info"><strong>${escapeHtml(p.name)}</strong><span>${escapeHtml(p.sku_or_rfid)} · ${escapeHtml(p.category)}</span></div>
      <div class="recent-qty">${escapeHtml(p.quantity)} u.</div>
    </div>`).join("") || '<div class="recent-info">Aucun produit enregistré.</div>';
  }

  async function loadProducts() {
    const q = $("#productSearch").value.trim();
    try {
      const data = await api(`/api/products?q=${encodeURIComponent(q)}`);
      $("#productsTableBody").innerHTML = data.products.length
        ? data.products.map(productRow).join("")
        : '<tr class="empty-row"><td colspan="6">Aucun produit ne correspond à cette recherche.</td></tr>';
      $("#productsCount").textContent = `${data.count} produit(s) affiché(s).`;
      if (!q) renderRecent(data.products);
    } catch (err) {
      toast(err.message, "danger");
    }
  }

  /* ------------------------------- history ------------------------------ */
  function logItem(log) {
    const tone = LOG_TONES[log.event_type] || "ready";
    const label = LOG_LABELS[log.event_type] || log.event_type;
    return `<div class="log-item">
      <div class="log-dot log-dot-${tone}"></div>
      <div class="log-body">
        <div class="log-top"><strong>${escapeHtml(label)}</strong><time>${escapeHtml(log.created_at)}</time></div>
        <div class="log-message">${escapeHtml(log.message)}</div>
        ${log.product_name ? `<div class="log-product">Produit : ${escapeHtml(log.product_name)}</div>` : ""}
      </div>
    </div>`;
  }

  async function loadLogs() {
    try {
      const data = await api("/api/logs?limit=30");
      $("#historyTimeline").innerHTML = data.logs.map(logItem).join("")
        || '<div class="log-item"><div class="log-body">Aucun événement pour le moment.</div></div>';
      $("#logsCount").textContent = String(data.logs.length);
    } catch (_) { /* silent */ }
  }

  /* --------------------------------- tabs ------------------------------- */
  function switchTab(tab) {
    if (!TITLES[tab]) return;
    activeTab = tab;
    $$("[data-tab]").forEach((el) => el.classList.toggle("is-active", el.classList.contains("nav-btn") && el.dataset.tab === tab));
    $$(".section").forEach((section) => { section.hidden = section.dataset.section !== tab; });
    $("#currentSectionTitle").textContent = TITLES[tab];
    if (window.location.hash !== `#${tab}`) history.replaceState(null, "", `#${tab}`);
  }

  $$("[data-tab]").forEach((el) => el.addEventListener("click", () => switchTab(el.dataset.tab)));

  /* ------------------------------- product form ------------------------- */
  function clearInvalid() {
    $$(".field").forEach((field) => field.classList.remove("is-invalid"));
  }

  function markInvalid(fields) {
    const map = { name: "#fieldName", sku_or_rfid: "#fieldSku", quantity: "#fieldQuantity", price: "#fieldPrice", "quantity/price": "#fieldQuantity" };
    (fields || []).forEach((field) => {
      const input = $(map[field]);
      if (input) input.closest(".field").classList.add("is-invalid");
    });
  }

  $("#productForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    clearInvalid();
    const form = event.currentTarget;
    const payload = {
      name: $("#fieldName").value.trim(),
      sku_or_rfid: $("#fieldSku").value.trim(),
      category: $("#fieldCategory").value.trim() || "Non classé",
      quantity: Number($("#fieldQuantity").value),
      price: Number($("#fieldPrice").value),
      status: $("#fieldStatus").value
    };
    try {
      const data = await api("/api/products", { method: "POST", body: payload });
      form.reset();
      $("#fieldQuantity").value = "1";
      $("#fieldPrice").value = "0.00";
      applyAgentState(data.state, { toast: "Produit enregistré avec succès." });
      await loadProducts();
    } catch (err) {
      if (err.data && err.data.code === "missing_info" && err.data.state) {
        applyAgentState(err.data.state, { toast: "Complétez les champs manquants." });
        markInvalid(err.data.missing_fields);
      } else {
        toast(err.message, "danger");
      }
    }
  });

  $("#partialDataBtn").addEventListener("click", async () => {
    clearInvalid();
    $("#fieldSku").value = "";
    $("#fieldCategory").value = "";
    markInvalid(["sku_or_rfid"]);
    $("#fieldSku").focus();
    try {
      const data = await api("/api/agent-event", {
        method: "POST",
        body: { event_type: "missing_info", detail: "Champs SKU / RFID et catégorie absents : complétez le formulaire." }
      });
      applyAgentState(data.state, { toast: "Données partielles signalées à l'administrateur." });
    } catch (err) { toast(err.message, "danger"); }
  });

  $("#resetFormBtn").addEventListener("click", () => { clearInvalid(); setTimeout(() => { $("#fieldQuantity").value = "1"; $("#fieldPrice").value = "0.00"; }, 0); });
  $("#toggleFormBtn").addEventListener("click", () => {
    const card = $("#addFormCard");
    const hidden = $("#productForm").hidden;
    $("#productForm").hidden = !hidden;
    card.querySelector(".panel-head p").textContent = hidden
      ? "L'enregistrement déclenche la notification « Success : Produit ajouté »."
      : "Formulaire masqué — cliquez sur Afficher pour le rouvrir.";
    $("#toggleFormBtn").textContent = hidden ? "Masquer" : "Afficher";
  });

  let searchTimer = null;
  $("#productSearch").addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(loadProducts, 180);
  });

  /* ------------------------- table row actions -------------------------- */
  $("#productsTableBody").addEventListener("click", async (event) => {
    const button = event.target.closest("button[data-action]");
    if (!button) return;
    const id = Number(button.dataset.id);
    if (button.dataset.action === "increment") {
      try {
        const data = await api(`/api/products/${id}/increment`, { method: "POST", body: { amount: 1 } });
        toast(`Stock mis à jour : ${data.product.name}`, "success");
        await loadProducts(); await refreshKpis(); await loadLogs();
      } catch (err) { toast(err.message, "danger"); }
    }
    if (button.dataset.action === "delete") {
      if (!window.confirm("Supprimer définitivement ce produit de l'inventaire ?")) return;
      try {
        const data = await api(`/api/products/${id}`, { method: "DELETE" });
        toast(`Produit supprimé : ${data.deleted.name}`, "ready");
        await loadProducts(); await refreshKpis(); await loadLogs();
      } catch (err) { toast(err.message, "danger"); }
    }
  });

  /* --------------------------- test simulations ------------------------- */
  $$("[data-test-event]").forEach((button) => button.addEventListener("click", async () => {
    const type = button.dataset.testEvent;
    button.disabled = true;
    try {
      if (type === "product_added") {
        const sample = {
          name: "Étiquette RFID de test",
          sku_or_rfid: `RFID-TEST-${Date.now()}`,
          category: "RFID / Test",
          quantity: 1,
          price: 12.50,
          status: "Test"
        };
        const data = await api("/api/products", { method: "POST", body: sample });
        applyAgentState(data.state, { toast: "Produit d'exemple ajouté à la base." });
        await loadProducts();
        showApiResponse({ received: "product_added", state: data.state, product: data.product });
      } else {
        const data = await api("/api/agent-event", { method: "POST", body: { event_type: type } });
        applyAgentState(data.state, { toast: `Événement « ${type} » simulé.` });
        showApiResponse(data);
      }
    } catch (err) {
      toast(err.message, "danger");
      showApiResponse({ error: err.message });
    } finally { button.disabled = false; }
  }));

  $("#refreshLogsBtn").addEventListener("click", async () => {
    await loadLogs();
    toast("Historique actualisé.", "ready");
  });

  /* ------------------------------ API sample ---------------------------- */
  function updateCurlExample() {
    $("#curlExample").textContent = `curl -X POST ${window.location.origin}/api/agent-event -H "Content-Type: application/json" -d '{"event_type":"unclear_piece","product_name":"Pièce #42"}'`;
  }
  $("#copyCurl").addEventListener("click", async () => {
    const text = $("#curlExample").textContent;
    try {
      await navigator.clipboard.writeText(text);
      toast("Commande copiée.", "success");
    } catch (_) {
      const range = document.createRange();
      range.selectNodeContents($("#curlExample"));
      const selection = window.getSelection();
      selection.removeAllRanges(); selection.addRange(range);
      toast("Sélectionnez et copiez la commande.", "info");
    }
  });

  /* ---------------------- background state synchronisation ------------- */
  async function pollState() {
    try {
      const state = await api("/api/state");
      const signature = `${state.updated_at}|${state.badge}|${state.message}`;
      const currentSignature = currentState ? `${currentState.updated_at}|${currentState.badge}|${currentState.message}` : "";
      if (signature !== currentSignature) {
        updateBanner(state, true);
        refreshKpis();
        loadLogs();
        if (Date.now() - lastLocalUpdateAt > 2500) {
          toast(`Événement agent reçu : ${state.badge}`, state.tone);
        }
      }
    } catch (_) { /* offline: keep last known state */ }
  }

  /* --------------------------------- init ------------------------------ */
  async function init() {
    updateCurlExample();
    const hash = window.location.hash.replace("#", "");
    switchTab(TITLES[hash] ? hash : "general");
    try {
      const [state, kpis] = await Promise.all([api("/api/state"), api("/api/kpis")]);
      updateBanner(state, false);
      $("#kpiProducts").textContent = kpis.total_products;
      $("#kpiQuantity").textContent = kpis.total_quantity;
      $("#kpiRecent").textContent = kpis.recent_count;
      $("#navProductCount").textContent = kpis.total_products;
      $("#lastEventTime").textContent = kpis.last_event_at;
    } catch (err) { toast(err.message, "danger"); }
    await Promise.all([loadProducts(), loadLogs()]);
    setInterval(pollState, 4000);
  }

  init();
})();
