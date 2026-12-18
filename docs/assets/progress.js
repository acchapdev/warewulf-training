/* Warewulf tutorial: progress tracking UI.
 *
 * Talks to the FastAPI backend under <site root>/api. All state lives on the
 * server, keyed by learner name; the chosen learner is remembered per browser.
 */
(function () {
  "use strict";

  // Site root = where this script lives, minus "assets/progress.js" (works behind a sub-path proxy).
  var SCRIPT = document.currentScript && document.currentScript.src;
  var ROOT = SCRIPT ? SCRIPT.replace(/assets\/progress\.js(\?.*)?$/, "") : "/";
  var API = ROOT + "api";
  var LS_KEY = "wwTutorialLearner";
  var NAME_RE = /^[A-Za-z0-9][A-Za-z0-9._-]{0,31}$/;
  var STAGES = ["Firmware DHCP", "TFTP", "iPXE script", "Kernel/image/overlays", "Kernel + wwinit", "Userspace", "wwclient"];

  var state = { learner: null, manifest: null, progress: null };

  // ------------------------------------------------------------ helpers
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function el(html) {
    var t = document.createElement("template");
    t.innerHTML = html.trim();
    return t.content.firstElementChild;
  }
  // Short error text: status code, plus FastAPI's "detail" when the body is JSON.
  // Never the raw body (on a static host it is a whole HTML 404 page).
  function httpError(r, text) {
    var msg = String(r.status) + (r.statusText ? " " + r.statusText : "");
    try {
      var j = JSON.parse(text);
      if (j && j.detail) msg += ": " + (typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail));
    } catch (e) { /* not JSON */ }
    return msg;
  }
  function api(method, path, body) {
    var opts = { method: method, headers: {} };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = typeof body === "string" ? body : JSON.stringify(body);
    }
    return fetch(API + path, opts).then(function (r) {
      if (!r.ok) return r.text().then(function (t) { throw new Error(httpError(r, t)); });
      return r.status === 204 ? null : r.json();
    });
  }
  // Wrap tables the way the theme does so they pick up its table styling.
  function table(headCells, bodyRows, extraClass) {
    return '<div class="md-typeset__scrollwrap"><div class="md-typeset__table ww-tablewrap ' + (extraClass || "") + '"><table>' +
      "<thead><tr>" + headCells.map(function (h) { return "<th>" + h + "</th>"; }).join("") + "</tr></thead>" +
      "<tbody>" + bodyRows + "</tbody></table></div></div>";
  }
  function pct(n, d) { return d ? Math.round((100 * n) / d) : 0; }
  function bar(n, d) {
    return '<div class="ww-bar" title="' + n + "/" + d + '"><span style="width:' + pct(n, d) + '%"></span></div>';
  }
  function getLearner() {
    try { var v = localStorage.getItem(LS_KEY); return v && NAME_RE.test(v) ? v : null; } catch (e) { return null; }
  }
  function setLearner(name) {
    try { localStorage.setItem(LS_KEY, name); } catch (e) { /* private mode: keep in memory */ }
    state.learner = name;
  }
  function allSessions() {
    var out = [];
    (state.manifest ? state.manifest.modules : []).forEach(function (m) {
      m.sessions.forEach(function (s) { out.push(Object.assign({ module: m }, s)); });
    });
    return out;
  }
  function sessionState(s) {
    var p = state.progress || { steps: {}, sessions: {} };
    var done = s.steps.filter(function (st) { return p.steps[st.id]; }).length;
    return { stepsDone: done, stepsTotal: s.steps.length, complete: !!p.sessions[s.id] };
  }
  function flash(node, msg) {
    node.textContent = msg;
    clearTimeout(node._t);
    node._t = setTimeout(function () { node.textContent = ""; }, 2500);
  }

  // ------------------------------------------------------------ learner picker
  function learnerBadge() {
    var host = document.querySelector(".md-header__inner") || document.body;
    var badge = el('<button type="button" class="ww-badge" title="Change learner"></button>');
    badge.textContent = state.learner ? "👤 " + state.learner : "👤 Pick your name";
    badge.addEventListener("click", function () { promptLearner(); });
    host.appendChild(badge);
  }
  function promptLearner() {
    var name = window.prompt(
      "Your name for progress tracking (letters, digits, . _ - ; max 32 chars).\n" +
      "Pick an existing name to continue that learner's progress.",
      state.learner || "");
    if (name === null) return;
    name = name.trim();
    if (!NAME_RE.test(name)) { window.alert("That name isn't valid. Use letters, digits, . _ - (max 32)."); return; }
    api("POST", "/learners", { name: name }).then(function () {
      setLearner(name);
      location.reload();
    }).catch(function (e) { window.alert("Could not save learner: " + e.message); });
  }
  function renderLearnerPanel(node) {
    api("GET", "/learners").then(function (rows) {
      var opts = rows.map(function (r) {
        return '<option value="' + esc(r.name) + '"' + (r.name === state.learner ? " selected" : "") + ">" + esc(r.name) + "</option>";
      }).join("");
      node.innerHTML =
        '<div class="ww-card"><strong>Learner:</strong> ' +
        (rows.length ? '<select class="ww-learner-select"><option value="">— choose —</option>' + opts + "</select> or " : "") +
        '<button type="button" class="md-button ww-new-learner">' + (rows.length ? "add a new name" : "Pick your name") + "</button>" +
        (state.learner ? ' <span class="ww-muted">Tracking as <b>' + esc(state.learner) + "</b>.</span>" : "") +
        "</div>";
      var sel = node.querySelector(".ww-learner-select");
      if (sel) sel.addEventListener("change", function () { if (sel.value) { setLearner(sel.value); location.reload(); } });
      node.querySelector(".ww-new-learner").addEventListener("click", promptLearner);
    }).catch(apiDown.bind(null, node));
  }
  var IMAGE = "ghcr.io/acchapdev/warewulf-training:main";
  function apiDown(node, err) {
    if (/\.github\.io$/.test(location.hostname)) {
      // Static copy on GitHub Pages: there is no backend, so say so plainly.
      node.innerHTML = '<div class="admonition info"><p class="admonition-title">Progress tracking is off on this copy</p>' +
        "<p>This is the read-only GitHub Pages version of the tutorial. All the content works, but progress " +
        "tracking, the dashboard and break/fix logging need the backend, which runs in the Docker image:</p>" +
        "<pre><code>docker run -d -p 8080:8080 -v ww-data:/data " + IMAGE + "</code></pre>" +
        "<p>Then open <code>http://localhost:8080</code>.</p></div>";
      return;
    }
    node.innerHTML = '<div class="admonition warning"><p class="admonition-title">Progress API unavailable</p>' +
      "<p>The tutorial content works, but progress can't be saved. Is the container running? (" + esc(err && err.message) + ")</p></div>";
  }

  // ------------------------------------------------------------ session pages
  function renderSession(panel) {
    var sid = panel.getAttribute("data-session");
    var s = allSessions().filter(function (x) { return x.id === sid; })[0];
    if (!s) return;

    // step checkboxes
    s.steps.forEach(function (st) {
      var h = document.getElementById(st.id);
      if (!h) return;
      var cb = el('<input type="checkbox" class="ww-step-cb" aria-label="Mark step done">');
      cb.checked = !!(state.progress && state.progress.steps[st.id]);
      cb.disabled = !state.learner;
      cb.title = state.learner ? "Mark step done" : "Pick your name first (top right)";
      cb.addEventListener("change", function () {
        cb.disabled = true;
        api("PUT", "/progress/" + encodeURIComponent(state.learner) + "/steps/" + st.id, { done: cb.checked })
          .then(function () {
            if (cb.checked) state.progress.steps[st.id] = new Date().toISOString();
            else delete state.progress.steps[st.id];
            h.classList.toggle("ww-done", cb.checked);
            updateSessionSummary();
            markNav();
          })
          .catch(function (e) { cb.checked = !cb.checked; window.alert("Save failed: " + e.message); })
          .then(function () { cb.disabled = false; });
      });
      h.classList.toggle("ww-done", cb.checked);
      h.insertBefore(cb, h.firstChild);
    });

    // completion + notes panel
    panel.innerHTML =
      '<div class="ww-card ww-session-card">' +
      '<div class="ww-session-head"><span class="ww-session-summary"></span>' +
      '<button type="button" class="md-button md-button--primary ww-complete"></button></div>' +
      '<label class="ww-notes-label" for="ww-notes">Notes <span class="ww-muted">(what I did / what surprised me / open question for the current admin)</span></label>' +
      '<textarea id="ww-notes" class="ww-notes" rows="8" placeholder="Autosaved as you type…"></textarea>' +
      '<div class="ww-muted ww-notes-status"></div></div>';

    var btn = panel.querySelector(".ww-complete");
    var summary = panel.querySelector(".ww-session-summary");
    var notes = panel.querySelector(".ww-notes");
    var status = panel.querySelector(".ww-notes-status");

    function updateSessionSummary() {
      var st = sessionState(s);
      summary.innerHTML = bar(st.stepsDone, st.stepsTotal) + " " + st.stepsDone + "/" + st.stepsTotal + " steps" +
        (st.complete ? ' · <b class="ww-ok">Session complete ✓</b>' : "");
      btn.textContent = st.complete ? "Mark not complete" : "Mark session complete";
      btn.classList.toggle("md-button--primary", !st.complete);
    }
    renderSession.updateSessionSummary = updateSessionSummary;

    if (!state.learner) {
      btn.disabled = true;
      notes.disabled = true;
      notes.placeholder = "Pick your name (top right) to save notes.";
      updateSessionSummary();
      return;
    }

    btn.addEventListener("click", function () {
      var done = !state.progress.sessions[sid];
      if (done && sessionState(s).stepsDone < s.steps.length &&
          !window.confirm("Not every step is ticked. Mark the session complete anyway?")) return;
      btn.disabled = true;
      api("PUT", "/progress/" + encodeURIComponent(state.learner) + "/sessions/" + sid, { done: done })
        .then(function () {
          if (done) state.progress.sessions[sid] = new Date().toISOString();
          else delete state.progress.sessions[sid];
          updateSessionSummary();
          markNav();
        })
        .catch(function (e) { window.alert("Save failed: " + e.message); })
        .then(function () { btn.disabled = false; });
    });
    updateSessionSummary();

    api("GET", "/notes/" + encodeURIComponent(state.learner) + "/" + sid).then(function (n) {
      notes.value = n.body;
      if (n.updated_at) status.textContent = "Last saved " + new Date(n.updated_at).toLocaleString();
    });
    var timer;
    function saveNotes() {
      api("PUT", "/notes/" + encodeURIComponent(state.learner) + "/" + sid, { body: notes.value })
        .then(function () { flash(status, "Saved ✓"); })
        .catch(function (e) { status.textContent = "Save failed: " + e.message; });
    }
    notes.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(saveNotes, 800); });
    notes.addEventListener("blur", function () { clearTimeout(timer); saveNotes(); });
  }
  function updateSessionSummary() { if (renderSession.updateSessionSummary) renderSession.updateSessionSummary(); }

  // ------------------------------------------------------------ sidebar marks
  function markNav() {
    if (!state.progress) return;
    var cur = document.querySelector(".ww-session");
    var currentSession = cur ? cur.getAttribute("data-session") : null;
    var byId = {};
    allSessions().forEach(function (s) { byId[s.id] = s; });
    document.querySelectorAll("a.md-nav__link[href]").forEach(function (a) {
      var m = a.getAttribute("href").match(/(?:^|\/)(s\d\d)\/(?:index\.html)?$/);
      var sid = m ? m[1] : (a.classList.contains("md-nav__link--active") ? currentSession : null);
      if (!sid || !byId[sid]) return;
      var st = sessionState(byId[sid]);
      var mark = a.querySelector(".ww-nav-mark");
      if (!mark) { mark = el('<span class="ww-nav-mark"></span>'); a.appendChild(mark); }
      mark.className = "ww-nav-mark" + (st.complete ? " ww-ok" : "");
      mark.textContent = st.complete ? "✓" : st.stepsDone ? st.stepsDone + "/" + st.stepsTotal : "";
    });
  }

  // ------------------------------------------------------------ module index
  function renderModule(node) {
    var slug = node.getAttribute("data-module");
    var m = (state.manifest.modules || []).filter(function (x) { return x.slug === slug; })[0];
    if (!m) return;
    var rows = m.sessions.map(function (s) {
      var st = sessionState(s);
      return "<tr><td><a href='" + ROOT + s.url + "'>" + esc(s.title) + "</a></td><td>" + s.minutes + " min</td><td>" +
        bar(st.stepsDone, st.stepsTotal) + "</td><td>" + (st.complete ? '<span class="ww-ok">✓ complete</span>' : st.stepsDone + "/" + st.stepsTotal) + "</td></tr>";
    }).join("");
    node.innerHTML = state.learner
      ? table(["Session", "Time", "Progress", ""], rows)
      : '<p class="ww-muted">Pick your name (top right) to see your progress for this module.</p>';
  }

  // ------------------------------------------------------------ dashboard
  function renderDashboard(node) {
    if (!state.learner) {
      node.innerHTML = '<p class="ww-muted">Pick your name (top right) to see your dashboard.</p>';
      return;
    }
    var sessions = allSessions();
    var totalSteps = 0, doneSteps = 0, doneSessions = 0, next = null, minutesLeft = 0;
    sessions.forEach(function (s) {
      var st = sessionState(s);
      totalSteps += st.stepsTotal; doneSteps += st.stepsDone;
      if (st.complete) doneSessions++; else { minutesLeft += s.minutes; if (!next) next = s; }
    });
    var modRows = state.manifest.modules.map(function (m) {
      var t = 0, d = 0, c = 0;
      m.sessions.forEach(function (s) { var st = sessionState(s); t += st.stepsTotal; d += st.stepsDone; if (st.complete) c++; });
      return "<tr><td><a href='" + ROOT + m.url + "'>" + esc(m.title) + "</a></td><td>" + c + "/" + m.sessions.length +
        "</td><td>" + bar(d, t) + "</td><td>" + pct(d, t) + "%</td></tr>";
    }).join("");
    node.innerHTML =
      '<div class="ww-grid">' +
      '<div class="ww-card ww-stat"><div class="ww-stat-num">' + doneSessions + "/" + sessions.length + '</div><div class="ww-muted">sessions complete</div></div>' +
      '<div class="ww-card ww-stat"><div class="ww-stat-num">' + pct(doneSteps, totalSteps) + '%</div><div class="ww-muted">of steps done</div></div>' +
      '<div class="ww-card ww-stat"><div class="ww-stat-num">~' + Math.round(minutesLeft / 60) + ' h</div><div class="ww-muted">estimated remaining</div></div>' +
      "</div>" +
      (next ? '<p class="ww-next">Next up: <a class="md-button md-button--primary" href="' + ROOT + next.url + '">' + esc(next.title) + "</a></p>"
            : '<p class="ww-next ww-ok"><b>All sessions complete. Time for the Sol fact sheet. 🎉</b></p>') +
      table(["Module", "Sessions", "Progress", ""], modRows);
  }

  function renderTeam(node) {
    var total = state.manifest.totals;
    api("GET", "/learners").then(function (rows) {
      if (!rows.length) { node.innerHTML = '<p class="ww-muted">No learners yet.</p>'; return; }
      node.innerHTML = table(["Learner", "Sessions", "Steps", "Last activity"],
        rows.map(function (r) {
          return "<tr" + (r.name === state.learner ? ' class="ww-me"' : "") + "><td>" + esc(r.name) + "</td><td>" + r.sessions_done + "/" + total.sessions +
            "</td><td>" + bar(r.steps_done, total.steps) + " " + pct(r.steps_done, total.steps) + "%</td><td>" +
            (r.last_activity ? new Date(r.last_activity).toLocaleDateString() : "—") + "</td></tr>";
        }).join(""));
    }).catch(apiDown.bind(null, node));
  }

  function renderExport(node) {
    node.innerHTML =
      '<div class="ww-card">' +
      (state.learner ? '<a class="md-button md-button--primary" href="' + API + "/export/" + encodeURIComponent(state.learner) + '.md">Export my notes &amp; progress (.md)</a> ' : "") +
      '<a class="md-button" href="' + API + '/backup">Download backup (all learners, JSON)</a> ' +
      '<label class="md-button ww-restore">Restore from backup…<input type="file" accept="application/json,.json" hidden></label>' +
      ' <span class="ww-muted ww-restore-status"></span></div>';
    var input = node.querySelector(".ww-restore input");
    var status = node.querySelector(".ww-restore-status");
    input.addEventListener("change", function () {
      var f = input.files[0];
      if (!f) return;
      if (!window.confirm("Restore replaces ALL progress, notes and scoreboard entries on this server with the contents of " + f.name + ". Continue?")) { input.value = ""; return; }
      f.text().then(function (txt) { return api("POST", "/restore", txt); })
        .then(function (r) { status.textContent = "Restored: " + JSON.stringify(r.restored); setTimeout(function () { location.reload(); }, 1200); })
        .catch(function (e) { status.textContent = "Restore failed: " + e.message; })
        .then(function () { input.value = ""; });
    });
  }

  // ------------------------------------------------------------ scoreboard
  function renderBreakfixForm(node, onSaved) {
    if (!state.learner) { node.innerHTML = '<p class="ww-muted">Pick your name (top right) to log drills.</p>'; return; }
    var caseOpts = "";
    for (var i = 1; i <= 9; i++) caseOpts += "<option>" + i + "</option>";
    node.innerHTML =
      '<form class="ww-card ww-form">' +
      '<label>Case <select name="case_no">' + caseOpts + "</select></label>" +
      '<label>Minutes to diagnose <input name="minutes" type="number" min="0.5" max="600" step="0.5" required></label>' +
      '<label>Stage it failed at <select name="stage"><option value="">—</option>' +
      STAGES.map(function (s) { return "<option>" + esc(s) + "</option>"; }).join("") + "</select></label>" +
      '<label class="ww-wide">Root cause / how you found it <textarea name="root_cause" rows="2" maxlength="2000"></textarea></label>' +
      '<div><button class="md-button md-button--primary" type="submit">Log drill</button> <span class="ww-muted ww-form-status"></span></div>' +
      "</form>";
    var form = node.querySelector("form");
    var status = node.querySelector(".ww-form-status");
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var fd = new FormData(form);
      api("POST", "/breakfix", {
        learner: state.learner,
        case_no: parseInt(fd.get("case_no"), 10),
        minutes: parseFloat(fd.get("minutes")),
        stage: fd.get("stage"),
        root_cause: fd.get("root_cause"),
      }).then(function () { form.reset(); flash(status, "Logged ✓"); onSaved(); })
        .catch(function (e) { status.textContent = "Failed: " + e.message; });
    });
  }

  function renderBreakfixTable(node) {
    api("GET", "/breakfix").then(function (rows) {
      if (!rows.length) { node.innerHTML = '<p class="ww-muted">No drills logged yet.</p>'; return; }
      var best = {};
      rows.forEach(function (r) {
        var k = r.learner + "|" + r.case_no;
        if (!best[k] || r.minutes < best[k].minutes) best[k] = r;
      });
      var learners = Array.from(new Set(rows.map(function (r) { return r.learner; }))).sort();
      var head = ["Learner"];
      for (var c = 1; c <= 9; c++) head.push("#" + c);
      var grid = learners.map(function (l) {
        var tr = "<tr" + (l === state.learner ? ' class="ww-me"' : "") + "><td>" + esc(l) + "</td>";
        for (var c = 1; c <= 9; c++) {
          var b = best[l + "|" + c];
          tr += "<td>" + (b ? '<span class="' + (b.minutes <= 10 ? "ww-ok" : "ww-warn") + '">' + b.minutes + "m</span>" : "—") + "</td>";
        }
        return tr + "</tr>";
      }).join("");
      var log = rows.map(function (r) {
        return "<tr" + (r.learner === state.learner ? ' class="ww-me"' : "") + "><td>" + new Date(r.created_at).toLocaleDateString() +
          "</td><td>" + esc(r.learner) + "</td><td>" + r.case_no + "</td><td>" + r.minutes + "</td><td>" + esc(r.stage) +
          "</td><td>" + esc(r.root_cause) + "</td><td>" +
          (r.learner === state.learner ? '<button type="button" class="ww-del" data-id="' + r.id + '" title="Delete">✕</button>' : "") +
          "</td></tr>";
      }).join("");
      node.innerHTML =
        '<p class="ww-muted">Best time per case (green = under 10 min).</p>' +
        table(head, grid, "ww-grid-table") +
        "<h3>All entries</h3>" +
        table(["Date", "Learner", "Case", "Min", "Stage", "Root cause", ""], log);
      node.querySelectorAll(".ww-del").forEach(function (b) {
        b.addEventListener("click", function () {
          if (!window.confirm("Delete this entry?")) return;
          api("DELETE", "/breakfix/" + b.getAttribute("data-id")).then(function () { renderBreakfixTable(node); });
        });
      });
    }).catch(apiDown.bind(null, node));
  }

  // ------------------------------------------------------------ boot
  function init() {
    state.learner = getLearner();
    learnerBadge();
    var panels = {
      learner: document.querySelector(".ww-learner-panel"),
      session: document.querySelector(".ww-session"),
      module: document.querySelector(".ww-module"),
      dash: document.querySelector(".ww-dashboard"),
      team: document.querySelector(".ww-team"),
      exp: document.querySelector(".ww-export"),
      bfForm: document.querySelector(".ww-breakfix-form"),
      bfTable: document.querySelector(".ww-breakfix-table"),
    };
    if (panels.learner) renderLearnerPanel(panels.learner);

    var progressReq = state.learner
      ? api("GET", "/progress/" + encodeURIComponent(state.learner))
      : Promise.resolve({ steps: {}, sessions: {}, notes: [] });

    Promise.all([api("GET", "/manifest"), progressReq]).then(function (res) {
      state.manifest = res[0];
      state.progress = res[1];
      if (panels.session) renderSession(panels.session);
      if (panels.module) renderModule(panels.module);
      if (panels.dash) renderDashboard(panels.dash);
      if (panels.team) renderTeam(panels.team);
      if (panels.exp) renderExport(panels.exp);
      if (panels.bfTable) renderBreakfixTable(panels.bfTable);
      if (panels.bfForm) renderBreakfixForm(panels.bfForm, function () { renderBreakfixTable(panels.bfTable); });
      if (state.learner) markNav();
    }).catch(function (e) {
      [panels.session, panels.module, panels.dash, panels.team, panels.bfTable].forEach(function (n) { if (n) apiDown(n, e); });
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
