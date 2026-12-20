"""Build web-ready cortical (and extra subcortical) files from Julich-Brain v3.1.

Input:  the JULICH folder from AFNI's Julich_v3.1.tgz
        (https://afni.nimh.nih.gov/pub/dist/atlases/JulichBrain/), which holds
        probabilistic-maps_PMs_227-areas/<area>/<area>_{lh,rh}_MNI152.nii.gz.
        Licence of the atlas: CC BY-NC-SA 4.0. Files made from it are under the same licence.
Output (in data/):
  julich_labels.nii.gz   most likely cortical area per voxel (p >= 0.2), as area number (29..255, see PAD)
  julich_subcortex_labels.nii.gz  same for the Julich subcortical nuclei
  julich_prob.bin.gz     per-voxel top-2 areas and probabilities (cropped box)
  julich_meta.json       label list, crop box, centroids
Usage: python build_julich.py <JULICH folder> <data folder with template.nii.gz>
"""
import glob, gzip, json, os, sys
import numpy as np
import nibabel as nib

src, out = sys.argv[1], sys.argv[2]
tpl = nib.load(os.path.join(out, "template.nii.gz"))
shape, aff = tpl.shape, tpl.affine

areas = []
for f in sorted(glob.glob(os.path.join(src, "probabilistic-maps_PMs_227-areas", "*", "*.json"))):
    d = json.load(open(f))["area"]
    folder = os.path.dirname(f)
    for hemi in ("lh", "rh"):
        p = os.path.join(folder, f"{os.path.basename(folder)}_{hemi}_MNI152.nii.gz")
        if os.path.exists(p):
            areas.append(dict(label=d["label"], name=d["name"], type=d["type"],
                              hemi="l" if hemi == "lh" else "r", path=p))
print(len(areas), "maps")

top1 = np.zeros(shape, np.uint16); p1 = np.zeros(shape, np.float32)
top2 = np.zeros(shape, np.uint16); p2 = np.zeros(shape, np.float32)
centroids = {}

def to_template(img):
    a = img.affine
    if np.allclose(a[:3, :3], aff[:3, :3]):
        off = np.round(np.linalg.solve(aff[:3, :3], a[:3, 3] - aff[:3, 3])).astype(int)
        if np.allclose(aff[:3, :3] @ off + aff[:3, 3], a[:3, 3], atol=1e-3):
            src_d = np.asarray(img.dataobj, dtype=np.float32)
            dst = np.zeros(shape, np.float32)
            s_lo = np.maximum(0, -off); d_lo = np.maximum(0, off)
            n = np.minimum(np.array(src_d.shape) - s_lo, np.array(shape) - d_lo)
            dst[d_lo[0]:d_lo[0]+n[0], d_lo[1]:d_lo[1]+n[1], d_lo[2]:d_lo[2]+n[2]] = \
                src_d[s_lo[0]:s_lo[0]+n[0], s_lo[1]:s_lo[1]+n[1], s_lo[2]:s_lo[2]+n[2]]
            return dst
    from nilearn.image import resample_to_img
    return resample_to_img(img, tpl, interpolation="continuous", force_resample=True, copy_header=True).get_fdata().astype(np.float32)

for k, a in enumerate(areas, start=1):
    p = np.clip(np.nan_to_num(to_template(nib.load(a["path"]))), 0, 1)
    if p.max() > 0:
        w = np.where(p >= 0.5 * p.max())
        c = np.array(w).mean(1)
        a["centroid_mm"] = [round(float(v), 1) for v in nib.affines.apply_affine(aff, c)]
        a["max_pct"] = int(round(p.max() * 100))
    better1 = p > p1
    better2 = ~better1 & (p > p2)
    top2 = np.where(better1, top1, np.where(better2, k, top2)); p2 = np.where(better1, p1, np.where(better2, p, p2))
    top1 = np.where(better1, k, top1); p1 = np.where(better1, p, p1)
    if k % 50 == 0:
        print(k)

cort = np.array([0] + [1 if a["type"] in ("cortical", "transition") else 0 for a in areas], bool)
# Display volume: one uint8 "area number" (1..227) per voxel, shared by both hemispheres,
# because NiiVue's label colour tables work reliably with 8-bit label images.
# Area numbers start at PAD + 1: with 200+ labels, NiiVue's label colour table bleeds the
# first labels' colours into value 0 (background), so values 1..PAD are left unused.
PAD = 28
names = sorted({a["label"] for a in areas})
for a in areas:
    a["area_number"] = names.index(a["label"]) + 1 + PAD
to_num = np.array([0] + [a["area_number"] for a in areas], np.uint8)
disp = np.where((p1 >= 0.2) & cort[top1], to_num[top1], 0).astype(np.uint8)
nib.save(nib.Nifti1Image(disp, aff), os.path.join(out, "julich_labels.nii.gz"))
# Second display volume with the Julich subcortical nuclei (thalamic nuclei etc.), used by the
# "how well studied" colour mode.
disp_sub = np.where((p1 >= 0.2) & ~cort[top1] & (top1 > 0), to_num[top1], 0).astype(np.uint8)
nib.save(nib.Nifti1Image(disp_sub, aff), os.path.join(out, "julich_subcortex_labels.nii.gz"))

nz = np.argwhere(p1 >= 0.01); lo, hi = nz.min(0), nz.max(0) + 1
sl = tuple(slice(a_, b_) for a_, b_ in zip(lo, hi))
q = lambda x: np.round(x[sl] * 100).astype(np.uint16)
l1 = np.where(p1[sl] >= 0.01, top1[sl], 0); l2 = np.where(p2[sl] >= 0.01, top2[sl], 0)
packed = np.stack([l1, q(p1), l2, q(p2)]).astype("<u2")
with gzip.open(os.path.join(out, "julich_prob.bin.gz"), "wb", 9) as f:
    f.write(packed.tobytes(order="C"))

for k, a in enumerate(areas, start=1):
    a["index"] = k
    a.pop("path")
meta = dict(
    source="Julich-Brain Cytoarchitectonic Atlas v3.1 (Amunts et al. 2020, Science, doi:10.1126/science.abb4588), CC BY-NC-SA 4.0",
    affine=[[float(v) for v in row] for row in aff], shape=list(shape),
    crop_lo=[int(v) for v in lo], crop_shape=[int(v) for v in (hi - lo)],
    layout="uint16 little-endian planes [label1, pct1, label2, pct2], each C-order over crop (i,j,k) with k fastest",
    labels=areas,
    label_volume_note=f"julich_labels.nii.gz stores area_number (offset by {PAD}; values 1..{PAD} unused) because NiiVue label colour tables bleed into value 0 when labels start at 1.",
)
json.dump(meta, open(os.path.join(out, "julich_meta.json"), "w"), indent=0)
print("crop", lo, hi - lo)
