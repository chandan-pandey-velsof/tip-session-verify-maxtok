import json
import requests
from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt


# ---------------------------------------------------------------------------
# TIP API proxy — forwards browser requests to the upstream API server,
# injecting the secret key server-side so it never reaches the browser.
# ---------------------------------------------------------------------------
@csrf_exempt
def tip_api_proxy(request, path):
    """Generic proxy: forwards any method + body + query string to TIP API."""
    url = f"{settings.TIP_API_URL}/{path}"
    headers = {
        "x-api-key": settings.TIP_API_TOKEN,
        "Content-Type": request.content_type or "application/json",
    }

    # Forward query string
    query_string = request.META.get("QUERY_STRING", "")
    if query_string:
        url = f"{url}?{query_string}"

    try:
        resp = requests.request(
            method=request.method,
            url=url,
            headers=headers,
            data=request.body if request.method not in ("GET", "HEAD") else None,
            timeout=30,
        )
        return HttpResponse(
            resp.content,
            status=resp.status_code,
            content_type=resp.headers.get("Content-Type", "application/json"),
        )
    except requests.RequestException as exc:
        return JsonResponse({"status": False, "message": str(exc)}, status=502)


# ---------------------------------------------------------------------------
# Main page view
# ---------------------------------------------------------------------------
def index(request):
    html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Patent Lookup — TriangleIP</title>
  <link rel="stylesheet" href="/static/tip_design.css" />
  <style>
    /* ── Search bar ── */
    .pl-search-wrap {
      position: relative;
      max-width: 640px;
      margin: 0 auto 2rem;
    }
    .pl-search-row {
      display: flex;
      gap: .6rem;
    }
    .pl-search-input {
      flex: 1;
      padding: .65rem 1rem;
      border: 2px solid var(--tip-border, #e2e8f0);
      border-radius: 8px;
      font-size: 1rem;
      font-family: inherit;
      color: var(--tip-text, #1a202c);
      background: #fff;
      outline: none;
      transition: border-color .2s;
    }
    .pl-search-input:focus {
      border-color: var(--tip-primary, #4f46e5);
    }

    /* ── Autocomplete dropdown ── */
    .pl-dropdown {
      display: none;
      position: absolute;
      top: calc(100% + 4px);
      left: 0;
      right: 0;
      background: #fff;
      border: 1px solid var(--tip-border, #e2e8f0);
      border-radius: 8px;
      box-shadow: 0 8px 24px rgba(0,0,0,.12);
      z-index: 999;
      overflow: hidden;
      max-height: 320px;
      overflow-y: auto;
    }
    .pl-dropdown.open { display: block; }
    .pl-dropdown-item {
      padding: .75rem 1rem;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      gap: 2px;
      border-bottom: 1px solid var(--tip-border, #f1f5f9);
      transition: background .15s;
    }
    .pl-dropdown-item:last-child { border-bottom: none; }
    .pl-dropdown-item:hover,
    .pl-dropdown-item.active { background: var(--tip-primary-light, #eef2ff); }
    .pl-dropdown-item-id {
      font-weight: 600;
      font-size: .92rem;
      color: var(--tip-primary, #4f46e5);
    }
    .pl-dropdown-item-title {
      font-size: .82rem;
      color: var(--tip-text-secondary, #64748b);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .pl-dropdown-empty {
      padding: .9rem 1rem;
      color: var(--tip-text-secondary, #64748b);
      font-size: .9rem;
      text-align: center;
    }

    /* ── Result area ── */
    #result-area { max-width: 900px; margin: 0 auto; }

    /* ── Detail grid ── */
    .pl-detail-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 1rem;
      margin-top: 1.2rem;
    }
    .pl-stat-label {
      font-size: .78rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: .05em;
      color: var(--tip-text-secondary, #64748b);
      margin-bottom: .35rem;
    }
    .pl-stat-value {
      font-size: 1.05rem;
      font-weight: 700;
      color: var(--tip-text, #1a202c);
      word-break: break-word;
    }

    /* ── Raw fields table ── */
    .pl-section-title {
      font-size: 1rem;
      font-weight: 700;
      color: var(--tip-text, #1a202c);
      margin: 1.6rem 0 .8rem;
    }

    /* ── Spinner ── */
    .pl-spinner {
      display: none;
      align-items: center;
      gap: .6rem;
      color: var(--tip-text-secondary, #64748b);
      font-size: .92rem;
      margin: 1.5rem auto;
      justify-content: center;
    }
    .pl-spinner.active { display: flex; }
    .pl-spinner-ring {
      width: 22px; height: 22px;
      border: 3px solid var(--tip-border, #e2e8f0);
      border-top-color: var(--tip-primary, #4f46e5);
      border-radius: 50%;
      animation: spin .7s linear infinite;
    }
    @keyframes spin { to { transform: rotate(360deg); } }

    /* ── Hero hint ── */
    .pl-hero-hint {
      text-align: center;
      padding: 3rem 1rem;
      color: var(--tip-text-secondary, #64748b);
    }
    .pl-hero-icon {
      font-size: 3rem;
      margin-bottom: .75rem;
      opacity: .4;
    }
    .pl-hero-hint p { font-size: .95rem; margin: .3rem 0; }

    /* ── Diagnostics ── */
    .diag-table { width: 100%; border-collapse: collapse; font-size: .82rem; }
    .diag-table th, .diag-table td {
      text-align: left;
      padding: .4rem .7rem;
      border-bottom: 1px solid var(--tip-border, #e2e8f0);
    }
    .diag-table th { font-weight: 600; color: var(--tip-text-secondary, #64748b); }
    .diag-code {
      font-family: 'SFMono-Regular', Consolas, monospace;
      font-size: .8rem;
      background: var(--tip-surface, #f8fafc);
      padding: .2rem .45rem;
      border-radius: 4px;
      color: var(--tip-primary, #4f46e5);
      word-break: break-all;
    }
    details > summary { cursor: pointer; font-weight: 600; }
    details[open] > summary { margin-bottom: .75rem; }
  </style>
</head>
<body>
  <nav class="tip-navbar">
    <a class="tip-navbar-brand" href="/">&#9651; TriangleIP</a>
  </nav>

  <div class="tip-page">
    <h1 class="tip-page-title">Patent Lookup</h1>
    <p style="text-align:center;color:var(--tip-text-secondary);margin-bottom:1.8rem;font-size:.97rem;">
      Search by application number, publication number, or patent number.
    </p>

    <!-- ── Search bar ── -->
    <div class="pl-search-wrap" id="search-wrap">
      <div class="pl-search-row">
        <input
          id="search-input"
          class="pl-search-input"
          type="text"
          placeholder="e.g. 16/687,273 or US8623891 or EP1514569A1"
          autocomplete="off"
          aria-label="Patent number search"
        />
        <button class="tip-btn tip-btn-primary" id="search-btn" onclick="doSearch()">
          Search
        </button>
      </div>
      <div class="pl-dropdown" id="suggestions-dropdown" role="listbox"></div>
    </div>

    <!-- ── Spinner ── -->
    <div class="pl-spinner" id="spinner">
      <div class="pl-spinner-ring"></div>
      <span>Fetching patent details…</span>
    </div>

    <!-- ── Result / hint area ── -->
    <div id="result-area">
      <div class="pl-hero-hint" id="hero-hint">
        <div class="pl-hero-icon">🔍</div>
        <p><strong>Enter a patent number above to get started.</strong></p>
        <p>Suggestions appear after 5 characters. Select one or press Search.</p>
      </div>
    </div>

    <!-- ── Diagnostics ── -->
    <div style="max-width:900px;margin:2.5rem auto 0;">
      <div class="tip-card">
        <details id="diag-panel">
          <summary>Diagnostics</summary>

          <!-- Request -->
          <p class="pl-stat-label" style="margin-top:.8rem;">Request</p>
          <p style="font-size:.88rem;color:var(--tip-text-secondary);">
            User request: <em>"Search a patent using patent id/number. Show suggestions as the user types (min 5 chars), then display patent details (title, assignee, status, application number) on selection."</em>
          </p>

          <!-- API calls -->
          <p class="pl-stat-label" style="margin-top:1rem;">API Calls</p>
          <ol style="font-size:.88rem;margin:0 0 0 1.2rem;padding:0;color:var(--tip-text-secondary);">
            <li><span class="diag-code">GET /tip-api/v1/patent-lookup/suggest?q=&lt;query&gt;</span> — autocomplete</li>
            <li><span class="diag-code">POST /tip-api/v1/patent-lookup/search</span> — full patent details</li>
          </ol>

          <!-- Dynamic section -->
          <div id="diag-dynamic" style="display:none;">
            <p class="pl-stat-label" style="margin-top:1rem;">Last Input Parameters</p>
            <table class="diag-table">
              <thead><tr><th>Parameter</th><th>Value</th></tr></thead>
              <tbody id="diag-inputs"></tbody>
            </table>

            <p class="pl-stat-label" style="margin-top:1rem;">Output Parameters (key response fields)</p>
            <table class="diag-table">
              <thead><tr><th>Field path</th><th>Returned value</th></tr></thead>
              <tbody id="diag-outputs"></tbody>
            </table>

            <p class="pl-stat-label" style="margin-top:1rem;">Field → UI Mapping</p>
            <table class="diag-table">
              <thead><tr><th>Response field</th><th>UI element</th></tr></thead>
              <tbody>
                <tr><td class="diag-code">data.application.invention_title</td><td>Invention Title card</td></tr>
                <tr><td class="diag-code">data.application.applicants[0].name</td><td>Assignee card</td></tr>
                <tr><td class="diag-code">data.application.app_status / status</td><td>Status badge</td></tr>
                <tr><td class="diag-code">data.application_number</td><td>Application Number card</td></tr>
                <tr><td class="diag-code">data.application.filing_date</td><td>Filing Date card</td></tr>
                <tr><td class="diag-code">data.application.patent_number</td><td>Patent Number card</td></tr>
                <tr><td class="diag-code">data.application.examiner_name</td><td>Examiner card</td></tr>
                <tr><td class="diag-code">data.application.group_art_unit</td><td>Art Unit card</td></tr>
                <tr><td class="diag-code">data.jurisdiction</td><td>Jurisdiction badge</td></tr>
                <tr><td class="diag-code">data.quota.remaining</td><td>Quota remaining (diagnostics)</td></tr>
              </tbody>
            </table>
          </div>
        </details>
      </div>
    </div><!-- /diagnostics -->
  </div><!-- /tip-page -->

  <script>
  /* ═══════════════════════════════════════════════════════════════════
     State
  ═══════════════════════════════════════════════════════════════════ */
  const input      = document.getElementById('search-input');
  const dropdown   = document.getElementById('suggestions-dropdown');
  const resultArea = document.getElementById('result-area');
  const heroHint   = document.getElementById('hero-hint');
  const spinner    = document.getElementById('spinner');

  let suggestTimer  = null;
  let currentQuery  = '';
  let selectedItem  = null;   // {id, display, type}
  let activeIdx     = -1;
  let suggestionItems = [];

  /* ═══════════════════════════════════════════════════════════════════
     Autocomplete — suggest
  ═══════════════════════════════════════════════════════════════════ */
  input.addEventListener('input', () => {
    const q = input.value.trim();
    clearTimeout(suggestTimer);
    if (q.length < 5) { closeDropdown(); return; }
    suggestTimer = setTimeout(() => fetchSuggestions(q), 280);
  });

  input.addEventListener('keydown', e => {
    if (!dropdown.classList.contains('open')) {
      if (e.key === 'Enter') doSearch();
      return;
    }
    if (e.key === 'ArrowDown') { e.preventDefault(); moveActive(1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); moveActive(-1); }
    else if (e.key === 'Enter')  { e.preventDefault(); selectActive(); }
    else if (e.key === 'Escape') { closeDropdown(); }
  });

  document.addEventListener('click', e => {
    if (!document.getElementById('search-wrap').contains(e.target)) closeDropdown();
  });

  async function fetchSuggestions(q) {
    currentQuery = q;
    try {
      const res  = await fetch(`/tip-api/v1/patent-lookup/suggest?q=${encodeURIComponent(q)}`);
      const json = await res.json();
      if (q !== currentQuery) return;   // stale response
      if (!json.status || !json.data || !json.data.results) {
        renderDropdownEmpty('No suggestions found.');
        return;
      }
      renderDropdown(json.data.results);
    } catch(err) {
      renderDropdownEmpty('Suggestion service unavailable.');
    }
  }

  function renderDropdown(items) {
    suggestionItems = items;
    activeIdx = -1;
    if (!items.length) { renderDropdownEmpty('No matches found.'); return; }
    dropdown.innerHTML = items.map((it, i) => `
      <div class="pl-dropdown-item" data-idx="${i}" role="option"
           onmousedown="selectByIdx(${i})">
        <span class="pl-dropdown-item-id">${escHtml(it.display || it.id)}</span>
        <span class="pl-dropdown-item-title">${escHtml(it.title || '')}</span>
      </div>
    `).join('');
    dropdown.classList.add('open');
  }

  function renderDropdownEmpty(msg) {
    suggestionItems = [];
    activeIdx = -1;
    dropdown.innerHTML = `<div class="pl-dropdown-empty">${escHtml(msg)}</div>`;
    dropdown.classList.add('open');
  }

  function closeDropdown() {
    dropdown.classList.remove('open');
    dropdown.innerHTML = '';
    suggestionItems = [];
    activeIdx = -1;
  }

  function moveActive(dir) {
    const items = dropdown.querySelectorAll('.pl-dropdown-item');
    if (!items.length) return;
    items[activeIdx]?.classList.remove('active');
    activeIdx = Math.max(0, Math.min(items.length - 1, activeIdx + dir));
    items[activeIdx].classList.add('active');
    items[activeIdx].scrollIntoView({ block: 'nearest' });
  }

  function selectActive() {
    if (activeIdx >= 0 && activeIdx < suggestionItems.length) {
      selectByIdx(activeIdx);
    } else {
      doSearch();
    }
  }

  function selectByIdx(i) {
    const it = suggestionItems[i];
    if (!it) return;
    selectedItem = it;
    input.value = it.display || it.id;
    closeDropdown();
    fetchPatentDetails(it.id, it.type);
  }

  /* ═══════════════════════════════════════════════════════════════════
     Search — called by button OR Enter with no suggestion selected
  ═══════════════════════════════════════════════════════════════════ */
  function doSearch() {
    const q = input.value.trim();
    if (!q) return;
    closeDropdown();
    fetchPatentDetails(q, null);
  }

  /* ═══════════════════════════════════════════════════════════════════
     Fetch patent details
  ═══════════════════════════════════════════════════════════════════ */
  async function fetchPatentDetails(query, searchType) {
    heroHint.style.display = 'none';
    resultArea.innerHTML   = '';
    spinner.classList.add('active');

    const body = { query };
    if (searchType) body.search_type = searchType;

    try {
      const res  = await fetch('/tip-api/v1/patent-lookup/search', {
        method : 'POST',
        headers: { 'Content-Type': 'application/json' },
        body   : JSON.stringify(body),
      });
      const json = await res.json();
      spinner.classList.remove('active');

      if (!json.status) {
        renderError(json.message || 'Patent not found or API error.');
        updateDiagnostics(body, json, false);
        return;
      }
      renderPatent(json.data, query);
      updateDiagnostics(body, json, true);
    } catch(err) {
      spinner.classList.remove('active');
      renderError('Network error — could not reach the TIP API: ' + err.message);
      updateDiagnostics(body, { error: err.message }, false);
    }
  }

  /* ═══════════════════════════════════════════════════════════════════
     Render patent result cards
  ═══════════════════════════════════════════════════════════════════ */
  function renderPatent(data, rawQuery) {
    const app  = data.application || {};
    const quot = data.quota       || {};

    // ── derived fields ─────────────────────────────────────────────
    const title       = app.invention_title
                     || app.title
                     || '—';

    // Assignee — try multiple response shapes
    let assignee = '—';
    if (app.applicants && app.applicants.length) {
      assignee = app.applicants.map(a => a.name || a).filter(Boolean).join('; ');
    } else if (app.assigneeName) {
      assignee = app.assigneeName;
    } else if (app.assignee) {
      assignee = typeof app.assignee === 'string' ? app.assignee : (app.assignee.name || '—');
    }

    const statusRaw  = app.app_status || app.status || data.status || '—';
    const appNum     = data.application_number || app.application_number || rawQuery;
    const filingDate = app.filing_date || '—';
    const patentNum  = app.patent_number || app.patent_num || data.patent_number || '—';
    const examiner   = app.examiner_name || app.examiner || '—';
    const artUnit    = app.group_art_unit || app.art_unit || app.gau || '—';
    const juris      = (data.jurisdiction || '').toUpperCase() || '—';
    const inventors  = app.inventors || app.inventor || '—';
    const entitySize = app.entity_size || '—';

    // Status badge colour
    const statusTag  = statusBadge(statusRaw);

    // Quota pill
    const quotaHtml  = quot.remaining != null
      ? `<span class="tip-tag tip-tag-default" style="margin-left:auto;font-size:.75rem;">
           Quota remaining: ${quot.remaining} / ${quot.limit}
         </span>`
      : '';

    resultArea.innerHTML = `
      <!-- ── Header card ── -->
      <div class="tip-card" style="margin-bottom:1.2rem;">
        <div style="display:flex;align-items:flex-start;gap:.75rem;flex-wrap:wrap;">
          <div style="flex:1;min-width:0;">
            <p class="pl-stat-label">Invention Title</p>
            <h2 class="tip-card-value" style="font-size:1.25rem;line-height:1.4;margin:0 0 .6rem;">
              ${escHtml(title)}
            </h2>
            <div style="display:flex;flex-wrap:wrap;gap:.5rem;align-items:center;">
              ${statusTag}
              <span class="tip-tag tip-tag-primary">${escHtml(juris)}</span>
              ${quotaHtml}
            </div>
          </div>
        </div>
      </div>

      <!-- ── Key stat tiles ── -->
      <div class="tip-stats-row" style="margin-bottom:1.2rem;">
        ${statCard('Application Number', appNum)}
        ${statCard('Patent Number', patentNum)}
        ${statCard('Filing Date', filingDate)}
        ${statCard('Assignee', assignee)}
      </div>

      <div class="tip-stats-row" style="margin-bottom:1.2rem;">
        ${statCard('Examiner', examiner)}
        ${statCard('Art Unit', artUnit)}
        ${statCard('Entity Size', entitySize)}
        ${statCard('Inventors', inventors, true)}
      </div>

      <!-- ── All application fields ── -->
      ${renderAppTable(app, data)}
    `;
  }

  function statCard(label, value, wide) {
    return `
      <div class="tip-card" style="${wide ? 'grid-column:span 2;' : ''}">
        <p class="pl-stat-label">${escHtml(label)}</p>
        <div class="pl-stat-value">${escHtml(String(value || '—'))}</div>
      </div>`;
  }

  function statusBadge(s) {
    const lower = (s || '').toLowerCase();
    let cls = 'tip-tag-default';
    if (lower.includes('patent') || lower.includes('grant') || lower.includes('issued'))
      cls = 'tip-tag-success';
    else if (lower.includes('pend') || lower.includes('process'))
      cls = 'tip-tag-warning';
    else if (lower.includes('aband') || lower.includes('expire'))
      cls = 'tip-tag-error';
    return `<span class="tip-tag ${cls}">${escHtml(s)}</span>`;
  }

  function renderAppTable(app, data) {
    // Flatten all top-level data fields + application fields into a table
    const rows = [];

    const addSection = (obj, prefix) => {
      Object.entries(obj || {}).forEach(([k, v]) => {
        if (v === null || v === undefined || v === '') return;
        if (typeof v === 'object' && !Array.isArray(v)) return; // skip nested objects
        const display = Array.isArray(v) ? v.join('; ') : String(v);
        rows.push([prefix ? `${prefix}.${k}` : k, display]);
      });
    };

    // top-level data fields (excluding 'application' object and 'quota')
    const topLevel = Object.fromEntries(
      Object.entries(data).filter(([k]) => k !== 'application' && k !== 'quota')
    );
    addSection(topLevel, 'data');
    addSection(app, 'application');

    if (!rows.length) return '';

    return `
      <div class="tip-card" style="margin-top:1.2rem;">
        <p class="pl-section-title">All Returned Fields</p>
        <div class="tip-table-wrap">
          <table class="tip-table">
            <thead>
              <tr><th>Field</th><th>Value</th></tr>
            </thead>
            <tbody>
              ${rows.map(([k, v]) => `
                <tr>
                  <td><code class="diag-code">${escHtml(k)}</code></td>
                  <td style="word-break:break-word;">${escHtml(v)}</td>
                </tr>`).join('')}
            </tbody>
          </table>
        </div>
      </div>`;
  }

  /* ═══════════════════════════════════════════════════════════════════
     Error card
  ═══════════════════════════════════════════════════════════════════ */
  function renderError(msg) {
    resultArea.innerHTML = `
      <div class="tip-card" style="border-left:4px solid var(--tip-error,#ef4444);max-width:640px;margin:0 auto;">
        <p class="pl-stat-label" style="color:var(--tip-error,#ef4444);">Error</p>
        <p style="margin:0;color:var(--tip-text-secondary);">${escHtml(msg)}</p>
      </div>`;
  }

  /* ═══════════════════════════════════════════════════════════════════
     Diagnostics update
  ═══════════════════════════════════════════════════════════════════ */
  function updateDiagnostics(inputBody, responseJson, success) {
    const diagDynamic = document.getElementById('diag-dynamic');
    const diagInputs  = document.getElementById('diag-inputs');
    const diagOutputs = document.getElementById('diag-outputs');
    diagDynamic.style.display = 'block';

    // Inputs
    diagInputs.innerHTML = Object.entries(inputBody).map(([k, v]) => `
      <tr><td class="diag-code">${escHtml(k)}</td>
          <td class="diag-code">${escHtml(String(v))}</td></tr>
    `).join('');

    // Outputs
    const data = responseJson.data || {};
    const app  = data.application || {};
    const quot = data.quota || {};

    const outputs = [
      ['status',                               responseJson.status],
      ['message',                              responseJson.message || '—'],
      ['data.jurisdiction',                    data.jurisdiction || '—'],
      ['data.application_number',              data.application_number || '—'],
      ['data.application.invention_title',     app.invention_title || app.title || '—'],
      ['data.application.app_status',          app.app_status || app.status || '—'],
      ['data.application.filing_date',         app.filing_date || '—'],
      ['data.application.patent_number',       app.patent_number || '—'],
      ['data.application.examiner_name',       app.examiner_name || '—'],
      ['data.application.group_art_unit',      app.group_art_unit || '—'],
      ['data.quota.remaining',                 quot.remaining != null ? quot.remaining : '—'],
    ];

    diagOutputs.innerHTML = outputs.map(([field, val]) => `
      <tr><td class="diag-code">${escHtml(field)}</td>
          <td style="font-size:.82rem;">${escHtml(String(val))}</td></tr>
    `).join('');
  }

  /* ═══════════════════════════════════════════════════════════════════
     Utility
  ═══════════════════════════════════════════════════════════════════ */
  function escHtml(str) {
    return String(str ?? '')
      .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
      .replace(/"/g,'&quot;').replace(/'/g,'&#39;');
  }
  </script>
</body>
</html>"""
    return HttpResponse(html, content_type="text/html")
