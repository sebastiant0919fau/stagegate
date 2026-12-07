"use strict";
const S = {tokens: {}, uid: null, assets: [], sel: null};
const $ = (s, r = document) => r.querySelector(s);
function h(tag, attrs = {}, ...kids) {           // DOM builder: text is always textContent, never HTML
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) { if (k === "class") e.className = v; else if (k.startsWith("on")) e[k] = v; else if (v !== false && v != null) e.setAttribute(k, v === true ? "" : v); }
  for (const k of kids.flat()) if (k != null) e.append(k.nodeType ? k : document.createTextNode(k));
  return e;
}
const pill = t => h("span", {class: "pill " + t}, t.replaceAll("_", " "));
function toast(msg, kind = "") { const t = $("#toast"); t.textContent = msg; t.className = kind; t.style.display = "block"; clearTimeout(t._t); t._t = setTimeout(() => t.style.display = "none", 5000); }
async function api(method, path, body) {
  const r = await fetch(path, {method, headers: {"Content-Type": "application/json", Authorization: "Bearer " + S.tokens[S.uid]}, body: body ? JSON.stringify(body) : undefined});
  const j = await r.json();
  if (!r.ok) { toast(`${r.status} ${j.error}: ${j.message}`, "err"); throw new Error(j.message); }
  return j;
}
async function init() {
  S.tokens = await (await fetch("/api/demo/users")).json();
  const sel = $("#user"); sel.replaceChildren(...Object.keys(S.tokens).map(u => h("option", {value: u}, u)));
  S.uid = sel.value; sel.onchange = () => { S.uid = sel.value; refresh(); };
  document.querySelectorAll("[data-tab]").forEach(b => b.onclick = () => tab(b.dataset.tab));
  document.querySelectorAll("[data-adv]").forEach(b => b.onclick = async () => { const r = await (await fetch("/api/demo/advance-clock", {method: "POST", body: JSON.stringify({hours: +b.dataset.adv})})).json(); toast("Clock advanced to " + r.now, "ok"); refresh(); });
  refresh();
}
function tab(n) { document.querySelectorAll("[data-tab]").forEach(b => b.classList.toggle("on", b.dataset.tab === n)); ["assets", "register", "ops"].forEach(t => $("#tab-" + t).hidden = t !== n); if (n === "register") regForm(); if (n === "ops") ops(); }
async function refresh() {
  const me = await api("GET", "/api/me"); $("#role").textContent = me.role; $("#role").className = "pill";
  S.assets = await api("GET", "/api/assets");
  const l = $("#list"); l.replaceChildren(h("h2", {}, "Campaign assets"), ...(S.assets.length ? S.assets.map(a =>
    h("div", {class: "item" + (a.asset_id === S.sel ? " sel" : ""), onclick: () => { S.sel = a.asset_id; refresh(); }},
      h("b", {}, `#${a.asset_id} ${a.title}`), h("div", {class: "row"}, pill(a.overall_status), h("span", {class: "muted"}, a.type + " / " + a.regions.join(","))))) : [h("p", {class: "muted"}, "No assets yet. Use 'Register asset'.")]));
  if (S.sel) detail(S.assets.find(a => a.asset_id === S.sel));
}
function detail(a) {
  if (!a) return;
  const d = $("#detail"), mine = S.uid;
  const stageRows = a.stages.map(s => h("tr", {}, h("td", {}, s.stage), h("td", {}, pill(s.status)), h("td", {}, s.owner_role),
    h("td", {}, s.reviewer_id || "-", s.comment ? h("div", {class: "muted"}, s.comment) : null),
    h("td", {}, s.status === "NOT_STARTED" ? h("button", {onclick: () => setStage(a, s.stage, "IN_PROGRESS")}, "Start") : null,
      s.status === "IN_PROGRESS" ? [h("button", {class: "primary", onclick: () => setStage(a, s.stage, "COMPLETED")}, "Complete"), " ",
        h("button", {class: "danger", onclick: () => { const c = prompt("Reason for rejection (required):"); if (c !== null) setStage(a, s.stage, "REJECTED", c); }}, "Reject")] : null)));
  d.replaceChildren(...[
    h("h2", {}, `#${a.asset_id} ${a.title} `, pill(a.overall_status)),
    h("div", {class: "muted"}, `${a.type} | regions ${a.regions.join(", ")} | flags: ${Object.entries(a.content_flags).filter(([, v]) => v).map(([k]) => k).join(", ") || "none"} | revision ${a.revision}`),
    a.failsafe ? h("div", {class: "banner bad"}, "Fail-safe: the Rules Table was unavailable, so ALL stages are required.") : null,
    a.override ? h("div", {class: "banner warn"}, h("b", {}, "Director override active: "), `${a.override.approver_id} at ${a.override.overridden_at}. Reason: ${a.override.justification}`) : null,
    h("h3", {}, "Why these stages are required (rules version " + a.rules_version_used + ")"),
    h("div", {}, a.rules_fired.map(r => h("span", {class: "pill", style: "margin-right:6px"}, r.rule_id))),
    h("h3", {}, "Review stages"),
    h("table", {}, h("thead", {}, h("tr", {}, ["Stage", "Status", "Owner role", "Reviewer / comment", "Action"].map(x => h("th", {}, x)))), h("tbody", {}, stageRows)),
    h("p", {class: "muted"}, "Buttons are shown for every user on purpose, so you can try a wrong-role action and see it refused (403) and logged."),
    h("h3", {}, "Gate"),
    h("div", {class: "row"}, h("button", {class: "primary", onclick: async () => { const r = await api("POST", `/api/assets/${a.asset_id}/launch-check`); toast(r.ready ? `Ready to Launch (${r.basis})` : "BLOCKED. Missing: " + r.missing.join(", "), r.ready ? "ok" : "err"); refresh(); }}, "Request Ready to Launch"),
      h("button", {onclick: () => resubmit(a)}, "Revise & resubmit")),
    h("h3", {}, "Director override"),
    h("textarea", {id: "just", rows: 2, placeholder: "Written justification (min 15 characters)"}),
    h("div", {class: "row", style: "margin-top:6px"}, h("button", {class: "danger", onclick: async () => { await api("POST", `/api/assets/${a.asset_id}/override`, {justification: $("#just").value}); toast("Override recorded", "ok"); refresh(); }}, "Override block"),
      h("button", {onclick: () => audit(a)}, "View audit log")),
    h("div", {id: "audit"})].filter(Boolean));   // replaceChildren(null) would render the text "null"
}
async function setStage(a, st, status, comment) { await api("PATCH", `/api/assets/${a.asset_id}/stages/${st}`, {status, comment}); refresh(); }
async function resubmit(a) {
  const t = prompt("Revised title:", a.title); if (t === null) return;
  await api("POST", `/api/assets/${a.asset_id}/resubmit`, {title: t}); toast("Resubmitted; all stages reopened under the current rules", "ok"); refresh();
}
async function audit(a) {
  const ev = await api("GET", `/api/assets/${a.asset_id}/audit-log`);
  $("#audit").replaceChildren(h("h3", {}, "Audit log (append-only)"), h("table", {}, h("thead", {}, h("tr", {}, ["#", "Time (UTC)", "Event", "Actor", "Detail"].map(x => h("th", {}, x)))),
    h("tbody", {}, ev.map(e => h("tr", {}, h("td", {}, e.event_id), h("td", {}, e.timestamp.slice(0, 19)), h("td", {}, e.event_type), h("td", {}, e.actor_id), h("td", {}, e.detail || (e.after_state ? JSON.stringify(e.after_state) : "")))))));
}
function regForm() {
  const box = $("#regform"); let sug = null;
  const f = {flags: ["contains_claims", "contains_pricing", "regulated_content"]};
  box.replaceChildren(h("h2", {}, "Register a campaign asset"),
    h("label", {}, "Title"), h("input", {type: "text", id: "t", maxlength: 200}),
    h("label", {}, "Asset type"), h("select", {id: "ty"}, ["email", "paid_social", "display_ad", "landing_page", "organic_social"].map(x => h("option", {}, x))),
    h("label", {}, "Regions (comma separated codes, e.g. US, EU)"), h("input", {type: "text", id: "rg", value: "US"}),
    h("label", {}, "Content flags"), h("div", {class: "chk"}, f.flags.map(k => h("label", {}, h("input", {type: "checkbox", id: k}), " " + k.replace("_", " ")))),
    h("h3", {}, "Optional: AI suggestion (recommendation only)"),
    h("textarea", {id: "copy", rows: 3, placeholder: "Paste the asset copy here. Do not paste customer personal data."}),
    h("div", {class: "row", style: "margin-top:6px"}, h("button", {onclick: async () => {
      sug = await api("POST", "/api/assets/suggest-flags", {text: $("#copy").value});
      const out = $("#sug"); out.replaceChildren(h("div", {class: "banner ai"}, h("b", {}, sug.label), sug.available ? Object.entries(sug.flags).map(([k, v]) => h("div", {}, `${k}: ${v.suggested ? "YES" : "no"} (confidence ${v.confidence})${v.evidence.length ? " - matched: " + v.evidence.join(", ") : ""}`)) : h("div", {}, sug.note)),
        sug.available ? h("button", {onclick: () => { Object.entries(sug.flags).forEach(([k, v]) => $("#" + k).checked = v.suggested); toast("Suggestion copied into the checkboxes. Review them, then register.", "ok"); }}, "Copy suggestion into flags") : null);
    }}, "Suggest flags (AI)")),
    h("div", {id: "sug"}),
    h("div", {class: "row", style: "margin-top:12px"}, h("button", {class: "primary", onclick: async () => {
      const flags = Object.fromEntries(f.flags.map(k => [k, $("#" + k).checked]));
      const body = {title: $("#t").value, type: $("#ty").value, regions: $("#rg").value.split(",").map(s => s.trim()).filter(Boolean), flags};
      if (sug && sug.available) body.ai_suggestion = {confirmed: true, flags: Object.fromEntries(Object.entries(sug.flags).map(([k, v]) => [k, v.suggested]))};
      const a = await api("POST", "/api/assets", body);
      toast(`Registered #${a.asset_id}. Required: ${a.required_stages.join(", ")}`, "ok"); S.sel = a.asset_id; tab("assets"); refresh();
    }}, "Register (I confirm these flags)")));
}
async function ops() {
  const box = $("#ops");
  let notes = [], ver = null;
  try { notes = await api("GET", "/api/notifications"); ver = await api("GET", "/api/audit/verify"); } catch (e) { box.replaceChildren(h("h2", {}, "Operations"), h("p", {}, "This view needs the marketing_ops or marketing_director role.")); return; }
  box.replaceChildren(h("h2", {}, "Operations"),
    h("div", {class: "banner " + (ver.ok ? "ok" : "bad")}, ver.ok ? `Audit chain verified: ${ver.events_checked} events intact.` : `AUDIT CHAIN BROKEN at event ${ver.broken_at_event}`),
    h("div", {class: "row"}, h("button", {class: "primary", onclick: async () => { const r = await api("POST", "/api/admin/sweep"); toast(`Escalation sweep: ${r.length} new alert(s)`, "ok"); ops(); }}, "Run escalation sweep"), h("span", {class: "muted"}, "Alerts when a required stage is open for 48h or more. Use the demo clock buttons to age assets.")),
    h("h3", {}, "Notifications (outbox)"),
    h("table", {}, h("thead", {}, h("tr", {}, ["Time", "Kind", "Asset", "Message", "To"].map(x => h("th", {}, x)))), h("tbody", {}, notes.map(n => h("tr", {}, h("td", {}, n.created_at.slice(0, 19)), h("td", {}, n.kind), h("td", {}, n.asset_id), h("td", {}, n.message), h("td", {}, n.recipients.join(", ")))))));
}
init();
