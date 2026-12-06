(() => {
  const app = document.getElementById("app");
  const cfg = window.SPICETABLE_CONFIG || {};
  const guestMatch = window.location.pathname.match(/^\/menu\/([^/]+)\/([^/]+)\/?$/);
  const state = {
    route: "overview",
    businesses: [],
    business: null,
    data: null,
    guest: null,
    guestMenu: null,
    cart: {},
    category: "All",
    refreshBusy: false,
    report: null,
    reportPeriod: "month",
    reportMonth: "",
    ownerFormDirty: false,
  };

  const icons = {
    overview: '<path d="M3 3h8v8H3zM13 3h8v5h-8zM13 10h8v11h-8zM3 13h8v8H3z"/>',
    orders: '<path d="M5 4h14v17H5zM8 8h8M8 12h8M8 16h5"/><path d="M8 2v4M16 2v4"/>',
    kitchen: '<path d="M4 10h16l-1.4 10H5.4L4 10Z"/><path d="M8 7c-1-1-.5-2 .2-3M12 7c-1-1-.5-2 .2-3M16 7c-1-1-.5-2 .2-3"/>',
    menu: '<path d="M4 5h16M4 12h16M4 19h16"/><circle cx="7" cy="5" r="1"/><circle cx="7" cy="12" r="1"/><circle cx="7" cy="19" r="1"/>',
    tables: '<path d="M4 9V5h16v4M3 10h18v3H3zM5 13v7M19 13v7M8 10V7M16 10V7"/>',
    settings: '<path d="M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z"/><path d="m19.4 15 .1.1 1.2.9-1.4 2.4-1.4-.6-.2.1a8 8 0 0 1-1.5.9l-.3.1-.2 1.5h-2.8l-.2-1.5-.3-.1a8 8 0 0 1-1.5-.9l-.2-.1-1.4.6-1.4-2.4 1.2-.9.1-.2a7 7 0 0 1 0-1.8l-.1-.2-1.2-.9 1.4-2.4 1.4.6.2-.1a8 8 0 0 1 1.5-.9l.3-.1.2-1.5h2.8l.2 1.5.3.1a8 8 0 0 1 1.5.9l.2.1 1.4-.6 1.4 2.4-1.2.9-.1.2a7 7 0 0 1 0 1.8Z"/>',
    arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    bag: '<path d="M5 8h14l1 13H4L5 8Z"/><path d="M9 9V6a3 3 0 0 1 6 0v3"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    bell: '<path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9ZM10 21h4"/>',
    wifi: '<path d="M5 9a11 11 0 0 1 14 0M8 12a6.5 6.5 0 0 1 8 0M11 15a2 2 0 0 1 2 0M12 19h.01"/>',
    check: '<path d="m5 12 4 4L19 6"/>',
    qr: '<path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h3v3h-3zM20 14v2M17 20h4M20 18v3"/>',
    leaf: '<path d="M20 4c-7 0-13 2-15 8-1 4 2 7 6 6 6-2 9-8 9-14Z"/><path d="M4 21c3-5 7-8 12-11"/>',
    spark: '<path d="m12 3 1.6 5.4L19 10l-5.4 1.6L12 17l-1.6-5.4L5 10l5.4-1.6L12 3ZM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16Z"/>',
    receipt: '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2V3Z"/><path d="M9 8h6M9 12h6M9 16h3"/>',
    eye: '<path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12Z"/><circle cx="12" cy="12" r="2.5"/>',
    copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/>',
    logout: '<path d="M10 17l5-5-5-5M15 12H3M21 4v16"/>',
  };

  const icon = (name, size = 18) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name] || icons.spark}</svg>`;
  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
  const money = (value) => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", minimumFractionDigits: 0, maximumFractionDigits: 2 }).format(Number(value || 0));
  const timestamp = (value) => value ? new Date(value).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }) : "—";
  const ago = (value) => {
    const seconds = Math.max(0, Math.floor((Date.now() - new Date(value).getTime()) / 1000));
    if (seconds < 60) return "Just now";
    if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
    return `${Math.floor(seconds / 3600)} hr ago`;
  };
  const titleCase = (value) => String(value || "").replaceAll("_", " ").replace(/\b\w/g, (ch) => ch.toUpperCase());
  const statusClass = (value) => `status-${String(value || "").toLowerCase()}`;
  const todayServiceLabel = () => `${new Intl.DateTimeFormat("en-IN", { weekday: "long", day: "numeric", month: "long", year: "numeric" }).format(new Date()).toLocaleUpperCase("en-IN")} · TODAY'S SERVICE`;
  const timeOfDayGreeting = () => {
    const hour = new Date().getHours();
    if (hour >= 5 && hour < 12) return "Good morning";
    if (hour >= 12 && hour < 17) return "Good afternoon";
    return "Good evening";
  };

  async function api(path, options = {}) {
    const isFormData = options.body instanceof FormData;
    const response = await fetch(path, {
      method: options.method || "GET",
      headers: { ...(isFormData ? {} : { "Content-Type": "application/json" }), ...(options.headers || {}) },
      body: options.body === undefined ? undefined : isFormData ? options.body : JSON.stringify(options.body),
      credentials: "same-origin",
    });
    const contentType = response.headers.get("content-type") || "";
    const body = contentType.includes("application/json") ? await response.json() : null;
    if (!response.ok) throw new Error(body?.error || `Request failed (${response.status})`);
    return body;
  }

  function toast(message, kind = "success") {
    document.querySelectorAll(".toast").forEach((node) => node.remove());
    const node = document.createElement("div");
    node.className = `toast toast-${kind}`;
    node.innerHTML = `${icon(kind === "error" ? "bell" : "check", 16)}<span>${esc(message)}</span>`;
    document.body.appendChild(node);
    window.setTimeout(() => node.remove(), 3200);
  }

  function brandMark() {
    return `<span class="brand-mark" aria-hidden="true"><svg viewBox="0 0 40 40" fill="none"><path d="M20 30V14m0 8C12 22 8 17 8 10c7 0 12 4 12 12Zm0-6c0-8 4-12 12-13 0 8-4 13-12 13Zm0 15c-5 0-8-3-9-7 5 0 8 3 9 7Zm0-1c1-5 4-8 9-8-1 5-4 8-9 8Z" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg></span>`;
  }

  function logo() {
    return `<div class="brand-lockup">${brandMark()}<span>Spice<span class="brand-light">Table</span></span></div>`;
  }

  async function boot() {
    app.addEventListener("click", handleClick);
    app.addEventListener("submit", handleSubmit);
    app.addEventListener("change", handleChange);
    app.addEventListener("input", handleInput);
    if (guestMatch || (cfg.tenantSlug && cfg.tableCode)) {
      const slug = guestMatch?.[1] || cfg.tenantSlug;
      const tableCode = guestMatch?.[2] || cfg.tableCode;
      await loadGuest(slug, tableCode);
      return;
    }
    await loadBusinesses();
    if (state.businesses.length) {
      const saved = localStorage.getItem("spicetable-business");
      const selected = state.businesses.find((business) => business.slug === saved) || state.businesses[0];
      await selectBusiness(selected.slug, false);
    } else {
      renderEmptyOwner();
    }
    window.setInterval(ownerRefresh, 8000);
  }

  async function loadBusinesses() {
    const data = await api("/api/tenants/");
    state.businesses = data.businesses || [];
  }

  async function selectBusiness(slug, announce = true) {
    state.business = state.businesses.find((business) => business.slug === slug) || null;
    if (!state.business) return;
    state.report = null;
    localStorage.setItem("spicetable-business", state.business.slug);
    await loadOwnerData(announce);
  }

  async function loadOwnerData(announce = false) {
    if (!state.business) return;
    try {
      state.data = await api(`/api/state/${encodeURIComponent(state.business.slug)}/`);
      state.business = state.data.business;
      const saved = state.businesses.find((entry) => entry.slug === state.business.slug);
      if (saved) Object.assign(saved, { name: state.business.name, location: state.business.location });
      if (state.route === "reports") await loadReports();
      renderOwner();
      if (announce) toast(`Switched to ${state.business.name}`);
    } catch (error) {
      renderError(error.message, "Could not load this business workspace.");
    }
  }

  function ownerHasUnsavedFormChanges() {
    return [...app.querySelectorAll("form")].some((form) => [...form.elements].some((field) => {
      if (!field.name || field.type === "hidden" || field.type === "submit" || field.type === "button") return false;
      if (field.type === "checkbox" || field.type === "radio") return field.checked !== field.defaultChecked;
      return field.value !== field.defaultValue;
    }));
  }

  async function ownerRefresh() {
    if (state.business && !state.refreshBusy && !state.ownerFormDirty && !ownerHasUnsavedFormChanges() && !document.querySelector(".modal-backdrop") && !app.classList.contains("guest-mode")) {
      state.refreshBusy = true;
      try {
        const previousOrders = state.data?.orders || [];
        const nextData = await api(`/api/state/${encodeURIComponent(state.business.slug)}/`);
        notifyOwnerPayments(previousOrders, nextData.orders || []);
        state.data = nextData;
        state.business = state.data.business;
        if (state.route === "reports") await loadReports();
        if (!state.ownerFormDirty && !ownerHasUnsavedFormChanges() && !document.querySelector(".modal-backdrop")) renderOwner();
      } catch (_) {
        // A temporary refresh failure should not replace the working screen.
      } finally {
        state.refreshBusy = false;
      }
    }
  }

  function notifyOwnerPayments(previousOrders, nextOrders) {
    const previous = new Map(previousOrders.map((order) => [order.id, order.payment_status]));
    const updates = [];
    nextOrders.forEach((order) => {
      const oldStatus = previous.get(order.id);
      if (order.payment_status === "reported" && oldStatus !== "reported" && oldStatus !== "paid") {
        updates.push(`Payment reported at ${order.table_code} · verify ${order.number}`);
      } else if (order.payment_status === "paid" && oldStatus !== "paid") {
        updates.push(`Payment confirmed at ${order.table_code} · ${order.number}`);
      }
    });
    if (updates.length) toast(updates.slice(0, 2).join(" · "));
  }

  function emptyBusinessForm() {
    return `<div class="onboard-card">
      <span class="eyebrow">A good place to begin</span>
      <h1>Bring your service into one view.</h1>
      <p>Create a demo business workspace to try table menus, orders and kitchen flow.</p>
      <form id="business-form" class="form-grid">
        <label>Name your Business<input name="name" required placeholder="e.g. The Green Table"></label>
        <label>Location<input name="location" placeholder="Neighbourhood · City"></label>
        <label>Sample GST rate (%)<input name="gst_rate" type="number" min="0" max="30" step="0.01" value="5"></label>
        <label>Average preparation (min)<input name="prep_minutes" type="number" min="5" max="120" value="18"></label>
        <button class="button button-primary" type="submit">Create demo workspace ${icon("arrow", 17)}</button>
      </form>
      <p class="form-note">Demo data stays in this local preview. This prototype does not include owner sign-in or production persistence.</p>
    </div>`;
  }

  function renderEmptyOwner() {
    app.className = "owner-mode owner-onboarding";
    app.innerHTML = `<header class="onboard-header">${logo()}<span class="demo-pill">Interactive demo</span></header><main class="onboard-layout"><div class="onboard-illustration"><div class="sun-disc"></div><div class="onboard-table"><span class="dish-ring"></span><span class="leaf-stem"></span></div><p>For the table<br><strong>and the people<br>behind it.</strong></p></div>${emptyBusinessForm()}</main>`;
  }

  const navItems = [
    ["overview", "Overview", "overview"], ["orders", "Live orders", "orders"],
    ["kitchen", "Kitchen screen", "kitchen"], ["menu", "Menu", "menu"],
    ["tables", "Tables", "tables"], ["reports", "Reports", "reports"], ["settings", "Business settings", "settings"],
  ];

  function renderOwner() {
    if (!state.data || !state.business) return;
    app.className = "owner-mode";
    const pageTitle = { overview: "The service desk", orders: "Orders in motion", kitchen: "Kitchen screen", menu: "Menu studio", tables: "Tables", reports: "Reports", settings: "Business settings" }[state.route] || "The service desk";
    app.innerHTML = `
      <aside class="sidebar">
        <div class="sidebar-brand">${logo()}<span class="sidebar-caption">SERVICE DESK</span></div>
        <div class="sidebar-business"><span class="business-avatar">${esc(initials(state.business.name))}</span><div><strong>${esc(state.business.name)}</strong><small>${esc(state.business.location || "Restaurant workspace")}</small></div><span class="live-dot" title="Live workspace"></span></div>
        <nav class="side-nav" aria-label="Workspace navigation">${navItems.map(([route, label, iconName]) => `<button class="nav-item ${state.route === route ? "is-active" : ""}" data-action="navigate" data-route="${route}">${icon(iconName, 18)}<span>${label}</span>${route === "orders" && state.data.summary.active_orders ? `<b class="nav-count">${state.data.summary.active_orders}</b>` : ""}${route === "overview" && state.data.summary.open_calls ? `<i class="nav-alert"></i>` : ""}</button>`).join("")}</nav>
        <div class="sidebar-bottom"><div class="sync-note"><span class="sync-glyph">↗</span><div><strong>Service is live</strong><small>Refreshes every few seconds</small></div></div><div class="sidebar-footer">Built around the table <span>v0.1 demo</span></div></div>
      </aside>
      <main class="main-panel">
        <header class="topbar"><div class="mobile-brand">${logo()}</div><div class="breadcrumb">Workspace <span>/</span> <strong>${pageTitle}</strong></div>
          <div class="topbar-actions"><span class="top-separator"></span><span class="service-indicator"><i></i> Taking orders</span><button class="button button-small button-outline" data-action="open-guest" title="Open the customer menu at table T01">${icon("eye", 16)}<span>Guest preview</span></button></div>
        </header>
        <div class="workspace-content">${renderPage()}</div>
        <footer class="workspace-footer"><span>SpiceTable <span class="footer-dot">·</span> A demo of calm restaurant operations</span><span><span class="footer-green-dot"></span> Data refresh is on</span></footer>
      </main>
      <div id="overlay-root"></div>`;
  }

  function initials(name) {
    return String(name || "S").split(/[&\s]+/).filter(Boolean).slice(0, 2).map((word) => word[0].toUpperCase()).join("");
  }

  function renderPage() {
    switch (state.route) {
      case "orders": return renderOrders();
      case "kitchen": return renderKitchen();
      case "menu": return renderMenu();
      case "tables": return renderTables();
      case "reports": return renderReports();
      case "settings": return renderSettings();
      default: return renderOverview();
    }
  }

  function pageHeading(eyebrow, heading, subline, action = "") {
    return `<div class="page-heading"><div><span class="eyebrow">${eyebrow}</span><h1>${heading}</h1><p>${subline}</p></div>${action ? `<div class="heading-action">${action}</div>` : ""}</div>`;
  }

  function renderReports() {
    const report = state.report;
    if (!report) return `${pageHeading("OWNER REPORTS", "A clearer view of the business.", "Weekly and monthly sales use confirmed paid orders only.")}<div class="surface report-loading">${esc(state.reportError || "Loading report data…")}</div>`;
    const monthSelector = state.reportPeriod === "month" ? `<label class="report-month-select">Month<select id="report-month">${report.monthly_sales.map((row) => `<option value="${esc(row.month)}" ${row.month === report.month ? "selected" : ""}>${esc(row.label)}</option>`).join("")}</select></label>` : "";
    const maxSales = Math.max(1, ...report.monthly_sales.map((row) => row.sales));
    const salesChange = report.sales_change_percent === null ? "No previous-period sales" : `${report.sales_change_percent > 0 ? "+" : ""}${report.sales_change_percent.toFixed(1)}% vs previous period`;
    const trend = report.sales_direction === "increased" ? "report-up" : report.sales_direction === "decreased" ? "report-down" : "";
    const rank = (item) => item ? `${esc(item.name)} <small>${item.quantity} sold</small>` : "No paid orders in this period";
    const expenses = report.expenses.length ? report.expenses.map((row) => `<div class="report-list-row"><div><strong>${esc(row.description)}</strong><small>${esc(row.category)} · ${esc(row.incurred_on)}</small></div><strong>${money(row.amount)} <button class="icon-button report-delete" aria-label="Delete expense" title="Delete expense" data-action="delete-expense" data-id="${row.id}">×</button></strong></div>`).join("") : `<p class="report-empty">No expenses recorded in this period yet.</p>`;
    const staff = report.staff.length ? report.staff.map((worker) => `<div class="report-list-row"><div><strong>${esc(worker.name)}</strong><small>Monthly salary</small></div><strong>${money(worker.monthly_salary)} <button class="icon-button report-delete" aria-label="Remove ${esc(worker.name)}" title="Remove worker" data-action="remove-staff" data-id="${worker.id}">×</button></strong></div>`).join("") : `<p class="report-empty">No active workers yet.</p>`;
    const customerRows = (rows) => rows.length ? rows.map((customer) => `<div class="report-list-row"><div><strong>${esc(customer.name)}</strong><small>${esc(customer.phone)} · ${customer.visits} paid visit${customer.visits === 1 ? "" : "s"}</small></div><span class="report-customer-last">${customer.days_since_visit}d ago</span></div>`).join("") : `<p class="report-empty">No matching customer records yet.</p>`;
    return `${pageHeading("OWNER REPORTS", "A clearer view of the business.", "Sales include confirmed paid orders. Expenses include prorated active salaries for the selected dates.")}
      <div class="report-toolbar"><span>Show report</span><div class="filter-tabs"><button class="filter-tab ${state.reportPeriod === "week" ? "is-selected" : ""}" data-action="report-period" data-period="week">Weekly</button><button class="filter-tab ${state.reportPeriod === "month" ? "is-selected" : ""}" data-action="report-period" data-period="month">Monthly</button></div>${monthSelector}<small>${esc(report.start)} – ${esc(report.end)}</small></div>
      <section class="report-metrics"><article class="surface report-metric"><span class="eyebrow">PAID SALES · ${state.reportPeriod.toUpperCase()}</span><strong>${money(report.sales)}</strong><small class="${trend}">${esc(salesChange)}</small></article><article class="surface report-metric"><span class="eyebrow">MOST ORDERED</span><strong>${rank(report.most_ordered)}</strong></article><article class="surface report-metric"><span class="eyebrow">LEAST ORDERED</span><strong>${rank(report.least_ordered)}</strong></article><article class="surface report-metric"><span class="eyebrow">EXPENDITURE · PERIOD</span><strong>${money(report.total_expenses)}</strong><small>Includes ${money(report.salary_expenses)} prorated salaries</small></article></section>
      <section class="report-main-grid"><article class="surface report-panel"><div class="surface-heading"><div><span class="eyebrow">LAST SIX MONTHS</span><h2>Sales by month</h2></div></div><div class="sales-chart">${report.monthly_sales.map((row) => `<div class="sales-bar-column"><strong>${money(row.sales)}</strong><div class="sales-bar-track"><i style="height:${Math.max(5, row.sales / maxSales * 100)}%"></i></div><small>${esc(row.label)}</small></div>`).join("")}</div><div class="report-comparison"><span>Current period</span><strong>${money(report.sales)}</strong><span>Previous comparable period</span><strong>${money(report.previous_sales)}</strong><b class="${trend}">${esc(salesChange)}</b></div></article><article class="surface report-panel"><div class="surface-heading"><div><span class="eyebrow">COST CONTROL</span><h2>Expenses for this period</h2></div></div><div class="expense-breakdown"><span>Recorded expenses</span><strong>${money(report.operating_expenses)}</strong><span>Active worker salaries (prorated)</span><strong>${money(report.salary_expenses)}</strong><span>Total expenditure</span><strong>${money(report.total_expenses)}</strong></div><form id="expense-form" class="report-form"><label>Description<input name="description" required maxlength="160" placeholder="Produce, utilities…"></label><div class="field-row"><label>Category<input name="category" maxlength="60" placeholder="Supplies"></label><label>Amount (₹)<input name="amount" type="number" min="0.01" step="0.01" required placeholder="1200"></label></div><label>Date<input name="incurred_on" type="date" max="${new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10)}" value="${new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10)}" required></label><button class="button button-primary button-small" type="submit">Add expense ${icon("plus", 14)}</button></form><div class="report-list">${expenses}</div></article></section>
      <section class="report-main-grid report-lower-grid"><article class="surface report-panel"><div class="surface-heading"><div><span class="eyebrow">TEAM PAYROLL</span><h2>Workers & monthly salary</h2></div><strong class="report-subtotal">${money(report.staff.reduce((sum, row) => sum + row.monthly_salary, 0))}<small>monthly total</small></strong></div><form id="staff-form" class="report-form report-form-inline"><label>Worker name<input name="name" required maxlength="120" placeholder="Full name"></label><label>Monthly salary (₹)<input name="monthly_salary" type="number" min="0.01" step="0.01" required placeholder="18000"></label><button class="button button-primary button-small" type="submit">Add worker ${icon("plus", 14)}</button></form><div class="report-list">${staff}</div><p class="report-footnote">Removing a worker stops future salary accrual but preserves the worker’s active dates for historical reports.</p></article><article class="surface report-panel"><div class="surface-heading"><div><span class="eyebrow">CUSTOMER RETENTION</span><h2>Repeat customers</h2></div><strong class="report-count">${report.repeat_customer_count}</strong></div><p class="report-footnote">${report.customer_count} customer records · repeat means 2 or more paid visits.</p><div class="report-list">${customerRows(report.repeat_customers)}</div></article></section>
      <section class="surface report-panel lapsed-panel"><div class="surface-heading"><div><span class="eyebrow">WIN-BACK LIST</span><h2>Customers who haven’t returned</h2></div><strong class="report-count">${report.lapsed_customer_count}</strong></div><p class="report-footnote">Lapsed means no paid visit in at least ${report.lapsed_days} days.</p><div class="report-customer-grid">${customerRows(report.lapsed_customers)}</div></section>`;
  }

  async function loadReports() {
    if (!state.business) return;
    state.reportError = "";
    try {
      const monthQuery = state.reportPeriod === "month" && state.reportMonth ? `&month=${encodeURIComponent(state.reportMonth)}` : "";
      state.report = await api(`/api/reports/${encodeURIComponent(state.business.slug)}/?period=${encodeURIComponent(state.reportPeriod)}${monthQuery}`);
      if (state.reportPeriod === "month") state.reportMonth = state.report.month;
    } catch (error) {
      state.report = null;
      state.reportError = error.message || "Report data could not be loaded.";
    }
  }

  function renderOverview() {
    const { summary, orders, calls } = state.data;
    const active = orders.filter((order) => ["received", "preparing", "ready"].includes(order.status)).slice(0, 4);
    const callCards = calls.slice(0, 3);
    const action = `<button class="button button-primary" data-action="navigate" data-route="kitchen">Open kitchen screen ${icon("arrow", 16)}</button>`;
    return `${pageHeading(todayServiceLabel(), `${timeOfDayGreeting()}, ${esc(state.business.name)}.`, "Here's the rhythm of your restaurant right now.", action)}
      <section class="metric-row">
        <article class="metric-card metric-card-revenue"><div class="metric-top"><span>Today's sales</span><span class="metric-icon">${icon("receipt", 18)}</span></div><strong>${money(summary.today_sales)}</strong><small>From orders placed today</small><div class="metric-sparkline"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div></article>
        <article class="metric-card"><div class="metric-top"><span>In the kitchen</span><span class="metric-icon metric-icon-rust">${icon("kitchen", 18)}</span></div><strong>${summary.active_orders}<em> orders</em></strong><small>${summary.active_orders ? "Moving through service" : "A quiet kitchen right now"}</small><div class="metric-footer"><span class="tiny-pulse"></span> Live order flow</div></article>
        <article class="metric-card"><div class="metric-top"><span>Typical prep time</span><span class="metric-icon metric-icon-gold">${icon("clock", 18)}</span></div><strong>${summary.average_wait}<em> min</em></strong><small>Current guest-facing estimate</small><div class="metric-footer">Shown at checkout to guests</div></article>
        <article class="metric-card"><div class="metric-top"><span>Waiter calls</span><span class="metric-icon metric-icon-lilac">${icon("bell", 18)}</span></div><strong>${summary.open_calls}<em> open</em></strong><small>Needs a friendly check-in</small><div class="metric-footer">${summary.open_calls ? "Team has requests to answer" : "No one waiting on service"}</div></article>
      </section>
      <section class="dashboard-lower">
        <article class="surface active-orders-panel"><div class="surface-heading"><div><span class="eyebrow">LIVE TICKETS</span><h2>Now in service</h2></div><button class="text-button" data-action="navigate" data-route="orders">All orders ${icon("arrow", 15)}</button></div>
          ${active.length ? `<div class="ticket-list">${active.map(orderSummaryRow).join("")}</div>` : emptyState("No active orders", "New orders from table QR menus will appear here.", "orders")}
        </article>
        <aside class="overview-aside"><article class="surface kitchen-pulse"><div class="surface-heading"><div><span class="eyebrow">KITCHEN PULSE</span><h2>Where tickets are</h2></div><span class="pulse-badge"><i></i> Live</span></div><div class="pulse-steps">${["received", "preparing", "ready"].map((status) => { const count = orders.filter((order) => order.status === status).length; return `<div class="pulse-step"><span class="pulse-node ${statusClass(status)}"></span><span>${titleCase(status)}</span><strong>${count}</strong></div>`; }).join("")}</div><button class="button button-light full-width" data-action="navigate" data-route="kitchen">Go to kitchen screen ${icon("arrow", 16)}</button></article>
          <article class="surface calls-panel"><div class="surface-heading"><div><span class="eyebrow">GUEST CARE</span><h2>Waiter calls</h2></div><span class="request-count">${calls.length}</span></div>${callCards.length ? `<div class="call-list">${callCards.map(callRow).join("")}</div>` : `<p class="quiet-copy">No one is waiting. Calls from the table menu will show up here.</p>`}</article></aside>
      </section>`;
  }

  function emptyState(title, message, route = "orders") {
    return `<div class="empty-state"><span class="empty-icon">${icon("spark", 24)}</span><strong>${title}</strong><p>${message}</p><button class="text-button" data-action="navigate" data-route="${route}">Explore workspace ${icon("arrow", 14)}</button></div>`;
  }

  function orderSummaryRow(order) {
    const label = order.lines.map((line) => `${line.quantity}× ${esc(line.name)}`).join(" · ");
    return `<div class="order-row"><div class="order-table-badge">${esc(order.table_code)}</div><div class="order-row-main"><strong>${esc(order.number)}</strong><small>${label}</small></div><span class="status-pill ${statusClass(order.status)}">${titleCase(order.status)}</span><div class="order-row-time"><strong>${money(order.total)}</strong><small>${ago(order.created_at)}</small></div><button class="icon-button" data-action="navigate" data-route="orders" aria-label="Open order">${icon("arrow", 16)}</button></div>`;
  }

  function callRow(call) {
    const isOpen = call.status === "open";
    const actionLabel = isOpen ? "Waiter reached" : "Mark work complete";
    return `<div class="call-row"><div class="call-table" aria-label="Table ${esc(call.table_code)}"><small>TABLE</small><strong>${esc(call.table_code)}</strong></div><div class="call-copy"><strong>${call.note ? esc(call.note) : "Waiter requested"}</strong><small>${ago(call.created_at)} · ${call.status === "acknowledged" ? "Waiter reached" : titleCase(call.status)}</small></div><button class="icon-button call-action" data-action="call-status" data-id="${call.id}" data-status="${isOpen ? "acknowledged" : "resolved"}" aria-label="${actionLabel} for table ${esc(call.table_code)}" title="${actionLabel}">${icon(isOpen ? "arrow" : "check", 15)}<span>${actionLabel}</span></button></div>`;
  }

  function renderOrders() {
    const orders = state.data.orders;
    const active = orders.filter((order) => order.status !== "cancelled");
    const rows = active.map((order) => {
      const kitchenAction = order.status === "served" ? `<span class="served-note">Served to guest</span>`
        : order.status === "ready" ? `<button class="button button-small button-outline" data-action="advance-order" data-id="${order.id}" data-status="served">Mark served ${icon("check", 15)}</button>`
        : `<button class="button button-small button-primary" data-action="advance-order" data-id="${order.id}" data-status="${order.status === "received" ? "preparing" : "ready"}">${order.status === "received" ? "Start preparing" : "Mark ready"} ${icon("arrow", 15)}</button>`;
      return `<article class="order-card surface"><div class="order-card-head"><div><span class="table-tag">${esc(order.table_code)}</span><strong>${esc(order.number)}</strong></div><span class="status-pill ${statusClass(order.status)}">${titleCase(order.status)}</span></div><div class="order-card-items">${order.lines.map((line) => `<div><span>${line.quantity} × ${esc(line.name)}</span><strong>${money(line.line_total)}</strong></div>`).join("")}</div><div class="order-card-meta"><span>${icon("clock", 15)} ${ago(order.created_at)}</span><span>${icon("receipt", 15)} ${money(order.total)} incl. GST</span><span class="payment-tag">${order.payment_method === "not_selected" ? "Payment not selected" : `${titleCase(order.payment_method)} · ${titleCase(order.payment_status)}`}</span></div><div class="order-card-footer"><small>Guest wait estimate <strong>${["ready", "served"].includes(order.status) ? titleCase(order.status) : `${order.remaining_minutes} min`}</strong></small>${kitchenAction}</div>${ownerPaymentControl(order)}</article>`;
    }).join("");
    return `${pageHeading("ORDER MANAGEMENT", "Orders in motion.", "A single view of what guests ordered, what the kitchen is making, and what is ready.", `<button class="button button-outline" data-action="open-guest">${icon("eye", 16)} Guest menu</button>`)}
      <div class="section-toolbar"><div class="filter-tabs"><button class="filter-tab is-selected">All tickets <b>${active.length}</b></button><button class="filter-tab" data-action="filter-orders" data-filter="received">New <b>${orders.filter((o) => o.status === "received").length}</b></button><button class="filter-tab" data-action="filter-orders" data-filter="preparing">Preparing</button><button class="filter-tab" data-action="filter-orders" data-filter="ready">Ready</button></div><span class="sync-caption"><i></i> Updates automatically</span></div>
      <div class="orders-grid">${rows || emptyState("No tickets yet", "Guest orders will appear as soon as a table sends one.", "tables")}</div>`;
  }

  function ownerPaymentControl(order) {
    if (!order.invoice_issued) return "";
    if (order.payment_status === "paid") return `<div class="owner-payment-state is-paid"><strong>Payment confirmed</strong><span>${titleCase(order.payment_method)} · ${money(order.total)}</span></div>`;
    if (order.payment_status === "due") return `<div class="owner-payment-state"><span>Cash due · confirm after receiving payment.</span><button class="button button-small button-outline" data-action="confirm-payment" data-id="${order.id}">Confirm cash received</button></div>`;
    if (order.payment_status === "reported") return `<div class="owner-payment-state needs-check"><span>Guest reported UPI payment · verify the transaction before confirming.</span><button class="button button-small button-primary" data-action="confirm-payment" data-id="${order.id}">Verify & mark paid</button></div>`;
    if (order.payment_status === "pending") return `<div class="owner-payment-state"><span>UPI selected · waiting for the guest’s payment report.</span></div>`;
    return `<div class="owner-payment-state"><span>Final invoice issued · awaiting payment choice.</span></div>`;
  }

  function renderKitchen() {
    const statuses = ["received", "preparing", "ready"];
    return `${pageHeading("BACK OF HOUSE", "A clear pass, even at the rush.", "Move each ticket forward when the dish is ready. Guest wait estimates update with the kitchen.", `<span class="kitchen-live-pill"><i></i> Live kitchen</span>`)}
      <div class="kitchen-board">${statuses.map((status) => {
        const orders = state.data.orders.filter((order) => order.status === status);
        return `<section class="kitchen-column"><header class="kitchen-column-head"><div><span class="column-step ${statusClass(status)}"></span><strong>${titleCase(status)}</strong><small>${status === "received" ? "Just arrived" : status === "preparing" ? "On the line" : "At the pass"}</small></div><span class="column-count">${orders.length}</span></header><div class="kitchen-cards">${orders.length ? orders.map((order) => kitchenCard(order, status)).join("") : `<div class="kitchen-empty">${icon("check", 20)}<span>Nothing here right now</span></div>`}</div></section>`;
      }).join("")}</div>`;
  }

  function kitchenCard(order, status) {
    const next = status === "received" ? "preparing" : status === "preparing" ? "ready" : "served";
    const label = status === "received" ? "Start order" : status === "preparing" ? "Mark ready" : "Served to guest";
    return `<article class="kitchen-card ${statusClass(status)}"><div class="kitchen-card-top"><div><span class="kitchen-table">${esc(order.table_code)}</span><span class="kitchen-ticket">${esc(order.number)}</span></div><span class="kitchen-elapsed">${ago(order.created_at)}</span></div>${order.notes ? `<div class="kitchen-note">Note · ${esc(order.notes)}</div>` : ""}<div class="kitchen-lines">${order.lines.map((line) => `<div class="kitchen-line"><b>${line.quantity}</b><span>${esc(line.name)}</span></div>`).join("")}</div><div class="kitchen-card-bottom"><span>${icon("clock", 15)} ${status === "ready" ? "Ready to run" : `${order.remaining_minutes} min est.`}</span><button class="button ${status === "ready" ? "button-outline" : "button-primary"} kitchen-advance" data-action="advance-order" data-id="${order.id}" data-status="${next}">${label} ${icon("arrow", 15)}</button></div></article>`;
  }

  function renderMenu() {
    const items = state.data.menu || [];
    const categories = ["All", ...new Set(items.map((item) => item.category || "Other"))];
    const filtered = state.category === "All" ? items : items.filter((item) => (item.category || "Other") === state.category);
    const action = `<div class="heading-actions"><button class="button button-outline" data-action="edit-menu">Edit menu</button><button class="button button-primary" data-action="add-menu-item">${icon("plus", 16)} Add</button></div>`;
    return `${pageHeading("THE GUEST-FACING MENU", "Your menu, as it should be.", "Keep dishes, descriptions and prices up to date. Availability changes are reflected on the table menu.", action)}
      <div class="menu-page-note"><span>${icon("eye", 17)}</span><p>This menu is shared with every active table QR for <strong>${esc(state.business.name)}</strong>.</p><button class="text-button" data-action="open-guest">Preview as a guest ${icon("arrow", 14)}</button></div>
      <div class="section-toolbar menu-toolbar"><div class="filter-tabs">${categories.map((category) => `<button class="filter-tab ${state.category === category ? "is-selected" : ""}" data-action="filter-menu" data-category="${esc(category)}">${esc(category)}</button>`).join("")}</div><span class="sync-caption">${items.filter((item) => item.is_available).length} available · ${items.length} total</span></div>
      <div class="menu-admin-list">${filtered.length ? filtered.map((item, index) => `<article class="menu-admin-card surface">${dishThumb(item, index)}<div class="menu-admin-copy"><span class="menu-category-label">${esc(item.category || "Other")}${item.is_vegetarian ? " · VEG" : " · NON-VEG"}</span><strong>${esc(item.name)}</strong><p>${esc(item.description)}</p></div><strong class="menu-price">${money(item.price)}</strong><span class="availability ${item.is_available ? "available" : "unavailable"}"><i></i>${item.is_available ? "Available" : "Paused"}</span><button class="button button-small button-outline" data-action="edit-menu-item" data-id="${item.id}">Edit</button><button class="button button-small ${item.is_available ? "button-ghost" : "button-outline"}" data-action="toggle-item" data-id="${item.id}" data-available="${item.is_available ? "false" : "true"}">${item.is_available ? "Pause" : "Resume"}</button></article>`).join("") : `<div class="surface menu-empty-state">${emptyState("No dishes in this section yet", "Add a dish to start building this business's QR menu.", "menu")}</div>`}</div>`;
  }

  function dishThumb(item, index) {
    const hasImage = Boolean(item.image_url);
    const contents = hasImage ? `<img src="${esc(item.image_url)}" alt="" loading="lazy">` : `<span>${icon(item.is_vegetarian ? "leaf" : "spark", 20)}</span>`;
    return `<div class="dish-thumb dish-thumb-${index % 5}${hasImage ? " has-image" : ""}">${contents}</div>`;
  }

  function renderTables() {
    const tables = state.data.tables || [];
    const occupied = tables.filter((table) => table.occupancy === "occupied").length;
    const openRequests = tables.reduce((total, table) => total + table.waiter_calls.length, 0);
    return `${pageHeading("TABLE SERVICE", "Every table, at a glance.", "See which tables are empty or occupied, how each order is progressing, and exactly where a guest needs help.", `<div class="heading-actions"><button class="button button-outline" data-action="edit-tables">Edit tables</button><button class="button button-primary" data-action="add-table">${icon("plus", 16)} Add</button></div>`)}
      <div class="qr-intro"><div class="qr-intro-mark">${icon("qr", 26)}</div><div><strong>${occupied} occupied · ${tables.length - occupied} empty</strong><p>Each table keeps its own scannable menu QR; occupancy and waiter requests update with the live order state.</p></div><span class="qr-table-count">${openRequests} waiter ${openRequests === 1 ? "request" : "requests"}</span></div>
      <div class="table-grid">${tables.map((table, index) => tableCard(table, index)).join("")}</div>`;
  }

  function tableCard(table, index) {
    const path = `/menu/${encodeURIComponent(state.business.slug)}/${encodeURIComponent(table.code)}/`;
    const menuUrl = new URL(path, window.location.origin).toString();
    const qr = `/api/qr/${encodeURIComponent(state.business.slug)}/${encodeURIComponent(table.code)}/?url=${encodeURIComponent(menuUrl)}`;
    const order = table.current_order;
    const occupied = table.occupancy === "occupied";
    const orderState = !order ? (occupied ? "Guest needs assistance" : "No active order")
      : ["received", "preparing"].includes(order.status) ? `${titleCase(order.status)} · about ${order.remaining_minutes} min`
      : order.status === "ready" ? "Food ready · awaiting delivery"
      : order.invoice_issued ? "Food served · final bill issued" : "Food served · guest dining";
    const requests = table.waiter_calls.length ? `<div class="table-waiter-requests"><strong>${table.waiter_calls.length} waiter ${table.waiter_calls.length === 1 ? "request" : "requests"}</strong>${table.waiter_calls.map((call) => `<span>${call.note ? esc(call.note) : "Assistance requested"} · ${titleCase(call.status)}</span>`).join("")}</div>` : "";
    return `<article class="table-card surface"><div class="table-card-head"><span class="table-tag">${esc(table.code)}</span><span class="table-capacity">${table.capacity} seats</span>${table.is_prebooked ? `<span class="occupancy-pill prebooked">Prebooked</span>` : ""}<span class="occupancy-pill ${occupied ? "occupied" : "empty"}"><i></i>${occupied ? "Occupied" : "Empty"}</span></div><div class="table-order-state"><strong>${order ? esc(order.number) : occupied ? "Guest at table" : "Ready for guests"}</strong><span>${esc(orderState)}</span></div>${requests}<a class="qr-frame" href="${esc(menuUrl)}" target="_blank" rel="noopener" aria-label="Open menu for ${esc(table.code)}"><img src="${esc(qr)}" alt="Scannable menu QR for ${esc(state.business.name)}, ${esc(table.code)}" loading="lazy"><span class="qr-center">${brandMark()}</span></a><div class="table-card-info"><strong>${esc(table.code)} · ${index % 2 === 0 ? "Window side" : "Dining room"}</strong><span>Opens the live guest menu</span></div><div class="table-card-actions"><button class="button button-outline button-small" data-action="edit-table" data-id="${table.id}" data-capacity="${table.capacity}" data-prebooked="${table.is_prebooked}" data-code="${esc(table.code)}">Edit</button><button class="button button-outline button-small" data-action="copy-menu" data-url="${esc(menuUrl)}">${icon("copy", 14)} Copy link</button><a class="button button-primary button-small" href="${esc(qr)}" download="spicetable-${esc(state.business.slug)}-${esc(table.code)}.svg">Download QR ${icon("arrow", 14)}</a></div></article>`;
  }

  function renderSettings() {
    const business = state.business;
    return `${pageHeading("BUSINESS PROFILE", "Small details, smoother service.", "Set the information guests see at checkout and the settings used for this demo workspace.")}
      <div class="settings-grid"><form id="settings-form" class="surface settings-card"><div class="surface-heading"><div><span class="eyebrow">BUSINESS PROFILE</span><h2>Name your Business</h2></div><span class="settings-icon">${icon("settings", 20)}</span></div>
        <label>Name your Business<input name="name" maxlength="120" value="${esc(business.name)}" required></label>
        <label>Neighbourhood and city<input name="location" maxlength="120" value="${esc(business.location)}" placeholder="Neighbourhood · City"></label>
        <label>GSTIN<input name="gstin" maxlength="20" value="${esc(business.gstin)}" placeholder="GST registration number"></label>
        <label>UPI ID (VPA) for the invoice QR<input name="upi_vpa" maxlength="255" value="${esc(business.upi_vpa)}" placeholder="restaurant@bank" autocomplete="off" spellcheck="false"></label>
        <small class="settings-help">Sample IDs ending in .invalid are not payable. Replace with your own merchant UPI ID before accepting payments.</small>
        <div class="field-row"><label>Sample GST rate (%)<input name="gst_rate" type="number" min="0" max="30" step="0.01" value="${esc(business.gst_rate)}" required></label><label>Typical prep (min)<input name="prep_minutes" type="number" min="5" max="120" value="${esc(business.prep_minutes)}" required></label></div>
        <label>Guest Wi-Fi password<input name="wifi_password" maxlength="120" value="${esc(business.wifi_password)}" placeholder="Shared after placing an order"></label>
        <div class="settings-footer"><p>Tax rate is configurable for this demo. Confirm applicable GST and invoice treatment for your business before use.</p><button class="button button-primary" type="submit">Save settings ${icon("check", 15)}</button></div></form>
        <aside class="settings-side"><article class="surface integration-card"><span class="integration-status">DEMO MODE</span><div class="integration-icon">${icon("receipt", 22)}</div><h3>UPI QR + staff verification</h3><p>The QR uses this business’s VPA. Guests report a payment; the owner must verify it and mark it paid. The seeded .invalid QR cannot transfer funds.</p><span class="integration-footnote">Automatic payment confirmation needs a provider integration and signed webhook.</span></article><article class="surface workspace-card"><span class="eyebrow">WORKSPACE ISOLATION</span><h3>${esc(business.name)}</h3><p>This demo keeps menu, orders, tables and service calls scoped to the selected business.</p><button class="text-button" data-action="new-business">Add another demo business ${icon("arrow", 14)}</button></article></aside>
      </div>`;
  }

  async function loadGuest(slug, tableCode) {
    app.className = "guest-mode";
    try {
      const data = await api(`/api/menu/${encodeURIComponent(slug)}/`);
      const table = data.business.tables.find((item) => item.code.toUpperCase() === String(tableCode).toUpperCase());
      if (!table) throw new Error("That table link is not active.");
      state.guestMenu = data;
      state.guest = { slug, tableCode: table.code, currentOrder: null, savedOrderId: null, orderStorageKey: `spicetable-order:${slug}:${table.code}`, remainingSeconds: 0, syncTime: Date.now(), waiterSent: false, notes: "" };
      try {
        const savedOrder = JSON.parse(sessionStorage.getItem(state.guest.orderStorageKey) || "null");
        if (savedOrder?.id) {
          state.guest.savedOrderId = Number(savedOrder.id);
          state.guest.wifiPassword = String(savedOrder.wifi_password || "");
          await refreshGuestOrder();
        }
      } catch (_) {
        sessionStorage.removeItem(state.guest.orderStorageKey);
      }
      if (!state.guest.savedOrderId) {
        const current = await api(`/api/orders/${encodeURIComponent(slug)}/table/${encodeURIComponent(table.code)}/current/`);
        if (current.order) {
          state.guest.savedOrderId = Number(current.order.id);
          state.guest.wifiPassword = String(current.wifi_password || "");
          sessionStorage.setItem(state.guest.orderStorageKey, JSON.stringify({ id: current.order.id, wifi_password: current.wifi_password || "" }));
          await refreshGuestOrder();
        }
      }
      renderGuest();
      if (state.guest.currentOrder?.status === "served" && !state.guest.currentOrder.invoice_issued) await requestInvoice();
      window.setInterval(guestTick, 1000);
      window.setInterval(refreshGuestOrder, 8000);
    } catch (error) {
      app.innerHTML = `<main class="guest-error">${logo()}<div class="guest-error-card"><span class="eyebrow">TABLE MENU</span><h1>We couldn't set the table.</h1><p>${esc(error.message || "Try the QR again or ask the team for help.")}</p><a class="button button-primary" href="/">Back to SpiceTable</a></div></main>`;
    }
  }

  function guestRemaining() {
    if (!state.guest?.currentOrder || state.guest.currentOrder.status === "ready" || state.guest.currentOrder.status === "served") return 0;
    return Math.max(0, state.guest.remainingSeconds - Math.floor((Date.now() - state.guest.syncTime) / 1000));
  }

  function guestTick() {
    const order = state.guest?.currentOrder;
    if (!order || app.classList.contains("owner-mode") || ["ready", "served"].includes(order.status)) return;
    const eta = app.querySelector("[data-guest-eta]");
    if (eta) eta.textContent = `About ${Math.ceil(guestRemaining() / 60)} min to go`;
  }

  async function refreshGuestOrder() {
    const orderId = state.guest?.currentOrder?.id || state.guest?.savedOrderId;
    if (!orderId) return;
    try {
      const { order } = await api(`/api/orders/${encodeURIComponent(state.guest.slug)}/${orderId}/`);
      if (order.table_code !== state.guest.tableCode) {
        sessionStorage.removeItem(state.guest.orderStorageKey);
        state.guest.savedOrderId = null;
        return;
      }
      const previous = state.guest.currentOrder;
      const stateChanged = !previous || ["status", "payment_method", "payment_status", "invoice_issued", "invoice_number", "feedback_submitted", "customer_saved", "business_upi_configured", "payment_qr_demo"].some((key) => previous[key] !== order[key]);
      state.guest.currentOrder = order;
      state.guest.savedOrderId = order.id;
      state.guest.remainingSeconds = order.remaining_minutes * 60;
      state.guest.syncTime = Date.now();
      if (stateChanged) renderGuest();
      else guestTick();
    } catch (_) { /* Keep the last known kitchen update if the network briefly blips. */ }
  }

  function guestHeader(business) {
    return `<header class="guest-header"><a href="/" class="guest-brand" aria-label="SpiceTable home">${brandMark()}<strong>Spice<span>Table</span></strong></a><div class="guest-place"><span class="guest-location-dot"></span><span>${esc(business.name)}</span><span class="guest-divider">/</span><b>${esc(state.guest.tableCode)}</b></div><span class="guest-help-label">Need a hand? <button data-action="call-waiter">Call the team</button></span></header>`;
  }

  function renderGuest() {
    if (!state.guestMenu || !state.guest) return;
    app.className = "guest-mode";
    const { business, categories } = state.guestMenu;
    const allItems = categories.flatMap((category) => category.items);
    const catNames = ["All", ...categories.map((category) => category.name)];
    const filteredCategories = state.category === "All" ? categories : categories.filter((category) => category.name === state.category);
    const cartItems = Object.entries(state.cart).map(([id, quantity]) => ({ item: allItems.find((item) => item.id === Number(id)), quantity })).filter((entry) => entry.item);
    const cartTotal = cartItems.reduce((sum, row) => sum + Number(row.item.price) * row.quantity, 0);
    app.innerHTML = `${guestHeader(business)}
      <main class="guest-main"><section class="guest-hero"><div class="guest-hero-copy"><span class="eyebrow"><i></i> A TABLE MENU, MADE SIMPLE</span><h1>Good food.<br><em>All in one order.</em></h1><p>Add as many dishes as you like. Place one order when you're ready, and we'll send the whole bag to the kitchen together.</p><div class="guest-hero-meta"><span>${icon("clock", 16)} About ${business.prep_minutes} min preparation</span><span>${icon("wifi", 17)} Wi-Fi after your first order</span></div></div><div class="guest-hero-art"><div class="hero-art-sun"></div><div class="hero-art-plate"><div class="hero-art-food"><i></i><i></i><i></i><i></i><b></b></div></div><div class="hero-art-leaf leaf-one"></div><div class="hero-art-leaf leaf-two"></div><span class="hero-art-label">from the<br>kitchen</span></div></section>
      <section class="guest-section-head"><div><span class="eyebrow">MADE HERE, JUST FOR YOU</span><h2>Choose what sounds good.</h2></div><span class="guest-menu-count">${allItems.length} things to enjoy</span></section>
      <nav class="guest-categories" aria-label="Menu categories">${catNames.map((category) => `<button class="guest-category ${state.category === category ? "selected" : ""}" data-action="guest-category" data-category="${esc(category)}">${esc(category)}</button>`).join("")}</nav>
      <div class="guest-layout"><section class="guest-menu-list" id="guest-menu-list">${filteredCategories.length ? filteredCategories.map((category) => `<section class="guest-category-section"><div class="guest-category-heading"><span class="eyebrow">${esc(category.name).toUpperCase()}</span><span>${category.items.length} dishes</span></div><div class="guest-dishes">${category.items.map((item, index) => guestDish(item, index)).join("")}</div></section>`).join("") : `<div class="surface menu-empty-state">The kitchen is adding to this menu. Please check back shortly.</div>`}</section>
        <aside class="cart-aside" id="cart-section">${state.guest.currentOrder ? placedOrderCard(state.guest.currentOrder) : guestCartCard(cartItems, cartTotal)}</aside>
      </div>
      <footer class="guest-footer"><span>Prepared with care at ${esc(business.name)}</span><span>${logo()}</span><span>Powered by SpiceTable</span></footer></main>
      <div class="guest-mobile-bar"><button class="guest-mobile-call" data-action="call-waiter">${icon("bell", 17)} <span>Call waiter</span></button>${state.guest.currentOrder ? `<a href="#cart-section" class="button button-primary" data-action="scroll-cart">Track order</a>` : `<a href="#cart-section" class="button button-primary" data-action="scroll-cart">${icon("bag", 16)} View bag · ${money(cartTotal)}</a>`}</div>
      <div id="overlay-root"></div>`;
  }

  function guestDish(item, index) {
    return `<article class="guest-dish">${dishThumb(item, index)}<div class="guest-dish-copy"><div class="diet-mark ${item.is_vegetarian ? "is-veg" : "is-nonveg"}"><i></i><span>${item.is_vegetarian ? "VEG" : "NON-VEG"}</span>${item.featured ? `<b>HOUSE PICK</b>` : ""}</div><h3>${esc(item.name)}</h3><p>${esc(item.description)}</p><div class="guest-dish-bottom"><strong>${money(item.price)}</strong><button class="button button-outline add-to-bag" data-action="add-to-bag" data-id="${item.id}">${icon("plus", 15)} Add to bag</button></div></div></article>`;
  }

  function guestCartCard(items, total) {
    const gst = Math.round(total * Number(state.guestMenu.business.gst_rate) * 100 / 100) / 100;
    const cgst = Math.round(gst / 2 * 100) / 100;
    const sgst = Math.round((gst - cgst) * 100) / 100;
    const receipt = `<div class="cart-estimate"><span>Subtotal</span><span>${money(total)}</span></div><div class="cart-estimate cart-tax"><span>GST · ${Number(state.guestMenu.business.gst_rate).toFixed(2).replace(/\.00$/, "")} %</span><span>${money(cgst + sgst)}</span></div>`;
    return `<div class="surface guest-cart-card"><div class="cart-card-top"><div><span class="eyebrow">YOUR TABLE · ${esc(state.guest.tableCode)}</span><h2>Your bag <span>${items.reduce((sum, row) => sum + row.quantity, 0)}</span></h2></div><span class="cart-bag-icon">${icon("bag", 21)}</span></div>
      ${items.length ? `<p class="cart-guidance">Add several dishes to your bag; they’re sent together only when you place the order.</p><div class="cart-items">${items.map(({ item, quantity }) => `<div class="cart-item"><div><strong>${esc(item.name)}</strong><span>${money(item.price)} each</span></div><div class="quantity-control"><button data-action="cart-qty" data-id="${item.id}" data-change="-1" aria-label="Remove one ${esc(item.name)}">−</button><b>${quantity}</b><button data-action="cart-qty" data-id="${item.id}" data-change="1" aria-label="Add one ${esc(item.name)}">+</button></div><strong class="cart-line-price">${money(item.price * quantity)}</strong></div>`).join("")}</div>
      <label class="guest-note-label">A note for the kitchen <textarea id="guest-note" placeholder="Allergies or a little less chilli…" maxlength="280">${esc(state.guest.notes)}</textarea></label>
      <div class="cart-receipt-summary">${receipt}<div class="cart-total-line"><strong>Estimated total</strong><strong>${money(total + cgst + sgst)}</strong></div><small>Final bill includes the business's configured GST.</small></div>
      <button class="button button-outline full-width continue-shopping" data-action="continue-shopping">Continue browsing to add more dishes</button><button class="button button-primary full-width checkout-button" data-action="place-order">Place order · ${money(total + cgst + sgst)} ${icon("arrow", 17)}</button><p class="cart-footnote">Your dishes go together in one order. Nothing is sent until you tap Place order; no payment is taken now.</p>`
      : `<div class="cart-empty"><span class="cart-empty-icon">${icon("bag", 23)}</span><strong>Your table, your pace.</strong><p>Choose one or more dishes from the menu and we’ll collect them here before you place the order.</p></div><div class="cart-zero-total"><span>Subtotal</span><strong>${money(0)}</strong></div><button class="button button-disabled full-width" disabled>Add dishes to continue</button><p class="cart-footnote">The final bill shows the configured GST split.</p>`}</div>`;
  }

  function placedOrderCard(order) {
    const remaining = guestRemaining();
    const mins = Math.ceil(remaining / 60);
    const steps = ["received", "preparing", "ready"];
    const activeIndex = order.status === "served" ? steps.length : Math.max(0, steps.indexOf(order.status));
    const receiptRows = `<div class="receipt-line"><span>Subtotal</span><span>${money(order.subtotal)}</span></div><div class="receipt-line"><span>CGST · ${(Number(order.gst_rate) / 2).toFixed(2)}%</span><span>${money(order.cgst)}</span></div><div class="receipt-line"><span>SGST · ${(Number(order.gst_rate) / 2).toFixed(2)}%</span><span>${money(order.sgst)}</span></div>`;
    const trackerTitle = order.status === "served" ? "Food served to your table" : order.status === "ready" ? "Your order is ready" : `About ${mins} min to go`;
    const receiptTitle = order.invoice_issued ? `Final GST invoice · ${esc(order.invoice_number)}` : "Order summary · GST included";
    const totalLabel = order.invoice_issued ? "Total to pay" : "Estimated total incl. GST";
    return `<div class="surface placed-order-card"><div class="placed-order-head"><span class="eyebrow">ORDER SENT TO THE KITCHEN</span><span class="placed-check">${icon("check", 18)}</span></div><h2>${order.payment_status === "paid" ? "Payment complete. Thank you." : order.status === "served" ? "Enjoy your meal." : "Thank you. We're on it."}</h2><div class="placed-number"><span>${esc(order.number)}</span><span>${esc(order.table_code)}</span></div>
      <div class="live-tracker"><div class="live-tracker-heading"><div><span class="eyebrow">LIVE PREPARATION</span><strong data-guest-eta>${trackerTitle}</strong></div><span class="tracker-icon">${icon(order.status === "ready" || order.status === "served" ? "check" : "clock", 20)}</span></div><div class="tracker-bar">${steps.map((step, index) => `<span class="tracker-step ${index < activeIndex || step === order.status ? "completed" : ""} ${step === order.status ? "current" : ""}"><i></i><small>${step === "received" ? "Received" : titleCase(step)}</small></span>`).join("")}</div><p>${order.status === "served" ? "When you have finished eating, request your final GST invoice below." : order.status === "ready" ? "The kitchen has called your order. Your server will bring it to the table." : `Estimate is refreshed as the kitchen updates your ticket. Last checked ${timestamp(state.guest.syncTime)}.`}</p></div>
      <div class="receipt-details"><div class="receipt-detail-heading">${icon("receipt", 17)} <strong>${receiptTitle}</strong><span>${order.invoice_issued ? "Invoice issued" : "Not a final invoice"}</span></div>${order.lines.map((line) => `<div class="receipt-line"><span>${line.quantity} × ${esc(line.name)}</span><span>${money(line.line_total)}</span></div>`).join("")}${receiptRows}<div class="receipt-total"><strong>${totalLabel}</strong><strong>${money(order.total)}</strong></div>${order.invoice_issued && state.guestMenu.business.gstin ? `<p class="gstin-line">GSTIN · ${esc(state.guestMenu.business.gstin)}</p>` : ""}</div>
      ${renderGuestPayment(order)}
      <div class="wifi-reveal"><div class="wifi-icon">${icon("wifi", 21)}</div><div><span class="eyebrow">A LITTLE THANK-YOU</span><strong>Guest Wi-Fi</strong><small>You've placed your order. You're welcome to connect.</small></div><code>${esc(state.guest.wifiPassword || "Ask your server")}</code></div>
      <button class="waiter-call-button ${state.guest.waiterSent ? "sent" : ""}" data-action="call-waiter">${icon(state.guest.waiterSent ? "check" : "bell", 17)} ${state.guest.waiterSent ? "The team has your request" : "Need anything? Call your waiter"}</button><button class="text-button order-another" data-action="order-another">Order something else ${icon("arrow", 14)}</button></div>`;
  }

  function renderGuestPayment(order) {
    if (order.payment_status === "paid") {
      if (!order.customer_saved) return `<form id="customer-form" class="feedback-form customer-capture-form"><span class="eyebrow">KEEP YOUR VISIT ON RECORD</span><strong>Save your customer details</strong><p>Your name and phone help ${esc(state.guestMenu.business.name)} recognise repeat visits. Details are stored only in this business workspace.</p><label>Name<input name="name" required maxlength="120" autocomplete="name" placeholder="Your name"></label><label>Phone<input name="phone" type="tel" required minlength="7" maxlength="20" pattern="\\+?[0-9\\s().-]{7,20}" autocomplete="tel" placeholder="e.g. +91 98765 43210"></label><label>Email <small>(optional)</small><input name="email" type="email" maxlength="254" autocomplete="email" placeholder="you@example.com"></label><button class="button button-primary full-width" type="submit">Save details ${icon("arrow", 15)}</button></form>`;
      if (order.feedback_submitted) return `<div class="feedback-thanks"><span class="feedback-check">${icon("check", 17)}</span><div><strong>Thank you for your feedback.</strong><span>Your response has been shared with the team.</span></div></div>`;
      return `<form id="feedback-form" class="feedback-form"><span class="eyebrow">HOW WAS YOUR VISIT?</span><strong>Your feedback helps the team.</strong><label>Rating<select name="rating" required><option value="">Choose a rating</option><option value="5">5 · Excellent</option><option value="4">4 · Very good</option><option value="3">3 · Good</option><option value="2">2 · Could be better</option><option value="1">1 · Not good</option></select></label><label>Anything you’d like us to know?<textarea name="comment" maxlength="500" placeholder="Tell us about the food or service…"></textarea></label><button class="button button-primary full-width" type="submit">Send feedback ${icon("arrow", 15)}</button></form>`;
    }
    if (!order.invoice_issued) {
      if (order.status === "served") return `<div class="bill-request-card"><span class="eyebrow">WHEN YOU’RE FINISHED</span><strong>Ready for your final bill?</strong><p>We’ll issue your itemized GST invoice and payment choices when you request it.</p><button class="button button-primary full-width" data-action="request-invoice">Request final GST invoice ${icon("receipt", 15)}</button></div>`;
      return `<div class="payment-selected pending"><span class="payment-selected-icon">${icon("clock", 17)}</span><div><strong>Payment comes after dining</strong><span>Your final invoice and cash/UPI choices will appear after service when you request the bill.</span></div></div>`;
    }
    if (order.payment_method === "not_selected") return `<div class="payment-choice"><span class="eyebrow">HOW WOULD YOU LIKE TO PAY?</span><div class="payment-buttons"><button class="button button-outline" data-action="pay-method" data-method="cash"><span class="pay-symbol">₹</span><span><strong>Cash</strong><small>Pay your server</small></span></button><button class="button button-outline" data-action="pay-method" data-method="online"><span class="pay-symbol">${icon("qr", 16)}</span><span><strong>UPI QR</strong><small>Scan to pay</small></span></button></div></div>`;
    if (order.payment_method === "cash") return `<div class="payment-selected pending"><span class="payment-selected-icon">${icon("clock", 17)}</span><div><strong>Cash payment due</strong><span>Pay your server. The owner will confirm receipt here; your feedback form appears after confirmation.</span></div><span class="payment-state-label">${titleCase(order.payment_status)}</span></div>`;
    const qr = order.business_upi_configured ? `<div class="payment-qr-frame"><img src="/api/orders/${encodeURIComponent(state.guest.slug)}/${order.id}/payment-qr/" alt="UPI payment QR for invoice ${esc(order.invoice_number)}"><span>Scan with a UPI app</span></div>` : `<p class="payment-warning">This business has not configured a UPI ID. Please choose cash or ask the team.</p>`;
    const demoWarning = order.payment_qr_demo ? `<p class="payment-warning">Demo only: this sample QR cannot transfer funds. Reporting below records a test status only.</p>` : `<p class="payment-instruction">After paying in your UPI app, let the team know. They will verify the transfer before marking it paid.</p>`;
    const paymentNotice = order.payment_status === "reported" ? `<div class="payment-selected pending"><span class="payment-selected-icon">${icon("clock", 17)}</span><div><strong>Payment reported · awaiting verification</strong><span>${order.payment_qr_demo ? "This was a demo report only; no funds moved." : "The owner will check the UPI transaction and confirm it."}</span></div></div>` : `<button class="button button-outline full-width payment-report-button" data-action="report-payment">${order.payment_qr_demo ? "Report demo payment" : "I’ve paid · notify the team"}</button>`;
    return `<div class="upi-payment-card"><span class="eyebrow">PAY INVOICE · ${esc(order.invoice_number)}</span>${qr}${demoWarning}${paymentNotice}</div>`;
  }

  function showModal(title, content) {
    const overlay = document.getElementById("overlay-root");
    if (!overlay) return;
    overlay.innerHTML = `<div class="modal-backdrop" data-action="close-modal"><section class="modal-card" role="dialog" aria-modal="true" aria-label="${esc(title)}"><div class="modal-heading"><div><span class="eyebrow">SPICETABLE WORKSPACE</span><h2>${title}</h2></div><button class="icon-button" data-action="close-modal" aria-label="Close">×</button></div>${content}</section></div>`;
  }

  async function handleClick(event) {
    const button = event.target.closest("[data-action]");
    if (!button) return;
    const action = button.dataset.action;
    if (action === "navigate") {
      state.ownerFormDirty = false;
      state.route = button.dataset.route || "overview";
      state.category = "All";
      if (state.route === "reports") await loadReports();
      renderOwner();
      window.scrollTo({ top: 0, behavior: "smooth" });
    } else if (action === "open-guest") {
      const table = (state.business?.tables || [])[0];
      if (table) window.open(`/menu/${encodeURIComponent(state.business.slug)}/${encodeURIComponent(table.code)}/`, "_blank", "noopener");
      else toast("Add a table first to preview its menu.", "error");
    } else if (action === "filter-menu") {
      state.category = button.dataset.category || "All";
      renderOwner();
    } else if (action === "filter-orders") {
      document.querySelectorAll(".filter-tab").forEach((tab) => tab.classList.remove("is-selected"));
      button.classList.add("is-selected");
      const filter = button.dataset.filter;
      document.querySelectorAll(".order-card").forEach((card) => { card.hidden = !card.querySelector(`.status-${filter}`); });
    } else if (action === "report-period") {
      state.reportPeriod = button.dataset.period === "week" ? "week" : "month";
      await loadReports();
      renderOwner();
    } else if (action === "delete-expense") {
      await deleteExpense(button.dataset.id);
    } else if (action === "remove-staff") {
      await removeStaff(button.dataset.id);
    } else if (action === "advance-order") {
      await updateOrder(button.dataset.id, button.dataset.status);
    } else if (action === "confirm-payment") {
      await confirmPayment(button.dataset.id);
    } else if (action === "call-status") {
      await updateCall(button.dataset.id, button.dataset.status);
    } else if (action === "add-menu-item") {
      showAddMenuItem();
    } else if (action === "edit-menu") {
      state.category = "All";
      renderOwner();
      window.requestAnimationFrame(() => document.querySelector(".menu-admin-list")?.scrollIntoView({ behavior: "smooth", block: "start" }));
    } else if (action === "edit-menu-item") {
      const item = (state.data.menu || []).find((row) => String(row.id) === button.dataset.id);
      if (item) showEditMenuItem(item);
    } else if (action === "edit-tables") {
      renderOwner();
      window.requestAnimationFrame(() => document.querySelector(".table-grid")?.scrollIntoView({ behavior: "smooth", block: "start" }));
    } else if (action === "edit-table") {
      showEditTable(button.dataset);
    } else if (action === "remove-table") {
      await removeTable(button.dataset.id);
    } else if (action === "toggle-item") {
      await toggleMenuItem(button.dataset.id, button.dataset.available === "true");
    } else if (action === "add-table") {
      await addTable();
    } else if (action === "copy-menu") {
      try { await navigator.clipboard.writeText(button.dataset.url); toast("Table menu link copied."); }
      catch (_) { toast("Copy isn't available in this browser. Open the menu link instead.", "error"); }
    } else if (action === "new-business") {
      showAddBusiness();
    } else if (action === "close-modal") {
      const backdrop = event.target.closest(".modal-backdrop");
      if (button === event.target || !button.classList.contains("modal-card")) {
        document.getElementById("overlay-root").innerHTML = "";
        state.ownerFormDirty = false;
      }
      if (backdrop && !event.target.closest(".modal-card")) {
        document.getElementById("overlay-root").innerHTML = "";
        state.ownerFormDirty = false;
      }
    } else if (action === "guest-category") {
      state.category = button.dataset.category || "All";
      renderGuest();
    } else if (action === "add-to-bag") {
      const id = Number(button.dataset.id);
      state.cart[id] = (state.cart[id] || 0) + 1;
      renderGuest();
      scrollToCart();
    } else if (action === "cart-qty") {
      const id = Number(button.dataset.id);
      const change = Number(button.dataset.change);
      state.cart[id] = (state.cart[id] || 0) + change;
      if (state.cart[id] <= 0) delete state.cart[id];
      renderGuest();
      scrollToCart();
    } else if (action === "scroll-cart") {
      event.preventDefault();
      scrollToCart();
    } else if (action === "continue-shopping") {
      scrollToMenu();
    } else if (action === "place-order") {
      await placeOrder(button);
    } else if (action === "pay-method") {
      await choosePayment(button.dataset.method);
    } else if (action === "request-invoice") {
      await requestInvoice();
    } else if (action === "report-payment") {
      await reportPayment();
    } else if (action === "call-waiter") {
      await callWaiter();
    } else if (action === "order-another") {
      sessionStorage.removeItem(state.guest.orderStorageKey);
      state.guest.currentOrder = null;
      state.guest.savedOrderId = null;
      state.guest.wifiPassword = "";
      state.guest.waiterSent = false;
      state.cart = {};
      renderGuest();
      scrollToCart();
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const form = event.target;
    if (form.id === "business-form") {
      const payload = Object.fromEntries(new FormData(form).entries());
      payload.gst_rate = Number(payload.gst_rate);
      payload.prep_minutes = Number(payload.prep_minutes);
      try {
        const { business } = await api("/api/tenants/", { method: "POST", body: payload });
        await loadBusinesses();
        state.business = state.businesses.find((entry) => entry.slug === business.slug) || business;
        state.route = "settings";
        await loadOwnerData();
        toast("Demo workspace created. Add a few dishes to get started.");
      } catch (error) { toast(error.message, "error"); }
    } else if (form.id === "settings-form") {
      const payload = Object.fromEntries(new FormData(form).entries());
      payload.gst_rate = Number(payload.gst_rate);
      payload.prep_minutes = Number(payload.prep_minutes);
      try {
        await api(`/api/settings/${encodeURIComponent(state.business.slug)}/`, { method: "PATCH", body: payload });
        state.ownerFormDirty = false;
        await loadOwnerData();
        toast("Business details saved.");
      } catch (error) { toast(error.message, "error"); }
    } else if (form.id === "feedback-form") {
      const payload = Object.fromEntries(new FormData(form).entries());
      payload.rating = Number(payload.rating);
      try {
        const order = state.guest?.currentOrder;
        if (!order) return;
        await api(`/api/orders/${encodeURIComponent(state.guest.slug)}/${order.id}/feedback/`, { method: "POST", body: payload });
        state.guest.currentOrder = { ...order, feedback_submitted: true };
        renderGuest();
        toast("Thank you for sharing feedback.");
        scrollToCart();
      } catch (error) { toast(error.message, "error"); }
    } else if (form.id === "customer-form") {
      const payload = Object.fromEntries(new FormData(form).entries());
      try {
        const order = state.guest?.currentOrder;
        if (!order) return;
        await api(`/api/orders/${encodeURIComponent(state.guest.slug)}/${order.id}/customer/`, { method: "POST", body: payload });
        state.guest.currentOrder = { ...order, customer_saved: true };
        renderGuest();
        toast("Your customer record has been saved.");
        scrollToCart();
      } catch (error) { toast(error.message, "error"); }
    } else if (form.id === "expense-form") {
      const payload = Object.fromEntries(new FormData(form).entries());
      payload.amount = Number(payload.amount);
      try {
        await api(`/api/expenses/${encodeURIComponent(state.business.slug)}/`, { method: "POST", body: payload });
        state.ownerFormDirty = false;
        await loadReports();
        renderOwner();
        toast("Expense added to this business’s records.");
      } catch (error) { toast(error.message, "error"); }
    } else if (form.id === "staff-form") {
      const payload = Object.fromEntries(new FormData(form).entries());
      payload.monthly_salary = Number(payload.monthly_salary);
      try {
        await api(`/api/staff/${encodeURIComponent(state.business.slug)}/`, { method: "POST", body: payload });
        state.ownerFormDirty = false;
        await loadReports();
        renderOwner();
        toast("Worker added with a monthly salary.");
      } catch (error) { toast(error.message, "error"); }
    } else if (form.id === "menu-item-form" || form.id === "edit-menu-item-form") {
      const payload = new FormData(form);
      const itemId = payload.get("id");
      const image = payload.get("image");
      if (!image?.size) payload.delete("image");
      payload.set("price", String(Number(payload.get("price"))));
      payload.set("is_vegetarian", form.elements.is_vegetarian.checked);
      payload.set("featured", form.elements.featured.checked);
      if (form.elements.is_available) payload.set("is_available", form.elements.is_available.checked);
      try {
        const editing = form.id === "edit-menu-item-form";
        const url = editing
          ? `/api/menu/${encodeURIComponent(state.business.slug)}/items/${itemId}/`
          : `/api/menu/${encodeURIComponent(state.business.slug)}/items/`;
        payload.delete("id");
        await api(url, { method: "POST", body: payload });
        document.getElementById("overlay-root").innerHTML = "";
        state.ownerFormDirty = false;
        await loadOwnerData();
        toast(editing ? "Dish updated on the guest menu." : "Dish added to the guest menu.");
      } catch (error) { toast(error.message, "error"); }
    } else if (form.id === "table-form") {
      const payload = Object.fromEntries(new FormData(form).entries());
      payload.capacity = Number(payload.capacity);
      payload.is_prebooked = form.elements.is_prebooked.checked;
      try {
        await api(`/api/tables/${encodeURIComponent(state.business.slug)}/${payload.id}/`, { method: "PATCH", body: payload });
        document.getElementById("overlay-root").innerHTML = "";
        state.ownerFormDirty = false;
        await loadOwnerData();
        toast("Table details updated.");
      } catch (error) { toast(error.message, "error"); }
    }
  }

  async function handleChange(event) {
    if (event.target.closest("form") && !app.classList.contains("guest-mode")) state.ownerFormDirty = true;
    if (event.target.name === "image" && event.target.type === "file") {
      const file = event.target.files?.[0];
      if (!file) return;
      if (file.size > 5 * 1024 * 1024) {
        event.target.value = "";
        return toast("Food photos must be 5 MB or smaller.", "error");
      }
      const preview = event.target.form.querySelector("#menu-image-preview");
      if (preview) {
        const previewUrl = URL.createObjectURL(file);
        preview.src = previewUrl;
        preview.alt = `Preview of ${file.name}`;
        preview.hidden = false;
        preview.onload = () => URL.revokeObjectURL(previewUrl);
      }
      const removeImage = event.target.form.elements.remove_image;
      if (removeImage) removeImage.checked = false;
    } else if (event.target.id === "business-select") {
      await selectBusiness(event.target.value, true);
    } else if (event.target.id === "report-month") {
      state.reportMonth = event.target.value;
      await loadReports();
      renderOwner();
    }
  }

  function handleInput(event) {
    if (event.target.id === "guest-note" && state.guest) state.guest.notes = event.target.value;
    if (event.target.closest("form") && !app.classList.contains("guest-mode")) state.ownerFormDirty = true;
  }

  function scrollToCart() {
    window.requestAnimationFrame(() => {
      const cart = document.getElementById("cart-section");
      if (cart) {
        cart.scrollIntoView({ behavior: "smooth", block: "start" });
        cart.classList.remove("cart-highlight");
        window.setTimeout(() => cart.classList.add("cart-highlight"), 120);
      }
    });
  }

  function scrollToMenu() {
    window.requestAnimationFrame(() => {
      const menu = document.getElementById("guest-menu-list");
      if (menu) menu.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  async function updateOrder(id, status) {
    try {
      await api(`/api/orders/${encodeURIComponent(state.business.slug)}/${id}/`, { method: "PATCH", body: { status } });
      await loadOwnerData();
      toast(`Ticket moved to ${titleCase(status).toLowerCase()}.`);
    } catch (error) { toast(error.message, "error"); }
  }

  async function updateCall(id, status) {
    try {
      await api(`/api/waiter-calls/${encodeURIComponent(state.business.slug)}/${id}/`, { method: "PATCH", body: { status } });
      await loadOwnerData();
      toast(status === "resolved" ? "Waiter service marked complete." : "Waiter reached the guest.");
    } catch (error) { toast(error.message, "error"); }
  }

  async function toggleMenuItem(id, isAvailable) {
    try {
      await api(`/api/menu/${encodeURIComponent(state.business.slug)}/items/${id}/`, { method: "PATCH", body: { is_available: isAvailable } });
      await loadOwnerData();
      toast(isAvailable ? "Dish is available on the menu." : "Dish paused for guest orders.");
    } catch (error) { toast(error.message, "error"); }
  }

  async function addTable() {
    try {
      const { table } = await api(`/api/tables/${encodeURIComponent(state.business.slug)}/`, { method: "POST", body: { capacity: 2 } });
      await loadOwnerData();
      toast(`${table.code} added with its own menu QR.`);
    } catch (error) { toast(error.message, "error"); }
  }

  function showAddMenuItem() {
    showModal("Add a dish", `<form id="menu-item-form" class="modal-form"><label>Dish name<input name="name" required maxlength="120" placeholder="e.g. Charred cauliflower"></label><label>Description<input name="description" maxlength="280" placeholder="A little detail for your guests"></label><div class="field-row"><label>Category<input name="category" maxlength="80" placeholder="Small plates"></label><label>Price (₹)<input name="price" type="number" min="1" max="999999" step="0.01" required placeholder="320"></label></div>${menuImageField()}<div class="checkbox-row"><label><input name="is_vegetarian" type="checkbox" checked> Vegetarian</label><label><input name="featured" type="checkbox"> House pick</label></div><button class="button button-primary full-width" type="submit">Add to menu ${icon("arrow", 16)}</button></form>`);
  }

  function showEditMenuItem(item) {
    const category = item.category || "";
    showModal("Edit dish", `<form id="edit-menu-item-form" class="modal-form"><input type="hidden" name="id" value="${item.id}"><label>Dish name<input name="name" required maxlength="120" value="${esc(item.name)}"></label><label>Description<input name="description" maxlength="280" value="${esc(item.description)}"></label><div class="field-row"><label>Category<input name="category" maxlength="80" value="${esc(category)}"></label><label>Price (₹)<input name="price" type="number" min="1" max="999999" step="0.01" required value="${esc(item.price)}"></label></div>${menuImageField(item)}<div class="checkbox-row"><label><input name="is_vegetarian" type="checkbox" ${item.is_vegetarian ? "checked" : ""}> Vegetarian</label><label><input name="featured" type="checkbox" ${item.featured ? "checked" : ""}> House pick</label><label><input name="is_available" type="checkbox" ${item.is_available ? "checked" : ""}> Available to order</label></div><button class="button button-primary full-width" type="submit">Save dish changes ${icon("check", 16)}</button></form>`);
  }

  function menuImageField(item = {}) {
    const preview = item.image_url ? `<img id="menu-image-preview" src="${esc(item.image_url)}" alt="Current food photo for ${esc(item.name)}">` : `<img id="menu-image-preview" alt="Selected food photo preview" hidden>`;
    const remove = item.image_url ? `<label class="menu-image-remove"><input name="remove_image" type="checkbox"> Remove current photo</label>` : "";
    return `<div class="menu-image-field"><label for="menu-image-file">Food photo <span>(optional)</span></label><input id="menu-image-file" name="image" type="file" accept="image/jpeg,image/png,image/webp,image/gif"><small>JPG, PNG, WebP, or GIF · up to 5 MB. The photo appears on the guest menu.</small><div class="menu-image-preview-wrap">${preview}</div>${remove}</div>`;
  }
  function showEditTable(data) {
    showModal(`Edit table ${esc(data.code)}`, `<form id="table-form" class="modal-form"><input type="hidden" name="id" value="${esc(data.id)}"><label>Seats<input name="capacity" type="number" min="1" max="24" required value="${esc(data.capacity)}"></label><label class="checkbox-row"><input name="is_prebooked" type="checkbox" ${data.prebooked === "true" ? "checked" : ""}> Mark as prebooked</label><p class="modal-intro">The table code and QR link stay the same when you edit capacity.</p><button class="button button-primary full-width" type="submit">Save table changes ${icon("check", 16)}</button><button class="button button-outline full-width" type="button" data-action="remove-table" data-id="${esc(data.id)}">Remove table</button></form>`);
  }
  function showAddBusiness() {
    showModal("Add another business", `<p class="modal-intro">Create a separate demo workspace with its own menu, QR tables, settings and orders.</p><form id="business-form" class="modal-form"><label>Name your Business<input name="name" required maxlength="120" placeholder="e.g. The Green Table"></label><label>Location<input name="location" placeholder="Neighbourhood · City"></label><div class="field-row"><label>Sample GST rate (%)<input name="gst_rate" type="number" min="0" max="30" step="0.01" value="5"></label><label>Average preparation (min)<input name="prep_minutes" type="number" min="5" max="120" value="18"></label></div><button class="button button-primary full-width" type="submit">Create business ${icon("arrow", 16)}</button></form>`);
  }

  async function placeOrder(button) {
    const allItems = state.guestMenu.categories.flatMap((category) => category.items);
    const items = Object.entries(state.cart).map(([item_id, quantity]) => ({ item_id: Number(item_id), quantity }));
    if (!items.length) return toast("Add a dish before placing your order.", "error");
    button.disabled = true;
    button.classList.add("is-loading");
    try {
      const result = await api(`/api/orders/${encodeURIComponent(state.guest.slug)}/`, {
        method: "POST",
        body: { table_code: state.guest.tableCode, items, notes: state.guest.notes },
      });
      state.guest.currentOrder = result.order;
      state.guest.savedOrderId = result.order.id;
      state.guest.wifiPassword = result.wifi_password;
      sessionStorage.setItem(state.guest.orderStorageKey, JSON.stringify({ id: result.order.id, wifi_password: result.wifi_password }));
      state.guest.remainingSeconds = result.order.remaining_minutes * 60;
      state.guest.syncTime = Date.now();
      state.cart = {};
      renderGuest();
      scrollToCart();
      toast("Your order is with the kitchen.");
    } catch (error) {
      button.disabled = false;
      button.classList.remove("is-loading");
      toast(error.message || "We couldn't place the order.", "error");
    }
  }

  async function choosePayment(method) {
    const order = state.guest.currentOrder;
    if (!order) return;
    try {
      const payment = await api(`/api/orders/${encodeURIComponent(state.guest.slug)}/${order.id}/payment/`, { method: "POST", body: { method } });
      state.guest.currentOrder = { ...order, payment_method: payment.payment_method, payment_status: payment.payment_status };
      renderGuest();
      toast(payment.note);
      scrollToCart();
    } catch (error) { toast(error.message, "error"); }
  }

  async function requestInvoice() {
    const order = state.guest?.currentOrder;
    if (!order) return;
    try {
      const result = await api(`/api/orders/${encodeURIComponent(state.guest.slug)}/${order.id}/invoice/`, { method: "POST", body: {} });
      state.guest.currentOrder = result.order;
      renderGuest();
      toast("Your final GST invoice is ready.");
      scrollToCart();
    } catch (error) { toast(error.message, "error"); }
  }

  async function reportPayment() {
    const order = state.guest?.currentOrder;
    if (!order) return;
    try {
      const result = await api(`/api/orders/${encodeURIComponent(state.guest.slug)}/${order.id}/payment/report/`, { method: "POST", body: {} });
      state.guest.currentOrder = { ...order, payment_status: result.payment_status };
      renderGuest();
      toast(result.note, order.payment_qr_demo ? "error" : "success");
      scrollToCart();
    } catch (error) { toast(error.message, "error"); }
  }

  async function confirmPayment(id) {
    const order = state.data?.orders.find((entry) => entry.id === Number(id));
    try {
      await api(`/api/orders/${encodeURIComponent(state.business.slug)}/${id}/payment/confirm/`, { method: "POST", body: {} });
      await loadOwnerData();
      toast(`Payment confirmed for ${order?.table_code || "the table"} · ${order?.number || "order"}.`);
    } catch (error) { toast(error.message, "error"); }
  }

  async function deleteExpense(id) {
    try {
      await api(`/api/expenses/${encodeURIComponent(state.business.slug)}/${id}/`, { method: "DELETE" });
      await loadReports();
      renderOwner();
      toast("Expense removed.");
    } catch (error) { toast(error.message, "error"); }
  }

  async function removeTable(id) {
    if (!window.confirm("Remove this table from the active table list? Existing orders and records will be preserved.")) return;
    try {
      await api(`/api/tables/${encodeURIComponent(state.business.slug)}/${id}/`, { method: "DELETE" });
      document.getElementById("overlay-root").innerHTML = "";
      state.ownerFormDirty = false;
      await loadOwnerData();
      toast("Table removed. Historical orders were kept.");
    } catch (error) { toast(error.message, "error"); }
  }

  async function removeStaff(id) {
    try {
      await api(`/api/staff/${encodeURIComponent(state.business.slug)}/${id}/`, { method: "DELETE" });
      await loadReports();
      renderOwner();
      toast("Worker removed; historical salary reporting is retained.");
    } catch (error) { toast(error.message, "error"); }
  }

  async function callWaiter() {
    if (state.guest.waiterSent) return toast("The team already has your request.");
    try {
      await api(`/api/waiter-calls/${encodeURIComponent(state.guest.slug)}/`, {
        method: "POST",
        body: { table_code: state.guest.tableCode, order_id: state.guest.currentOrder?.id || null, note: "Guest requested assistance" },
      });
      state.guest.waiterSent = true;
      renderGuest();
      toast("The team has been notified.");
    } catch (error) { toast(error.message, "error"); }
  }

  function renderError(message, heading) {
    app.className = "owner-mode";
    app.innerHTML = `<main class="error-screen">${logo()}<section class="surface guest-error-card"><span class="eyebrow">WORKSPACE</span><h1>${esc(heading)}</h1><p>${esc(message)}</p><button class="button button-primary" onclick="location.reload()">Try again</button></section></main>`;
  }

  boot().catch((error) => renderError(error.message, "The service desk did not load."));
})();
