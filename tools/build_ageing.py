"""Build the age-group versions of the MASSP 2.0 subcortical atlas for the ageing slider.

Input:  a folder with one subfolder per age group (18to40, 41to60, 61to80), each holding that
        group's 'proba_ahead-massp2_avg-*' NIfTI files from figshare (CC BY 4.0):
          18to40  MASSP 2.0 Younger Probabilistic Atlas      doi:10.21942/uva.27291963 (n=50)
          41to60  MASSP 2.0 Middle-aged Probabilistic Atlas  doi:10.21942/uva.27292233 (n=24)
          61to80  MASSP 2.0 Older Probabilistic Atlas        doi:10.21942/uva.27292209 (n=23)
        and the existing data/subcortex_meta.json (label list, built by build_subcortex.py).
Output (in data/age/):
  <group>_labels.bin.gz  most-likely structure per voxel (p >= 0.25), uint8, same grid as
                         data/template.nii.gz, x fastest (NIfTI order)
  <group>_prob.bin.gz    top-2 structures and probabilities per voxel, same layout as
                         data/subcortex_prob.bin.gz, over the group's own crop box
  ageing.json            groups, crop boxes, and each structure's expected volume per group
Usage: python build_ageing.py <age_group_root> <data_dir>
"""
import gzip, json, os, sys
import numpy as np
import nibabel as nib
from nilearn.image import resample_to_img

root, data = sys.argv[1], sys.argv[2]
out = os.path.join(data, "age")
os.makedirs(out, exist_ok=True)
meta = json.load(open(os.path.join(data, "subcortex_meta.json")))
tpl = nib.load(os.path.join(data, "template.nii.gz"))
vox_mm3 = float(abs(np.linalg.det(tpl.affine[:3, :3])))
labels = meta["labels"]
GROUPS = [("18to40", "18-40", 50), ("41to60", "41-60", 24), ("61to80", "61-80", 23)]

groups, volumes = [], {str(l["index"]): {} for l in labels}
for gid, name, n in GROUPS:
    files = [os.path.join(root, gid, f"proba_ahead-massp2_avg-{lab['acronym']}_hem-{lab['hemi']}_decade-{gid}_n{n}.nii.gz")
             for lab in labels]
    # Expected volume, from the native 0.5 mm maps.
    for lab, f in zip(labels, files):
        img = nib.load(f)
        native = float(abs(np.linalg.det(img.affine[:3, :3])))
        volumes[str(lab["index"])][gid] = round(float(np.clip(np.nan_to_num(img.get_fdata()), 0, 1).sum() * native), 1)
    done = os.path.join(out, f"{gid}_crop.json")
    if os.path.exists(done):  # resampled files already built (the slow part); reuse them
        groups.append(json.load(open(done)))
        print(gid, "reused", flush=True)
        continue
    probs = np.zeros((len(labels),) + tpl.shape, np.float32)
    for k, f in enumerate(files):
        r = resample_to_img(nib.load(f), tpl, interpolation="continuous", force_resample=True, copy_header=True)
        probs[k] = np.clip(np.nan_to_num(r.get_fdata()), 0, 1)
    order = np.argsort(-probs, axis=0)
    top1, top2 = order[0], order[1]
    p1 = np.take_along_axis(probs, top1[None], 0)[0]
    p2 = np.take_along_axis(probs, top2[None], 0)[0]
    disp = np.where(p1 >= 0.25, top1 + 1, 0).astype(np.uint8)
    with gzip.open(os.path.join(out, f"{gid}_labels.bin.gz"), "wb", 9) as fh:
        fh.write(disp.tobytes(order="F"))
    nz = np.argwhere(p1 >= 0.01)
    lo, hi = nz.min(0), nz.max(0) + 1
    sl = tuple(slice(a, b) for a, b in zip(lo, hi))
    q = lambda p: np.round(p[sl] * 100).astype(np.uint8)
    l1 = np.where(p1[sl] >= 0.01, top1[sl] + 1, 0).astype(np.uint8)
    l2 = np.where(p2[sl] >= 0.01, top2[sl] + 1, 0).astype(np.uint8)
    with gzip.open(os.path.join(out, f"{gid}_prob.bin.gz"), "wb", 9) as fh:
        fh.write(np.stack([l1, q(p1), l2, q(p2)]).astype(np.uint8).tobytes(order="C"))
    groups.append(dict(id=gid, name=name, n=n, crop_lo=[int(v) for v in lo], crop_shape=[int(v) for v in (hi - lo)]))
    json.dump(groups[-1], open(done, "w"))
    print(gid, "done; crop", lo, hi - lo, flush=True)

json.dump(dict(
    source=("MASSP 2.0 younger / middle-aged / older probabilistic atlases (Bazin et al. 2025, Imaging Neuroscience, "
            "doi:10.1162/imag_a_00560), CC BY 4.0"),
    note="volume_mm3: expected volume, the sum of the structure's probabilities over voxels (native 0.5 mm maps, MNI space).",
    groups=groups, volume_mm3=volumes,
), open(os.path.join(out, "ageing.json"), "w"), indent=0)
