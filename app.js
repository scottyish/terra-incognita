import { Niivue, SLICE_TYPE, SHOW_RENDER, MULTIPLANAR_TYPE } from "./lib/niivue.js";

const HEMI = { l: "left", r: "right", lr: "midline", "3": "", "4": "" };

// ---------- helpers ----------
const getJSON = (u) => fetch(u).then((r) => r.json());
const getGz = (u) => fetch(u)
  .then((r) => new Response(r.body.pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());

function hsl2rgb(h, s, l) {
  const k = (n) => (n + h / 30) % 12, a = s * Math.min(l, 1 - l);
  const f = (n) => l - a * Math.max(-1, Math.min(k(n) - 3, 9 - k(n), 1));
  return [f(0), f(8), f(4)].map((v) => Math.round(v * 255));
}
const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
};

// ---------- load data ----------
const [mMeta, mInfo, mBuf, jMeta, jFam, jBuf, dark] = await Promise.all([
  getJSON("data/subcortex_meta.json"),
  getJSON("data/structures.json"),
  getGz("data/subcortex_prob.bin.gz"),
  getJSON("data/julich_meta.json"),
  getJSON("data/julich_families.json"),
  getGz("data/julich_prob.bin.gz"),
  getJSON("data/darkmatter.json"),
]);
// Dark matter: paper counts per catalogue structure, and per atlas label key.
const darkByKey = new Map();
for (const d of dark.structures) for (const k of d.atlas_keys || []) darkByKey.set(k, d);
const LOG_MAX = Math.log10(50000);
function studiedColour(papers) {
  // Few papers: hot pink; middle: amber; many papers: muted blue.
  const t = Math.min(1, Math.log10((papers || 0) + 1) / LOG_MAX);
  const stops = [[255, 70, 190], [250, 170, 60], [70, 95, 140]];
  const [a, b, u] = t < 0.5 ? [stops[0], stops[1], t / 0.5] : [stops[1], stops[2], (t - 0.5) / 0.5];
  return [0, 1, 2].map((i) => Math.round(a[i] + (b[i] - a[i]) * u));
}
let colourMode = "atlas";
const families = jFam.families.map(([re, group, summary]) => ({ re: new RegExp(re), group, summary }));

// Each atlas: its labels (with key, displayName, group, summary, colour) and a probability lookup.
function makeAtlas({ id, short, meta, data, describe, colourKey }) {
  const [nx, ny, nz] = meta.crop_shape;
  const plane = nx * ny * nz;
  const A = meta.affine;
  const byIndex = new Map();
  const keys = [...new Set(meta.labels.map(colourKey))];
  const colourOf = {};
  keys.forEach((k, i) => { colourOf[k] = hsl2rgb((i * 137.508 + (id === "julich" ? 40 : 0)) % 360, 0.6, 0.55); });
  for (const l of meta.labels) {
    const d = describe(l);
    const h = HEMI[l.hemi];
    Object.assign(l, d, {
      atlas: id,
      key: id + ":" + colourKey(l),
      displayName: h ? `${d.title} (${h})` : d.title,
      colour: d.colour || colourOf[colourKey(l)],
    });
    byIndex.set(l.index, l);
  }
  function lookup(mm) {
    const v = [0, 1, 2].map((r) => Math.round((mm[r] - A[r][3]) / A[r][r]));
    const i = v[0] - meta.crop_lo[0], j = v[1] - meta.crop_lo[1], k = v[2] - meta.crop_lo[2];
    if (i < 0 || j < 0 || k < 0 || i >= nx || j >= ny || k >= nz) return [];
    const o = (i * ny + j) * nz + k;
    const out = [];
    for (const [lp, pp] of [[0, 1], [2, 3]]) {
      const lab = data[lp * plane + o], pct = data[pp * plane + o];
      if (lab && pct) out.push({ label: byIndex.get(lab), pct });
    }
    return out;
  }
  return { id, short, meta, labels: meta.labels, lookup };
}

const massp = makeAtlas({
  id: "massp", short: "MASSP 2.0",
  meta: mMeta, data: new Uint8Array(mBuf), colourKey: (l) => l.acronym,
  describe: (l) => {
    const d = mInfo[l.acronym] || {};
    return { title: l.name, group: d.group || "Other", summary: d.summary || "",
      colour: l.acronym === "vent" ? [90, 110, 140] : undefined };
  },
});
const julich = makeAtlas({
  id: "julich", short: "Julich-Brain",
  meta: jMeta, data: new Uint16Array(jBuf), colourKey: (l) => l.label,
  describe: (l) => {
    const f = families.find((x) => x.re.test(l.name)) || { group: "Other", summary: "" };
    return { title: l.name, group: f.group, summary: f.summary };
  },
});
const atlases = [julich, massp];

// ---------- viewer ----------
const nv = new Niivue({
  backColor: [0.06, 0.07, 0.09, 1],
  show3Dcrosshair: true,
  isColorbar: false,
  dragAndDropEnabled: false,
  multiplanarShowRender: SHOW_RENDER.ALWAYS,
  multiplanarLayout: MULTIPLANAR_TYPE.GRID,
  isOrientCube: true,
  clipPlaneColor: [0, 0, 0, 0],
});
await nv.attachTo("gl");
await nv.loadVolumes([
  { url: "data/template.nii.gz", colormap: "gray" },
  { url: "data/subcortex_labels.nii.gz", opacity: 0.75, ignoreZeroVoxels: true },
  { url: "data/julich_labels.nii.gz", opacity: 0.45, ignoreZeroVoxels: true },
  { url: "data/julich_subcortex_labels.nii.gz", opacity: 0, ignoreZeroVoxels: true },
]);
nv.setSliceType(SLICE_TYPE.MULTIPLANAR);
const layer = { massp: 1, julich: 2 };
const layerOpacity = { julich: 0.45, massp: 0.75 };
const layerOn = { julich: true, massp: true };

let selected = null; // label key, e.g. "julich:Area-44"

function applyLut(atlas, volumeIndex = layer[atlas.id]) {
  // The MASSP display volume holds label indices; the Julich one holds area numbers
  // (one per area, shared by both hemispheres).
  const entries = new Map();
  for (const l of atlas.labels) {
    const idx = atlas.id === "julich" ? l.area_number : l.index;
    if (!entries.has(idx)) entries.set(idx, { l, name: atlas.id === "julich" ? l.title : l.displayName });
  }
  // Unused values below the first label stay transparent (see julich_meta.json label_volume_note).
  const first = Math.min(...entries.keys());
  const R = [], G = [], B = [], Al = [], I = [], names = [];
  for (let i = 0; i < first; i++) { R.push(0); G.push(0); B.push(0); Al.push(0); I.push(i); names.push(""); }
  let max = 0;
  for (const [idx, { l, name }] of [...entries].sort((a, b) => a[0] - b[0])) {
    let c = l.colour, a = 255;
    if (l.acronym === "vent") a = 50;
    else if (["ic", "fx", "ac", "pc"].includes(l.acronym)) a = 110;
    if (colourMode === "dark") {
      const d = darkByKey.get(l.key);
      if (d) c = studiedColour(d.papers);
      else a = 0; // cortex and structures outside the catalogue are hidden
    }
    R.push(c[0]); G.push(c[1]); B.push(c[2]);
    if (selected) a = selected === l.key ? 255 : 0;
    Al.push(a); I.push(idx); names.push(name);
    max = Math.max(max, idx);
  }
  nv.volumes[volumeIndex].setColormapLabel({ R, G, B, A: Al, I, labels: names, min: 0, max });
}
function refreshLayers() {
  scheduleHash();
  for (const a of atlases) {
    applyLut(a);
    const sel = selected && selected.startsWith(a.id + ":");
    const on = layerOn[a.id] || sel;
    nv.volumes[layer[a.id]].opacity = on ? (sel ? Math.max(layerOpacity[a.id], 0.8) : layerOpacity[a.id]) : 0;
  }
  // Julich subcortical nuclei sit on top of MASSP; shown only in the "how well studied" mode
  // or when one of them is selected.
  applyLut(julich, 3);
  const jSel = selected && selected.startsWith("julich:");
  nv.volumes[3].opacity = colourMode === "dark" || jSel ? 0.9 : 0;
  nv.updateGLVolume();
}
refreshLayers();

function setClip(on) { nv.setClipPlane(on ? [0.05, 180, 30] : [2, 0, 0]); }
setClip(true);

// ---------- info panel ----------
const infoCoords = document.getElementById("info-coords");
const infoBody = document.getElementById("info-body");
let lastKey = null;

function hitsAt(mm) {
  return atlases.flatMap((a) => a.lookup(mm).map((h) => ({ ...h, atlas: a })))
    .sort((a, b) => (b.label.key === selected) - (a.label.key === selected) || b.pct - a.pct);
}
// The info panel always describes the spot under the red cross (set by clicking, tapping,
// dragging, scrolling or searching). Hovering only shows a small label next to the pointer.
function showInfo(mm) {
  if (!mm || mm.some((v) => !Number.isFinite(v))) return;
  infoCoords.textContent = `MNI x ${mm[0].toFixed(0)}, y ${mm[1].toFixed(0)}, z ${mm[2].toFixed(0)} mm`;
  lastMM = mm; scheduleHash();
  document.getElementById("share-link").hidden = false;
  const hits = hitsAt(mm);
  const key = hits.map((h) => h.label.key + h.label.hemi + h.pct).join(",");
  if (key === lastKey) return;
  lastKey = key;
  infoBody.innerHTML = "";
  if (!hits.length) {
    infoBody.append(el("p", "muted", "No mapped area at this spot."));
    return;
  }
  const top = hits[0];
  infoBody.append(
    el("h2", "", top.label.displayName),
    el("div", "group-name", top.label.group),
    el("div", "prob", `${top.pct}% probability`),
  );
  const bar = el("div", "bar"); const fill = el("span"); fill.style.width = top.pct + "%"; bar.append(fill);
  infoBody.append(bar, el("div", "muted small", `${top.atlas.short}: share of the atlas brains in which this spot belonged to this area.`));
  if (top.label.summary) infoBody.append(el("p", "", top.label.summary));
  const dm = darkByKey.get(top.label.key);
  if (dm && dm.papers != null) {
    const p = el("p", "small");
    const a = el("a", "", `${dm.papers.toLocaleString()} PubMed papers`);
    a.href = dm.pubmed_url; a.target = "_blank"; a.rel = "noopener";
    p.append("How well studied: ", a, " mention it by name.");
    infoBody.append(p);
  }
  const others = hits.slice(1, 4);
  if (others.length) {
    infoBody.append(el("div", "alt-title", "Other possibilities here"));
    const ul = el("ul", "alt-list");
    for (const h of others) ul.append(el("li", "", `${h.label.displayName}: ${h.pct}% (${h.atlas.short})`));
    infoBody.append(ul);
  }
}
nv.onLocationChange = (data) => showInfo(data.mm);

const canvas = document.getElementById("gl");
function mmAt(clientX, clientY) {
  const rect = canvas.getBoundingClientRect();
  const dpr = nv.uiData?.dpr || window.devicePixelRatio || 1;
  try {
    const mm = nv.screenXY2mm((clientX - rect.left) * dpr, (clientY - rect.top) * dpr);
    if (mm && mm[3] >= 0) return [mm[0], mm[1], mm[2]];
  } catch (_) { /* 3D tile */ }
  return null;
}
const hoverTip = document.getElementById("hover-tip");
const wrap = document.getElementById("viewer-wrap");
function hideTip() { hoverTip.hidden = true; }
canvas.addEventListener("mousemove", (e) => {
  const mm = mmAt(e.clientX, e.clientY);
  const hits = mm ? hitsAt(mm) : [];
  if (!hits.length) return hideTip();
  const h = hits[0];
  hoverTip.replaceChildren(el("b", "", h.label.displayName), el("span", "", ` ${h.pct}%`));
  hoverTip.hidden = false;
  const r = wrap.getBoundingClientRect();
  let x = e.clientX - r.left + 14, y = e.clientY - r.top + 14;
  if (x + hoverTip.offsetWidth > r.width - 4) x = e.clientX - r.left - hoverTip.offsetWidth - 10;
  if (y + hoverTip.offsetHeight > r.height - 4) y = e.clientY - r.top - hoverTip.offsetHeight - 10;
  hoverTip.style.transform = `translate(${x}px, ${y}px)`;
});
canvas.addEventListener("mouseleave", hideTip);
canvas.addEventListener("mousedown", hideTip);
// Touch screens have no hover: a short one-finger tap on a slice shows that spot and moves the slices there.
let tapStart = null;
canvas.addEventListener("touchstart", (e) => {
  tapStart = e.touches.length === 1 ? { x: e.touches[0].clientX, y: e.touches[0].clientY, t: Date.now() } : null;
}, { passive: true });
canvas.addEventListener("touchend", (e) => {
  const t = e.changedTouches[0];
  if (!tapStart || !t || Date.now() - tapStart.t > 400 || Math.hypot(t.clientX - tapStart.x, t.clientY - tapStart.y) > 10) return;
  const mm = mmAt(t.clientX, t.clientY);
  if (!mm) return;
  nv.scene.crosshairPos = nv.mm2frac(mm);
  nv.drawScene();
  showInfo(mm);
});

// ---------- sidebar ----------
const list = document.getElementById("structure-list");
const search = document.getElementById("search");

function moveTo(l) {
  if (!l.centroid_mm) return;
  nv.scene.crosshairPos = nv.mm2frac(l.centroid_mm);
  nv.drawScene();
  showInfo(l.centroid_mm);
}

function renderList() {
  const q = search.value.trim().toLowerCase();
  list.innerHTML = "";
  for (const a of [massp, julich]) {
    const groups = {};
    for (const l of a.labels) {
      if (q && !(l.name + " " + (l.acronym || l.label) + " " + l.group).toLowerCase().includes(q)) continue;
      (groups[l.group] ||= []).push(l);
    }
    const gs = Object.keys(groups).sort();
    if (!gs.length) continue;
    list.append(el("li", "atlas-head", a.short));
    for (const g of gs) {
      list.append(el("li", "group", g));
      for (const l of groups[g]) {
        const li = el("li");
        if (selected === l.key) li.classList.add("selected");
        const sw = el("span", "swatch"); sw.style.background = `rgb(${l.colour.join(",")})`;
        li.append(sw, el("span", "", l.displayName));
        li.addEventListener("click", () => { selected = l.key; refreshLayers(); renderList(); moveTo(l); });
        list.append(li);
      }
    }
  }
}
search.addEventListener("input", renderList);
renderList();

document.getElementById("clear-selection").addEventListener("click", () => {
  selected = null; refreshLayers(); renderList();
});

const views = { multi: SLICE_TYPE.MULTIPLANAR, render: SLICE_TYPE.RENDER, axial: SLICE_TYPE.AXIAL,
  coronal: SLICE_TYPE.CORONAL, sagittal: SLICE_TYPE.SAGITTAL };
document.getElementById("view-buttons").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  document.querySelectorAll("#view-buttons button").forEach((x) => x.classList.toggle("active", x === b));
  nv.setSliceType(views[b.dataset.view]);
});
document.getElementById("toggle-clip").addEventListener("change", (e) => setClip(e.target.checked));
document.getElementById("toggle-cortex").addEventListener("change", (e) => { layerOn.julich = e.target.checked; refreshLayers(); });
document.getElementById("toggle-subcortex").addEventListener("change", (e) => { layerOn.massp = e.target.checked; refreshLayers(); });
document.getElementById("opacity").addEventListener("input", (e) => {
  const v = e.target.value / 100;
  layerOpacity.julich = v * 0.65; layerOpacity.massp = v;
  refreshLayers();
});

// ---------- colour mode ----------
document.getElementById("colour-buttons").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  document.querySelectorAll("#colour-buttons button").forEach((x) => x.classList.toggle("active", x === b));
  colourMode = b.dataset.mode;
  document.getElementById("dark-legend").hidden = colourMode !== "dark";
  if (colourMode === "dark") {
    // Show the subcortex inside the brain: hide the cortical layer's colours.
    layerOn.massp = true; document.getElementById("toggle-subcortex").checked = true;
  }
  refreshLayers();
});

// ---------- tabs ----------
document.querySelector(".tabs").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  document.querySelectorAll(".tabs button").forEach((x) => x.classList.toggle("active", x === b));
  document.getElementById("tab-here").hidden = b.dataset.tab !== "here";
  document.getElementById("tab-dark").hidden = b.dataset.tab !== "dark";
});

// ---------- dark matter list ----------
const allLabels = new Map(atlases.flatMap((a) => a.labels.map((l) => [l.key, l])));
const darkList = document.getElementById("dark-list");
const onlyUnmapped = document.getElementById("dark-unmapped");
{
  const fcat = dark.structures.filter((d) => d.source === "fcat");
  const extras = dark.structures.length - fcat.length;
  const mappedN = fcat.filter((d) => d.atlas_keys?.length).length;
  const sum = document.getElementById("dark-summary");
  const p1 = el("p");
  p1.append(el("span", "big", `${Math.round((mappedN / dark.reference_total) * 100)}%`),
    ` of the ${dark.reference_total} subcortical structures in the Forstmann lab's anatomical list have a 3D map in this viewer (${mappedN}).`);
  const p2 = el("p", "muted small",
    `Below are all ${fcat.length}` + (extras ? `, plus ${extras} atlas structures the list doesn't name` : "") +
    `, least studied first. Pink means few papers. Click a mapped structure to fly to it.`);
  sum.append(p1, p2);
  const ref = document.getElementById("dark-note");
  ref.textContent = `${dark.note} Total of ${dark.reference_total} from ${dark.reference}. Counts from ${dark.built}.`;
}
function renderDark() {
  darkList.innerHTML = "";
  const items = [...dark.structures].filter((d) => d.papers != null)
    .filter((d) => !onlyUnmapped.checked || !d.atlas_keys?.length)
    .sort((a, b) => a.papers - b.papers);
  for (const d of items) {
    const mappedKey = (d.atlas_keys || []).find((k) => allLabels.has(k));
    const li = el("li", mappedKey ? "mapped" : "");
    const top = el("div", "dm-top");
    top.append(el("span", "dm-name", d.name));
    const cnt = el("a", "dm-count", `${d.papers.toLocaleString()} papers`);
    cnt.href = d.pubmed_url; cnt.target = "_blank"; cnt.rel = "noopener";
    cnt.addEventListener("click", (e) => e.stopPropagation());
    top.append(cnt);
    const meta = el("div", "dm-meta");
    meta.append(el("span", "badge " + (mappedKey ? "map" : "nomap"), mappedKey ? "3D map" : "No MRI map yet"));
    if (d.region) meta.append(el("span", "", d.region));
    const bar = el("div", "dm-bar"); const fill = el("span");
    const t = Math.min(1, Math.log10(d.papers + 1) / LOG_MAX);
    fill.style.width = Math.max(2, t * 100) + "%"; fill.style.background = `rgb(${studiedColour(d.papers).join(",")})`;
    bar.append(fill);
    li.append(top, meta, bar);
    if (mappedKey) {
      li.addEventListener("click", () => {
        const l = allLabels.get(mappedKey);
        selected = l.key; refreshLayers(); renderList(); moveTo(l);
        document.querySelector('.tabs button[data-tab="here"]').click();
      });
    }
    darkList.append(li);
  }
}
onlyUnmapped.addEventListener("change", renderDark);
renderDark();


// ---------- shareable links ----------
// The address keeps the red cross, selected structure, view, colour mode and layers, e.g.
// #at=12,-19,6&sel=massp:stn&view=render&colour=dark&cortex=0
var lastMM = null, hashReady = false, hashTimer = null;
function scheduleHash() {
  if (!hashReady) return;
  clearTimeout(hashTimer);
  hashTimer = setTimeout(writeHash, 250);
}
function writeHash() {
  const p = new URLSearchParams();
  if (lastMM) p.set("at", lastMM.map((v) => Math.round(v)).join(","));
  if (selected) p.set("sel", selected);
  const view = document.querySelector("#view-buttons button.active")?.dataset.view;
  if (view && view !== "multi") p.set("view", view);
  if (colourMode !== "atlas") p.set("colour", colourMode);
  if (!layerOn.julich) p.set("cortex", "0");
  if (!layerOn.massp) p.set("subcortex", "0");
  const h = p.toString().replace(/%2C/g, ",").replace(/%3A/g, ":");
  history.replaceState(null, "", h ? "#" + h : location.pathname + location.search);
}
function applyHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  hashReady = false;
  const click = (sel) => document.querySelector(sel)?.click();
  if (p.has("view")) click(`#view-buttons button[data-view="${CSS.escape(p.get("view"))}"]`);
  if (p.has("colour")) click(`#colour-buttons button[data-mode="${CSS.escape(p.get("colour"))}"]`);
  for (const [param, id] of [["cortex", "toggle-cortex"], ["subcortex", "toggle-subcortex"]]) {
    const box = document.getElementById(id);
    const want = p.get(param) !== "0";
    if (box.checked !== want) { box.checked = want; box.dispatchEvent(new Event("change")); }
  }
  const lab = p.has("sel") ? allLabels.get(p.get("sel")) : null;
  selected = lab ? lab.key : null;
  refreshLayers(); renderList();
  const at = (p.get("at") || "").split(",").map(Number);
  if (at.length === 3 && at.every(Number.isFinite)) {
    nv.scene.crosshairPos = nv.mm2frac(at); nv.drawScene(); lastKey = null; showInfo(at);
  } else if (lab) moveTo(lab);
  hashReady = true;
}
for (const id of ["view-buttons", "colour-buttons"]) document.getElementById(id).addEventListener("click", scheduleHash);
const shareBtn = document.getElementById("share-link");
shareBtn.addEventListener("click", async () => {
  writeHash();
  try { await navigator.clipboard.writeText(location.href); shareBtn.textContent = "Link copied"; }
  catch { prompt("Copy this link:", location.href); }
  setTimeout(() => (shareBtn.textContent = "Copy link to this spot"), 2000);
});
window.addEventListener("hashchange", applyHash);
applyHash();
