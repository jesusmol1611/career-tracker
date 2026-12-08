let state = {
  profile: {},
  target_roles: [],
  skills: [],
  anchor_projects: [],
  cv_versions: [],
  applications: [],
  kpis: {},
  portal_metrics: [],
  weakness_summary: [],
  interviews: [],
  radar_items: [],
  radar_new_count: 0,
};

const STATUSES = [
  "Guardada",
  "Aplicada",
  "En revisión",
  "Entrevista RRHH",
  "Prueba técnica",
  "Entrevista técnica",
  "Oferta",
  "Rechazada",
  "Descartada",
];

function esc(val) {
  return String(val ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 2800);
}

async function api(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let errText = `Error HTTP ${res.status}`;
    try {
      const data = await res.json();
      if (data.detail) errText = data.detail;
    } catch (_) {}
    throw new Error(errText);
  }
  return res.json();
}

function openModal(title, htmlContent) {
  document.getElementById("modalTitle").textContent = title;
  document.getElementById("modalBody").innerHTML = htmlContent;
  document.getElementById("modalBackdrop").classList.remove("hidden");
}

function closeModal() {
  document.getElementById("modalBackdrop").classList.add("hidden");
}

function scoreClass(score) {
  if (score >= 70) return "score-high";
  if (score >= 45) return "score-mid";
  return "score-low";
}

async function loadDashboard() {
  state = await api("/api/dashboard");
  renderKPIs();
  renderFilters();
  renderApplications();
  renderPortalMetrics();
  renderOfferSelects();
  renderInterviewSelects();
  renderWeaknessSummary();
  renderInterviews();
  renderProfile();
  renderRoles();
  renderProjects();
  updateRadarBadge(state.radar_new_count || 0);
  await loadRadarJobs();
}

function updateRadarBadge(count) {
  const badge = document.getElementById("radarBadge");
  if (!badge) return;
  if (count > 0) {
    badge.textContent = count;
    badge.classList.remove("hidden");
  } else {
    badge.classList.add("hidden");
  }
}

async function loadRadarJobs() {
  const status = document.getElementById("radarFilterStatus").value;
  const portal = document.getElementById("radarFilterPortal").value;
  const minScore = document.getElementById("radarMinScore").value || "0";
  const search = document.getElementById("radarSearch").value.trim();
  const params = new URLSearchParams({ status, portal, min_score: minScore, search });
  const data = await api(`/api/radar?${params.toString()}`);
  state.radar_items = data.items || [];
  updateRadarBadge((data.counts && data.counts.Nueva) || 0);
  renderRadarJobs();
}

function renderRadarJobs() {
  const box = document.getElementById("radarList");
  const items = state.radar_items || [];
  if (!items.length) {
    box.innerHTML =
      '<div class="empty-state">No hay vacantes en esta vista. Pulsa <strong>"Escanear Vacantes Ahora"</strong> para consultar GetOnBrd, Remotive, Jobicy y RemoteOK, o ajusta el filtro de match mínimo.</div>';
    return;
  }

  box.innerHTML = items
    .map((job) => {
      const matched = (job.matched_skills || [])
        .map((s) => `<span class="pill pill-green">${esc(s)}</span>`)
        .join("");
      const missing = (job.missing_skills || [])
        .map((s) => `<span class="pill pill-amber">${esc(s)}</span>`)
        .join("");
      const statusPill =
        job.radar_status === "Importada"
          ? '<span class="pill pill-green">En CRM</span>'
          : job.radar_status === "Descartada"
          ? '<span class="pill pill-red">Descartada</span>'
          : '<span class="pill pill-blue">Nueva</span>';

      const actionsHtml =
        job.radar_status === "Importada"
          ? `<span class="muted">Ya agregada a Postulaciones</span>`
          : `
            <button class="btn btn-primary btn-sm btn-radar-promote" data-id="${job.id}" data-status="Guardada">+ Guardar en CRM</button>
            <button class="btn btn-secondary btn-sm btn-radar-promote" data-id="${job.id}" data-status="Aplicada">Marcar Aplicada</button>
            ${
              job.radar_status !== "Descartada"
                ? `<button class="btn btn-danger btn-sm btn-radar-discard" data-id="${job.id}">Descartar</button>`
                : ""
            }
          `;

      return `
      <div class="sub-card">
        <div class="card-header" style="margin-bottom:8px;">
          <div>
            <h3>${esc(job.title)} ${statusPill}</h3>
            <div class="muted">
              <strong>${esc(job.company || "Empresa no especificada")}</strong> · ${esc(job.source_portal)} · ${esc(job.modality)} (${esc(job.location || "Remoto")})
              ${job.salary_text ? ` · ${esc(job.salary_text)}` : ""}
              ${job.published_at ? ` · Pub: ${esc(job.published_at)}` : ""}
            </div>
          </div>
          <div style="display:flex;gap:8px;align-items:center;">
            <span class="score-badge ${scoreClass(job.match_score)}">${esc(job.match_score)}%</span>
          </div>
        </div>
        <div class="muted" style="margin-bottom:6px;">
          <strong>Nivel:</strong> ${esc(job.seniority_label || "No especificado")} ·
          <strong>Rol detectado:</strong> ${esc(job.detected_role || "—")} ·
          <strong>Proyecto sugerido:</strong> ${esc(job.recommended_project || "—")} ·
          <strong>Inglés:</strong> ${esc(job.english_required)}
        </div>
        ${matched ? `<div style="margin:4px 0;"><strong>Coincide:</strong> ${matched}</div>` : ""}
        ${missing ? `<div style="margin:4px 0;"><strong>Gaps:</strong> ${missing}</div>` : ""}
        <div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
          ${job.url ? `<a class="btn btn-secondary btn-sm" href="${esc(job.url)}" target="_blank" rel="noopener">Abrir Oferta ↗</a>` : ""}
          <button class="btn btn-secondary btn-sm btn-radar-detail" data-id="${job.id}">Ver Descripción</button>
          ${actionsHtml}
        </div>
      </div>`;
    })
    .join("");
}

function renderKPIs() {
  const k = state.kpis || {};
  const total = k.total || 0;
  const submitted = k.submitted || 0;
  const passed = k.screening_passed || 0;
  const failed = k.screening_failed || 0;
  const reviewed = passed + failed;
  const passRate = reviewed > 0 ? `${Math.round((passed / reviewed) * 100)}%` : "—";

  const cards = [
    ["Oportunidades", total],
    ["Postulaciones Enviadas", submitted],
    ["Pasaron Revisión", `${passed} (${passRate})`],
    ["En Entrevistas / Prueba", k.in_interviews || 0],
    ["Match Promedio", `${k.avg_match || 0}%`],
  ];

  document.getElementById("kpiGrid").innerHTML = cards
    .map(
      ([label, val]) => `
      <div class="kpi-card">
        <div class="kpi-label">${esc(label)}</div>
        <div class="kpi-value">${esc(val)}</div>
      </div>`
    )
    .join("");
}

function renderFilters() {
  const portalSel = document.getElementById("filterPortal");
  const current = portalSel.value;
  const portals = [...new Set(state.applications.map((a) => a.source_portal).filter(Boolean))];
  portalSel.innerHTML =
    '<option value="">Todos los portales</option>' +
    portals.map((p) => `<option value="${esc(p)}">${esc(p)}</option>`).join("");
  portalSel.value = current;
}

function renderApplications() {
  const q = document.getElementById("filterSearch").value.trim().toLowerCase();
  const fStatus = document.getElementById("filterStatus").value;
  const fPortal = document.getElementById("filterPortal").value;

  const filtered = state.applications.filter((a) => {
    if (fStatus && a.status !== fStatus) return false;
    if (fPortal && a.source_portal !== fPortal) return false;
    if (q) {
      const hay = `${a.offer_title} ${a.company} ${a.target_role || ""}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  const tbody = document.getElementById("applicationsBody");
  if (!filtered.length) {
    tbody.innerHTML =
      '<tr><td colspan="8" class="muted" style="text-align:center;padding:24px;">No hay postulaciones con esos filtros. Usa la pestaña "Nueva Oferta / Matching" para agregar la primera.</td></tr>';
    return;
  }

  tbody.innerHTML = filtered
    .map((a) => {
      const statusOptions = STATUSES.map(
        (s) => `<option value="${esc(s)}" ${s === a.status ? "selected" : ""}>${esc(s)}</option>`
      ).join("");
      const screenVal = a.screening_passed === 1 ? "1" : a.screening_passed === 0 ? "0" : "";
      return `
      <tr>
        <td>
          <strong>${esc(a.offer_title)}</strong><br/>
          <span class="muted">${esc(a.company)}</span>
          ${a.url ? `<br/><a href="${esc(a.url)}" target="_blank" rel="noopener" style="color:#93c5fd;font-size:0.78rem;">Abrir oferta ↗</a>` : ""}
        </td>
        <td>
          <span>${esc(a.source_portal)}</span><br/>
          <span class="muted">${esc(a.modality)}</span>
        </td>
        <td><span class="score-badge ${scoreClass(a.match_score)}">${esc(a.match_score)}%</span></td>
        <td>
          <span class="muted">${esc(a.recommended_project || "—")}</span><br/>
          <span style="font-size:0.76rem;color:#93c5fd;">${esc(a.cv_version || "")}</span>
        </td>
        <td>
          <select class="app-status-sel" data-id="${a.application_id}">${statusOptions}</select>
        </td>
        <td>
          <select class="app-screen-sel" data-id="${a.application_id}">
            <option value="" ${screenVal === "" ? "selected" : ""}>Pendiente</option>
            <option value="1" ${screenVal === "1" ? "selected" : ""}>Sí pasó</option>
            <option value="0" ${screenVal === "0" ? "selected" : ""}>No pasó</option>
          </select>
        </td>
        <td>
          <span class="muted">Apl: ${esc(a.applied_date || "—")}</span><br/>
          <span class="muted">Act: ${esc(a.last_update_date || "—")}</span>
        </td>
        <td>
          <div style="display:flex;gap:5px;flex-wrap:wrap;">
            <button class="btn btn-secondary btn-sm btn-prep" data-id="${a.application_id}">Prompt IA</button>
            <button class="btn btn-secondary btn-sm btn-edit-app" data-id="${a.application_id}">Editar</button>
            <button class="btn btn-danger btn-sm btn-del-app" data-id="${a.application_id}">Borrar</button>
          </div>
        </td>
      </tr>`;
    })
    .join("");
}

function renderPortalMetrics() {
  const tbody = document.getElementById("portalMetricsBody");
  if (!state.portal_metrics.length) {
    tbody.innerHTML = '<tr><td colspan="6" class="muted">Sin métricas aún.</td></tr>';
    return;
  }
  tbody.innerHTML = state.portal_metrics
    .map(
      (p) => `
    <tr>
      <td><strong>${esc(p.source_portal)}</strong></td>
      <td>${esc(p.total_applications)}</td>
      <td>${esc(p.submitted_count)}</td>
      <td>${esc(p.passed_screening_count)}</td>
      <td>${esc(p.interview_stage_count)}</td>
      <td>${esc(p.avg_match_score || 0)}%</td>
    </tr>`
    )
    .join("");
}

function renderOfferSelects() {
  const sel = document.getElementById("offerCvVersion");
  sel.innerHTML =
    '<option value="">Auto según rol</option>' +
    state.cv_versions.map((cv) => `<option value="${cv.id}">${esc(cv.name)}</option>`).join("");
}

function renderInterviewSelects() {
  const sel = document.getElementById("intAppId");
  if (!state.applications.length) {
    sel.innerHTML = '<option value="">Primero registra una postulación</option>';
    return;
  }
  sel.innerHTML = state.applications
    .map((a) => `<option value="${a.application_id}">${esc(a.company)} — ${esc(a.offer_title)}</option>`)
    .join("");
  const dateInput = document.getElementById("intDate");
  if (!dateInput.value) dateInput.value = new Date().toISOString().slice(0, 10);
}

function renderWeaknessSummary() {
  const box = document.getElementById("weaknessSummaryBox");
  if (!state.weakness_summary.length) {
    box.innerHTML = '<div class="empty-state">Aún no hay evaluaciones de entrevistas importadas. Cuando importes una evaluación, aquí verás tus áreas débiles ordenadas por frecuencia.</div>';
    return;
  }
  box.innerHTML = state.weakness_summary
    .map(
      (w) => `
    <div class="sub-card" style="margin-bottom:10px;display:flex;justify-content:space-between;align-items:center;">
      <div>
        <strong>${esc(w.category)}</strong>
        <div class="muted">Apariciones: ${esc(w.occurrences)} · Alta severidad: ${esc(w.high_severity_count)}</div>
      </div>
      <span class="pill ${w.resolved_count >= w.occurrences ? "pill-green" : "pill-amber"}">
        Resueltos: ${esc(w.resolved_count)} / ${esc(w.occurrences)}
      </span>
    </div>`
    )
    .join("");
}

function renderInterviews() {
  const box = document.getElementById("interviewsList");
  if (!state.interviews.length) {
    box.innerHTML = '<div class="empty-state">No hay entrevistas registradas todavía.</div>';
    return;
  }

  box.innerHTML = state.interviews
    .map((it) => {
      const scoreBadge =
        it.overall_score !== null && it.overall_score !== undefined
          ? `<span class="score-badge ${scoreClass(it.overall_score * 10)}">${esc(it.overall_score)} / 10</span>`
          : '<span class="pill pill-blue">Pendiente de evaluar</span>';

      const strengthsHtml = (it.strengths || [])
        .map((s) => `<span class="pill pill-green">${esc(s)}</span>`)
        .join("");

      const tagsHtml = (it.weakness_tags || [])
        .map(
          (w) => `
        <label style="flex-direction:row;align-items:center;gap:8px;color:var(--text);margin-top:6px;">
          <input type="checkbox" class="weak-toggle" data-id="${w.id}" ${w.resolved ? "checked" : ""} />
          <span class="pill ${w.severity === "Alta" ? "pill-red" : "pill-amber"}">${esc(w.category)} · ${esc(w.severity)}</span>
          <span style="${w.resolved ? "text-decoration:line-through;color:var(--muted);" : ""}">${esc(w.description)}</span>
        </label>`
        )
        .join("");

      return `
      <div class="sub-card">
        <div class="card-header" style="margin-bottom:8px;">
          <div>
            <h3>${esc(it.company)} — ${esc(it.offer_title)}</h3>
            <span class="muted">${esc(it.interview_date)} · ${esc(it.round_type)} · ${esc(it.platform)} · ${esc(it.language)}</span>
          </div>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
            ${scoreBadge}
            <button class="btn btn-secondary btn-sm btn-eval-prompt" data-id="${it.id}">1. Copiar Prompt Evaluación</button>
            <button class="btn btn-primary btn-sm btn-import-eval" data-id="${it.id}">2. Pegar Evaluación JSON</button>
          </div>
        </div>
        ${it.ai_summary ? `<p style="margin:6px 0;"><strong>Resumen:</strong> ${esc(it.ai_summary)}</p>` : ""}
        ${strengthsHtml ? `<div style="margin:6px 0;"><strong>Fortalezas:</strong> ${strengthsHtml}</div>` : ""}
        ${tagsHtml ? `<div style="margin:8px 0;"><strong>Puntos débiles detectados:</strong>${tagsHtml}</div>` : ""}
        ${it.star_feedback ? `<p class="muted" style="margin:6px 0;"><strong>Feedback STAR:</strong> ${esc(it.star_feedback)}</p>` : ""}
        ${it.improvement_plan ? `<p class="muted" style="margin:6px 0;"><strong>Plan de mejora:</strong> ${esc(it.improvement_plan)}</p>` : ""}
      </div>`;
    })
    .join("");
}

function renderProfile() {
  const p = state.profile || {};
  document.getElementById("profName").value = p.full_name || "";
  document.getElementById("profHeadline").value = p.headline || "";
  document.getElementById("profSummary").value = p.summary || "";
  document.getElementById("profLocation").value = p.location || "";
  document.getElementById("profEnglish").value = p.english_level || "";
  document.getElementById("profModality").value = p.modality_preference || "";
  document.getElementById("profLinkedin").value = p.linkedin_url || "";
  document.getElementById("profGithub").value = p.github_url || "";
  document.getElementById("profPortfolio").value = p.portfolio_url || "";
}

function renderRoles() {
  document.getElementById("rolesList").innerHTML = state.target_roles
    .map(
      (r) => `
    <div class="sub-card">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <h3>#${esc(r.priority_rank)} · ${esc(r.title)}</h3>
        <span class="pill pill-blue">${esc(r.category)}</span>
      </div>
      <div class="muted" style="margin:4px 0;">Títulos alternativos: ${esc(r.alt_titles)}</div>
      <div style="font-size:0.84rem;">${esc(r.why_fit)}</div>
    </div>`
    )
    .join("");
}

function renderProjects() {
  document.getElementById("projectsGrid").innerHTML = state.anchor_projects
    .map(
      (p) => `
    <div class="sub-card">
      <div style="display:flex;justify-content:space-between;gap:8px;align-items:flex-start;">
        <div>
          <h3>${esc(p.name)}</h3>
          <div class="muted">${esc(p.organization)} · ${esc(p.role_focus)}</div>
        </div>
        <button class="btn btn-secondary btn-sm btn-edit-proj" data-id="${p.id}">Editar</button>
      </div>
      <div style="margin:8px 0;">
        ${p.stack_tags
          .split(",")
          .map((t) => `<span class="pill pill-blue">${esc(t.trim())}</span>`)
          .join("")}
      </div>
      <p style="font-size:0.85rem;margin:6px 0;">${esc(p.summary)}</p>
      ${p.impact_highlights ? `<p class="muted" style="margin:4px 0;"><strong>Impacto:</strong> ${esc(p.impact_highlights)}</p>` : ""}
    </div>`
    )
    .join("");
}

// ---------- Event Listeners ----------

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
  });
});

document.getElementById("modalClose").addEventListener("click", closeModal);
document.getElementById("modalBackdrop").addEventListener("click", (e) => {
  if (e.target.id === "modalBackdrop") closeModal();
});
document.getElementById("btnRefresh").addEventListener("click", () => loadDashboard().then(() => showToast("Datos actualizados")));

["filterSearch", "filterStatus", "filterPortal"].forEach((id) => {
  document.getElementById(id).addEventListener("input", renderApplications);
  document.getElementById(id).addEventListener("change", renderApplications);
});

document.getElementById("btnFetchUrl").addEventListener("click", async () => {
  const url = document.getElementById("offerUrl").value.trim();
  const statusEl = document.getElementById("urlFetchStatus");
  if (!url) {
    statusEl.textContent = "Ingresa una URL primero.";
    return;
  }
  statusEl.textContent = "Intentando leer la página...";
  try {
    const res = await api("/api/offers/fetch-url", {
      method: "POST",
      body: JSON.stringify({ url }),
    });
    if (res.ok) {
      if (!document.getElementById("offerTitle").value && res.page_title) {
        document.getElementById("offerTitle").value = res.page_title;
      }
      document.getElementById("offerDescription").value = res.text;
      statusEl.textContent = "Texto extraído correctamente. Revisa puesto/empresa y guarda.";
    } else {
      statusEl.textContent = res.error;
    }
  } catch (err) {
    statusEl.textContent = err.message;
  }
});

document.getElementById("offerForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const cvVal = document.getElementById("offerCvVersion").value;
  const payload = {
    url: document.getElementById("offerUrl").value,
    title: document.getElementById("offerTitle").value,
    company: document.getElementById("offerCompany").value,
    source_portal: document.getElementById("offerPortal").value,
    modality: document.getElementById("offerModality").value,
    initial_status: document.getElementById("offerStatus").value,
    location: document.getElementById("offerLocation").value,
    salary_text: document.getElementById("offerSalary").value,
    cv_version_id: cvVal ? Number(cvVal) : null,
    raw_description: document.getElementById("offerDescription").value,
    notes: document.getElementById("offerNotes").value,
  };
  try {
    const res = await api("/api/offers", { method: "POST", body: JSON.stringify(payload) });
    document.getElementById("offerForm").reset();
    document.getElementById("urlFetchStatus").textContent = "";
    const matched = (res.matched_skills || []).map((s) => `<span class="pill pill-green">${esc(s)}</span>`).join("") || '<span class="muted">Ninguna detectada</span>';
    const missing = (res.missing_skills || []).map((s) => `<span class="pill pill-amber">${esc(s)}</span>`).join("") || '<span class="muted">Sin gaps críticos detectados</span>';

    document.getElementById("analysisResultBox").innerHTML = `
      <div class="sub-card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
          <strong>Afinidad Estimada</strong>
          <span class="score-badge ${scoreClass(res.match_score)}" style="font-size:1.15rem;">${esc(res.match_score)}%</span>
        </div>
        <p style="margin:6px 0;"><strong>Rol objetivo detectado:</strong> ${esc(res.detected_role || "—")}</p>
        <p style="margin:6px 0;"><strong>Proyecto ancla recomendado:</strong> ${esc(res.recommended_project || "—")}</p>
        <p style="margin:6px 0;"><strong>Inglés detectado:</strong> ${esc(res.english_required)}</p>
        <div style="margin:10px 0;"><strong>Skills que coinciden:</strong><br/>${matched}</div>
        <div style="margin:10px 0;"><strong>Posibles gaps:</strong><br/>${missing}</div>
        <button class="btn btn-primary" onclick="openPrepPrompt(${res.application_id})">Generar Prompt para Adaptar CV</button>
      </div>`;
    await loadDashboard();
    showToast("Oferta analizada y guardada en tu CRM");
  } catch (err) {
    showToast(err.message);
  }
});

async function openPrepPrompt(appId) {
  try {
    const { prompt } = await api(`/api/applications/${appId}/prep-prompt`);
    openModal(
      "Prompt Híbrido para Preparar Postulación (Cero Tokens API)",
      `<p class="muted">Copia este prompt y pégalo en tu chat de IA favorito para ajustar tus bullets del CV y generar tu mensaje de postulación:</p>
       <textarea id="modalPromptTxt" rows="16" style="width:100%;">${esc(prompt)}</textarea>
       <div style="margin-top:10px;display:flex;gap:8px;justify-content:flex-end;">
         <button class="btn btn-primary" id="btnCopyPrompt">Copiar Prompt</button>
       </div>`
    );
    document.getElementById("btnCopyPrompt").addEventListener("click", async () => {
      await navigator.clipboard.writeText(document.getElementById("modalPromptTxt").value);
      showToast("Prompt copiado al portapapeles");
    });
  } catch (err) {
    showToast(err.message);
  }
}
window.openPrepPrompt = openPrepPrompt;

document.getElementById("applicationsBody").addEventListener("change", async (e) => {
  const id = e.target.dataset.id;
  if (!id) return;
  if (e.target.classList.contains("app-status-sel")) {
    await api(`/api/applications/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status: e.target.value }),
    });
    showToast("Estado actualizado");
    loadDashboard();
  } else if (e.target.classList.contains("app-screen-sel")) {
    const val = e.target.value === "" ? null : Number(e.target.value);
    await api(`/api/applications/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ screening_passed: val }),
    });
    showToast("Resultado de revisión guardado");
    loadDashboard();
  }
});

document.getElementById("applicationsBody").addEventListener("click", async (e) => {
  const id = e.target.dataset.id;
  if (!id) return;
  if (e.target.classList.contains("btn-prep")) {
    openPrepPrompt(id);
  } else if (e.target.classList.contains("btn-del-app")) {
    if (!confirm("¿Eliminar esta oferta y su seguimiento?")) return;
    await api(`/api/applications/${id}`, { method: "DELETE" });
    showToast("Registro eliminado");
    loadDashboard();
  } else if (e.target.classList.contains("btn-edit-app")) {
    const app = state.applications.find((a) => String(a.application_id) === String(id));
    if (!app) return;
    const cvOpts =
      '<option value="">Sin asignar</option>' +
      state.cv_versions
        .map((c) => `<option value="${c.id}" ${c.id === app.cv_version_id ? "selected" : ""}>${esc(c.name)}</option>`)
        .join("");

    openModal(
      `Editar: ${app.offer_title} (${app.company})`,
      `<form id="editAppForm" class="form-stack">
        <div class="grid-2-tight">
          <label>Versión de CV usada
            <select id="edCv">${cvOpts}</select>
          </label>
          <label>Fecha próximo seguimiento
            <input type="date" id="edFollowUp" value="${esc(app.follow_up_date || "")}" />
          </label>
        </div>
        <div class="grid-2-tight">
          <label>Etapa de descarte (si aplica)
            <input type="text" id="edRejStage" value="${esc(app.rejection_stage || "")}" placeholder="Ej. Filtro CV / Prueba técnica" />
          </label>
          <label>Motivo / Feedback recibido
            <input type="text" id="edRejReason" value="${esc(app.rejection_reason || "")}" placeholder="Ej. Pedían inglés C1 / 3 años exp." />
          </label>
        </div>
        <label>Notas generales
          <textarea id="edNotes" rows="3">${esc(app.notes || "")}</textarea>
        </label>
        <label>Notas / Ajustes hechos al CV para esta vacante
          <textarea id="edPrepNotes" rows="3">${esc(app.ai_prep_notes || "")}</textarea>
        </label>
        <button type="submit" class="btn btn-primary">Guardar Cambios</button>
      </form>`
    );

    document.getElementById("editAppForm").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const cvId = document.getElementById("edCv").value;
      await api(`/api/applications/${id}`, {
        method: "PATCH",
        body: JSON.stringify({
          cv_version_id: cvId ? Number(cvId) : null,
          follow_up_date: document.getElementById("edFollowUp").value,
          rejection_stage: document.getElementById("edRejStage").value,
          rejection_reason: document.getElementById("edRejReason").value,
          notes: document.getElementById("edNotes").value,
          ai_prep_notes: document.getElementById("edPrepNotes").value,
        }),
      });
      closeModal();
      showToast("Postulación actualizada");
      loadDashboard();
    });
  }
});

document.getElementById("interviewForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const appId = document.getElementById("intAppId").value;
  if (!appId) {
    showToast("Primero debes registrar una postulación.");
    return;
  }
  await api("/api/interviews", {
    method: "POST",
    body: JSON.stringify({
      application_id: Number(appId),
      interview_date: document.getElementById("intDate").value,
      round_type: document.getElementById("intRound").value,
      language: document.getElementById("intLang").value,
      platform: document.getElementById("intPlatform").value,
      interviewer: document.getElementById("intInterviewer").value,
      raw_transcript: document.getElementById("intTranscript").value,
      notes: document.getElementById("intNotes").value,
    }),
  });
  document.getElementById("intTranscript").value = "";
  document.getElementById("intNotes").value = "";
  showToast("Entrevista guardada. Ahora genera el prompt para evaluarla.");
  loadDashboard();
});

document.getElementById("interviewsList").addEventListener("click", async (e) => {
  const id = e.target.dataset.id;
  if (!id) return;
  if (e.target.classList.contains("btn-eval-prompt")) {
    const { prompt } = await api(`/api/interviews/${id}/eval-prompt`);
    openModal(
      "Prompt para Evaluar Entrevista (Paso 1)",
      `<p class="muted">Copia este prompt, pégalo en tu IA externa y luego pega el JSON devuelto usando el botón "2. Pegar Evaluación JSON".</p>
       <textarea id="evalPromptTxt" rows="16" style="width:100%;">${esc(prompt)}</textarea>
       <div style="margin-top:10px;display:flex;justify-content:flex-end;">
         <button class="btn btn-primary" id="btnCopyEval">Copiar Prompt</button>
       </div>`
    );
    document.getElementById("btnCopyEval").addEventListener("click", async () => {
      await navigator.clipboard.writeText(document.getElementById("evalPromptTxt").value);
      showToast("Prompt de entrevista copiado");
    });
  } else if (e.target.classList.contains("btn-import-eval")) {
    openModal(
      "Importar Evaluación JSON (Paso 2)",
      `<form id="importEvalForm" class="form-stack">
        <p class="muted">Pega aquí la respuesta JSON que te generó la IA:</p>
        <textarea id="rawJsonEval" rows="14" required placeholder='{"overall_score": 7.5, ...}'></textarea>
        <button type="submit" class="btn btn-primary">Procesar y Guardar Puntos Débiles</button>
      </form>`
    );
    document.getElementById("importEvalForm").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      try {
        await api(`/api/interviews/${id}/import-feedback`, {
          method: "POST",
          body: JSON.stringify({ raw_feedback: document.getElementById("rawJsonEval").value }),
        });
        closeModal();
        showToast("Evaluación y puntos débiles importados");
        loadDashboard();
      } catch (err) {
        showToast(err.message);
      }
    });
  }
});

document.getElementById("interviewsList").addEventListener("change", async (e) => {
  if (!e.target.classList.contains("weak-toggle")) return;
  const id = e.target.dataset.id;
  await api(`/api/weaknesses/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ resolved: e.target.checked ? 1 : 0 }),
  });
  showToast("Progreso actualizado");
  loadDashboard();
});

document.getElementById("profileForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  await api("/api/profile", {
    method: "PUT",
    body: JSON.stringify({
      full_name: document.getElementById("profName").value,
      headline: document.getElementById("profHeadline").value,
      summary: document.getElementById("profSummary").value,
      location: document.getElementById("profLocation").value,
      english_level: document.getElementById("profEnglish").value,
      modality_preference: document.getElementById("profModality").value,
      linkedin_url: document.getElementById("profLinkedin").value,
      github_url: document.getElementById("profGithub").value,
      portfolio_url: document.getElementById("profPortfolio").value,
    }),
  });
  showToast("Perfil guardado");
  loadDashboard();
});

function openProjectModal(proj = null) {
  const roleOpts = state.target_roles
    .map(
      (r) =>
        `<option value="${esc(r.title)}" ${proj && proj.role_focus === r.title ? "selected" : ""}>${esc(r.title)}</option>`
    )
    .join("");

  openModal(
    proj ? `Editar Proyecto: ${proj.name}` : "Agregar Nuevo Proyecto Ancla",
    `<form id="projModalForm" class="form-stack">
      <label>Nombre del proyecto *
        <input type="text" id="pmName" required value="${esc(proj?.name || "")}" />
      </label>
      <div class="grid-2-tight">
        <label>Empresa / Contexto
          <input type="text" id="pmOrg" value="${esc(proj?.organization || "")}" />
        </label>
        <label>Rol principal al que respalda
          <select id="pmRole">${roleOpts}</select>
        </label>
      </div>
      <label>Stack (separado por comas) *
        <input type="text" id="pmStack" required value="${esc(proj?.stack_tags || "")}" placeholder="Python, SQL, Power BI..." />
      </label>
      <label>Resumen *
        <textarea id="pmSummary" rows="3" required>${esc(proj?.summary || "")}</textarea>
      </label>
      <label>Impacto / Logros cuantificables
        <textarea id="pmImpact" rows="2">${esc(proj?.impact_highlights || "")}</textarea>
      </label>
      <button type="submit" class="btn btn-primary">Guardar Proyecto</button>
    </form>`
  );

  document.getElementById("projModalForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const body = JSON.stringify({
      name: document.getElementById("pmName").value,
      organization: document.getElementById("pmOrg").value,
      role_focus: document.getElementById("pmRole").value,
      stack_tags: document.getElementById("pmStack").value,
      summary: document.getElementById("pmSummary").value,
      impact_highlights: document.getElementById("pmImpact").value,
    });
    if (proj) {
      await api(`/api/projects/${proj.id}`, { method: "PUT", body });
    } else {
      await api("/api/projects", { method: "POST", body });
    }
    closeModal();
    showToast("Proyecto guardado");
    loadDashboard();
  });
}

document.getElementById("btnNewProject").addEventListener("click", () => openProjectModal(null));
document.getElementById("projectsGrid").addEventListener("click", (e) => {
  if (!e.target.classList.contains("btn-edit-proj")) return;
  const proj = state.anchor_projects.find((p) => String(p.id) === String(e.target.dataset.id));
  if (proj) openProjectModal(proj);
});

// ---------- Radar Automático Listeners ----------

["radarSearch", "radarFilterStatus", "radarFilterPortal", "radarMinScore"].forEach((id) => {
  document.getElementById(id).addEventListener("input", () => loadRadarJobs().catch((err) => showToast(err.message)));
  document.getElementById(id).addEventListener("change", () => loadRadarJobs().catch((err) => showToast(err.message)));
});

document.getElementById("btnScanRadar").addEventListener("click", async () => {
  const btn = document.getElementById("btnScanRadar");
  const statsEl = document.getElementById("radarScanStats");
  const sources = [...document.querySelectorAll(".radar-source:checked")].map((el) => el.value);
  if (!sources.length) {
    showToast("Selecciona al menos una fuente para escanear.");
    return;
  }

  btn.disabled = true;
  btn.textContent = "Escaneando...";
  statsEl.textContent = "Consultando portales abiertos y calculando compatibilidad local...";
  try {
    const res = await api("/api/radar/scan", {
      method: "POST",
      body: JSON.stringify({
        sources,
        exclude_senior: document.getElementById("radarExcludeSenior").checked,
        latam_or_worldwide_only: document.getElementById("radarLatamOnly").checked,
        min_score: 0,
      }),
    });

    const parts = (res.source_stats || []).map((s) =>
      s.ok
        ? `${s.source}: ${s.matched}/${s.fetched} relevantes (${s.new_saved} nuevas)`
        : `${s.source}: error (${s.error})`
    );
    statsEl.textContent = `Escaneo completado — Nuevas: ${res.new_saved} · Actualizadas: ${res.updated}. Detalle: ${parts.join(" | ")}`;
    showToast(`Radar listo: ${res.new_saved} vacantes nuevas encontradas`);
    await loadRadarJobs();
  } catch (err) {
    statsEl.textContent = `Error al escanear: ${err.message}`;
    showToast(err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Escanear Vacantes Ahora";
  }
});

document.getElementById("btnClearDiscarded").addEventListener("click", async () => {
  const res = await api("/api/radar/clear?scope=discarded", { method: "DELETE" });
  showToast(`Descartadas limpiadas (${res.deleted})`);
  loadRadarJobs();
});

document.getElementById("radarList").addEventListener("click", async (e) => {
  const id = e.target.dataset.id;
  if (!id) return;

  if (e.target.classList.contains("btn-radar-detail")) {
    const job = (state.radar_items || []).find((j) => String(j.id) === String(id));
    if (!job) return;
    openModal(
      `${job.title} — ${job.company}`,
      `<p class="muted">${esc(job.source_portal)} · ${esc(job.location)} · Inglés: ${esc(job.english_required)}</p>
       <pre style="white-space:pre-wrap;font-family:inherit;font-size:0.86rem;background:#0f172a;padding:12px;border-radius:8px;border:1px solid var(--border);">${esc(job.raw_description)}</pre>`
    );
  } else if (e.target.classList.contains("btn-radar-promote")) {
    const initialStatus = e.target.dataset.status || "Guardada";
    const res = await api(`/api/radar/${id}/promote`, {
      method: "POST",
      body: JSON.stringify({ initial_status: initialStatus }),
    });
    showToast(
      res.already_imported
        ? "Esta vacante ya estaba en tu CRM"
        : `Vacante pasada a Postulaciones como "${initialStatus}"`
    );
    await loadDashboard();
  } else if (e.target.classList.contains("btn-radar-discard")) {
    await api(`/api/radar/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ radar_status: "Descartada" }),
    });
    showToast("Vacante descartada");
    await loadRadarJobs();
  }
});

loadDashboard().catch((err) => showToast(err.message));
