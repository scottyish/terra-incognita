"""Build web-ready subcortical atlas files from the MASSP 2.0 lifespan atlas.

Input:  folder with MASSP 2.0 'proba_ahead-massp2_avg-*' NIfTI files and
        'massp_2p0-label-list.txt' (figshare 10.21942/uva.27291579, CC BY 4.0).
Output (in data/):
  template.nii.gz        MNI152 2009 T1 at 1 mm (background brain)
  subcortex_labels.nii.gz  most-likely structure per voxel (where p >= 0.25)
  subcortex_prob.bin.gz  per-voxel top-2 structures and probabilities (cropped box)
  subcortex_meta.json    label list, crop box, centroids, volumes
Usage: python build_subcortex.py <massp_dir> <out_dir>
"""
import glob, gzip, json, os, sys
import numpy as np
import nibabel as nib
from nilearn import datasets
from nilearn.image import resample_to_img

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)

# Background template (MNI152 2009 symmetric, 1 mm, ships with nilearn).
tpl = datasets.load_mni152_template(resolution=1)
tdat = tpl.get_fdata()
tdat = np.clip(tdat / np.percentile(tdat[tdat > 0], 99.5) * 255, 0, 255).astype(np.uint8)
tpl8 = nib.Nifti1Image(tdat, tpl.affine)
tpl8.header.set_xyzt_units("mm")
nib.save(tpl8, os.path.join(out, "template.nii.gz"))

# Label list.
labels = []
for line in open(os.path.join(src, "massp_2p0-label-list.txt")):
    parts = [p.strip() for p in line.replace(":", " : ", 1).split(" : ")] if False else [p.strip() for p in line.split(":")]
    if not parts[0].isdigit():
        continue
    idx, name, acr, hemi = int(parts[0]), parts[1], parts[2], parts[3]
    labels.append(dict(index=idx, name=name, acronym=acr, hemi=hemi))

def massp_file(acr, hemi):
    h = {"l": "l", "r": "r", "lr": "lr"}.get(hemi, hemi)  # ventricles use 3/4
    return os.path.join(src, f"proba_ahead-massp2_avg-{acr}_hem-{h}_decade-18to80_n97.nii.gz")

n = len(labels)
probs = np.zeros((n,) + tdat.shape, np.float32)
for k, lab in enumerate(labels):
    img = nib.load(massp_file(lab["acronym"], lab["hemi"]))
    r = resample_to_img(img, tpl8, interpolation="continuous", force_resample=True, copy_header=True)
    probs[k] = np.clip(np.nan_to_num(r.get_fdata()), 0, 1)
    print(lab["index"], lab["name"], lab["hemi"], round(float(probs[k].max()), 3))

order = np.argsort(-probs, axis=0)
top1, top2 = order[0], order[1]
p1 = np.take_along_axis(probs, top1[None], 0)[0]
p2 = np.take_along_axis(probs, top2[None], 0)[0]

# Display labels: most likely structure where it reaches 25%.
disp = np.where(p1 >= 0.25, top1 + 1, 0).astype(np.uint8)
nib.save(nib.Nifti1Image(disp, tpl.affine), os.path.join(out, "subcortex_labels.nii.gz"))

# Crop box of any probability >= 1%.
nz = np.argwhere(p1 >= 0.01)
lo, hi = nz.min(0), nz.max(0) + 1
sl = tuple(slice(a, b) for a, b in zip(lo, hi))
def q(p): return np.round(p[sl] * 100).astype(np.uint8)
l1 = np.where(p1[sl] >= 0.01, top1[sl] + 1, 0).astype(np.uint8)
l2 = np.where(p2[sl] >= 0.01, top2[sl] + 1, 0).astype(np.uint8)
# Layout: 4 planes [label1, prob1, label2, prob2], each in C order (x fastest is NOT used: index = ((i*ny)+j)*nz+k).
packed = np.stack([l1, q(p1), l2, q(p2)]).astype(np.uint8)
with gzip.open(os.path.join(out, "subcortex_prob.bin.gz"), "wb", 9) as f:
    f.write(packed.tobytes(order="C"))

vox_mm3 = float(abs(np.linalg.det(tpl.affine[:3, :3])))
for k, lab in enumerate(labels):
    m = disp == (k + 1)
    if m.any():
        c = np.argwhere(m).mean(0)
        lab["centroid_mm"] = [round(float(v), 1) for v in nib.affines.apply_affine(tpl.affine, c)]
    lab["volume_mm3"] = round(float(probs[k].sum() * vox_mm3), 1)

meta = dict(
    source="MASSP 2.0 lifespan probabilistic atlas (Bazin et al. 2025, Imaging Neuroscience, doi:10.1162/imag_a_00560), CC BY 4.0",
    template="MNI152 2009 symmetric T1, 1 mm (via nilearn)",
    affine=[[float(v) for v in row] for row in tpl.affine],
    shape=list(tdat.shape),
    crop_lo=[int(v) for v in lo], crop_shape=[int(v) for v in (hi - lo)],
    layout="uint8 planes [label1, pct1, label2, pct2], each C-order over crop (i,j,k) with k fastest",
    labels=labels,
)
json.dump(meta, open(os.path.join(out, "subcortex_meta.json"), "w"), indent=1)
print("crop", lo, hi - lo)
