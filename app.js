import { Niivue, SLICE_TYPE, SHOW_RENDER, MULTIPLANAR_TYPE } from "./lib/niivue.js";

const HEMI = { l: "left", r: "right", lr: "midline", "3": "", "4": "" };

// ---------- load data ----------
const [meta, info, probBytes] = await Promise.all([
  fetch("data/subcortex_meta.json").then((r) => r.json()),
  fetch("data/structures.json").then((r) => r.json()),
  fetch("data/subcortex_prob.bin.gz").then((r) => r.body.pipeThrough(new DecompressionStream("gzip")))
    .then((s) => new Response(s).arrayBuffer()).then((b) => new Uint8Array(b)),
]);

const labels = meta.labels; // index 1..N
const byIndex = new Map(labels.map((l) => [l.index, l]));

// Colours: one colour per structure, shared by left and right.
const acronyms = [...new Set(labels.map((l) => l.acronym))];
function hsl2rgb(h, s, l) {
  const k = (n) => (n + h / 30) % 12, a = s * Math.min(l, 1 - l);
  const f = (n) => l - a * Math.max(-1, Math.min(k(n) - 3, 9 - k(n), 1));
  return [f(0), f(8), f(4)].map((v) => Math.round(v * 255));
}
const colourOf = {};
acronyms.forEach((a, i) => { colourOf[a] = hsl2rgb((i * 137.508) % 360, 0.65, 0.55); });
colourOf.vent = [90, 110, 140];

function displayName(l) {
  const h = HEMI[l.hemi];
  return h ? `${l.name} (${h})` : l.name;
}

// ---------- probability lookup ----------
const [nx, ny, nz] = meta.crop_shape;
const plane = nx * ny * nz;
const A = meta.affine; // voxel -> mm, axis-aligned for the MNI template
function mm2vox(mm) {
  return [0, 1, 2].map((r) => Math.round((mm[r] - A[r][3]) / A[r][r]));
}
function lookup(mm) {
  const v = mm2vox(mm);
  const i = v[0] - meta.crop_lo[0], j = v[1] - meta.crop_lo[1], k = v[2] - meta.crop_lo[2];
  if (i < 0 || j < 0 || k < 0 || i >= nx || j >= ny || k >= nz) return [];
  const o = (i * ny + j) * nz + k;
  const out = [];
  for (const [lp, pp] of [[0, 1], [2, 3]]) {
    const lab = probBytes[lp * plane + o], pct = probBytes[pp * plane + o];
    if (lab && pct) out.push({ label: byIndex.get(lab), pct });
  }
  return out;
}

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
  { url: "data/subcortex_labels.nii.gz", opacity: 0.7 },
]);
nv.setSliceType(SLICE_TYPE.MULTIPLANAR);

const atlas = nv.volumes[1];
let selected = null; // acronym

function buildLut() {
  const n = labels.length + 1;
  const R = [0], G = [0], B = [0], Al = [0], I = [0], names = [""];
  for (const l of labels) {
    const c = colourOf[l.acronym];
    R.push(c[0]); G.push(c[1]); B.push(c[2]);
    const base = l.acronym === "vent" ? 50 : ["ic", "fx", "ac", "pc"].includes(l.acronym) ? 110 : 255;
    Al.push(selected && selected !== l.acronym ? 0 : selected ? 255 : base);
    I.push(l.index); names.push(displayName(l));
  }
  return { R, G, B, A: Al, I, labels: names, min: 0, max: n - 1 };
}
function applyLut() {
  atlas.setColormapLabel(buildLut());
  nv.updateGLVolume();
}
applyLut();

// Clip plane so the deep structures are visible in 3D.
function setClip(on) {
  nv.setClipPlane(on ? [0.05, 180, 30] : [2, 0, 0]);
}
setClip(true);

// ---------- info panel ----------
const infoCoords = document.getElementById("info-coords");
const infoBody = document.getElementById("info-body");
let lastKey = null;

function showInfo(mm) {
  if (!mm || mm.some((v) => !Number.isFinite(v))) return;
  const hits = lookup(mm);
  infoCoords.textContent = `MNI x ${mm[0].toFixed(0)}, y ${mm[1].toFixed(0)}, z ${mm[2].toFixed(0)} mm`;
  const key = hits.map((h) => h.label.index + ":" + h.pct).join(",");
  if (key === lastKey) return;
  lastKey = key;
  if (!hits.length) {
    infoBody.innerHTML = "";
    const p = document.createElement("p");
    p.className = "muted";
    p.textContent = "No mapped subcortical structure here. Cortical areas are coming next.";
    infoBody.append(p);
    return;
  }
  const top = hits[0];
  const d = info[top.label.acronym] || {};
  infoBody.innerHTML = "";
  const h2 = document.createElement("h2"); h2.textContent = displayName(top.label);
  const g = document.createElement("div"); g.className = "group-name"; g.textContent = d.group || "";
  const p = document.createElement("div"); p.className = "prob";
  p.textContent = `${top.pct}% probability`;
  const bar = document.createElement("div"); bar.className = "bar";
  const fill = document.createElement("span"); fill.style.width = top.pct + "%"; bar.append(fill);
  const note = document.createElement("div"); note.className = "muted small";
  note.textContent = "Share of the atlas brains in which this spot belonged to this structure.";
  const s = document.createElement("p"); s.textContent = d.summary || "";
  infoBody.append(h2, g, p, bar, note, s);
  if (hits[1]) {
    const alt = document.createElement("div"); alt.className = "alt";
    alt.textContent = `Or ${displayName(hits[1].label)}: ${hits[1].pct}%`;
    infoBody.append(alt);
  }
}

nv.onLocationChange = (data) => showInfo(data.mm);

// Hover over 2D slices.
const canvas = document.getElementById("gl");
canvas.addEventListener("mousemove", (e) => {
  const rect = canvas.getBoundingClientRect();
  const dpr = nv.uiData?.dpr || window.devicePixelRatio || 1;
  try {
    const mm = nv.screenXY2mm((e.clientX - rect.left) * dpr, (e.clientY - rect.top) * dpr);
    if (mm && mm[3] >= 0) showInfo([mm[0], mm[1], mm[2]]);
  } catch (_) { /* 3D tile: hover not available, click instead */ }
});

// ---------- sidebar ----------
const list = document.getElementById("structure-list");
const search = document.getElementById("search");

function moveTo(l) {
  if (!l.centroid_mm) return;
  nv.scene.crosshairPos = nv.mm2frac(l.centroid_mm);
  nv.drawScene();
  nv.createOnLocationChange();
  showInfo(l.centroid_mm);
}

function renderList() {
  const q = search.value.trim().toLowerCase();
  list.innerHTML = "";
  const groups = {};
  for (const l of labels) {
    const d = info[l.acronym] || {};
    const text = (l.name + " " + l.acronym + " " + (d.group || "")).toLowerCase();
    if (q && !text.includes(q)) continue;
    (groups[d.group || "Other"] ||= []).push(l);
  }
  for (const [g, ls] of Object.entries(groups).sort()) {
    const gh = document.createElement("li"); gh.className = "group"; gh.textContent = g; list.append(gh);
    for (const l of ls) {
      const li = document.createElement("li");
      if (selected === l.acronym) li.classList.add("selected");
      const sw = document.createElement("span"); sw.className = "swatch";
      sw.style.background = `rgb(${colourOf[l.acronym].join(",")})`;
      const t = document.createElement("span"); t.textContent = displayName(l);
      li.append(sw, t);
      li.addEventListener("click", () => {
        selected = l.acronym; applyLut(); renderList(); moveTo(l);
      });
      list.append(li);
    }
  }
}
search.addEventListener("input", renderList);
renderList();

document.getElementById("clear-selection").addEventListener("click", () => {
  selected = null; applyLut(); renderList();
});

const views = { multi: SLICE_TYPE.MULTIPLANAR, render: SLICE_TYPE.RENDER, axial: SLICE_TYPE.AXIAL,
  coronal: SLICE_TYPE.CORONAL, sagittal: SLICE_TYPE.SAGITTAL };
document.getElementById("view-buttons").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  document.querySelectorAll("#view-buttons button").forEach((x) => x.classList.toggle("active", x === b));
  nv.setSliceType(views[b.dataset.view]);
});
document.getElementById("toggle-clip").addEventListener("change", (e) => setClip(e.target.checked));
document.getElementById("opacity").addEventListener("input", (e) => {
  nv.setOpacity(1, e.target.value / 100);
});
