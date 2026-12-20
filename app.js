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
const [mMeta, mInfo, mBuf, jMeta, jFam, jBuf] = await Promise.all([
  getJSON("data/subcortex_meta.json"),
  getJSON("data/structures.json"),
  getGz("data/subcortex_prob.bin.gz"),
  getJSON("data/julich_meta.json"),
  getJSON("data/julich_families.json"),
  getGz("data/julich_prob.bin.gz"),
]);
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
]);
nv.setSliceType(SLICE_TYPE.MULTIPLANAR);
const layer = { massp: 1, julich: 2 };
const layerOpacity = { julich: 0.45, massp: 0.75 };
const layerOn = { julich: true, massp: true };

let selected = null; // label key, e.g. "julich:Area-44"

function applyLut(atlas) {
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
    R.push(l.colour[0]); G.push(l.colour[1]); B.push(l.colour[2]);
    let a = 255;
    if (l.acronym === "vent") a = 50;
    else if (["ic", "fx", "ac", "pc"].includes(l.acronym)) a = 110;
    if (selected) a = selected === l.key ? 255 : 0;
    Al.push(a); I.push(idx); names.push(name);
    max = Math.max(max, idx);
  }
  nv.volumes[layer[atlas.id]].setColormapLabel({ R, G, B, A: Al, I, labels: names, min: 0, max });
}
function refreshLayers() {
  for (const a of atlases) {
    applyLut(a);
    const sel = selected && selected.startsWith(a.id + ":");
    const on = layerOn[a.id] || sel;
    nv.volumes[layer[a.id]].opacity = on ? (sel ? Math.max(layerOpacity[a.id], 0.8) : layerOpacity[a.id]) : 0;
  }
  nv.updateGLVolume();
}
refreshLayers();

function setClip(on) { nv.setClipPlane(on ? [0.05, 180, 30] : [2, 0, 0]); }
setClip(true);

// ---------- info panel ----------
const infoCoords = document.getElementById("info-coords");
const infoBody = document.getElementById("info-body");
let lastKey = null;

function showInfo(mm) {
  if (!mm || mm.some((v) => !Number.isFinite(v))) return;
  infoCoords.textContent = `MNI x ${mm[0].toFixed(0)}, y ${mm[1].toFixed(0)}, z ${mm[2].toFixed(0)} mm`;
  const hits = atlases.flatMap((a) => a.lookup(mm).map((h) => ({ ...h, atlas: a })))
    .sort((a, b) => b.pct - a.pct);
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
canvas.addEventListener("mousemove", (e) => {
  const rect = canvas.getBoundingClientRect();
  const dpr = nv.uiData?.dpr || window.devicePixelRatio || 1;
  try {
    const mm = nv.screenXY2mm((e.clientX - rect.left) * dpr, (e.clientY - rect.top) * dpr);
    if (mm && mm[3] >= 0) showInfo([mm[0], mm[1], mm[2]]);
  } catch (_) { /* 3D tile: click instead */ }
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
