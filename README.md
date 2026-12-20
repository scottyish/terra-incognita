# Brain Viewer

An interactive 3D atlas of the human brain that runs entirely in the browser.
Hover over or click any point to see which structure you are probably in, how likely that is,
and a short summary of what the structure does.

**Status:** first version, subcortex only. Cortical areas (Julich-Brain) and the
"dark matter" map of poorly mapped subcortical structures come next.

## Run it locally

Any static file server works, for example:

```bash
python3 -m http.server 8000
# then open http://localhost:8000
```

It is a plain static site (no build step), so it can be hosted for free on GitHub Pages.

## Data

| Layer | Source | Licence |
|---|---|---|
| Subcortex (35 structures, 63 left/right masks) | MASSP 2.0 lifespan probabilistic atlas, Bazin et al. 2025, *Imaging Neuroscience*, [doi:10.1162/imag_a_00560](https://doi.org/10.1162/imag_a_00560); files at [doi:10.21942/uva.27291579](https://doi.org/10.21942/uva.27291579) | CC BY 4.0 |
| Background brain | MNI152 2009 symmetric T1 template at 1 mm (as shipped with nilearn) | MNI template licence (free use with copyright notice) |
| Viewer | [NiiVue](https://github.com/niivue/niivue) 0.69.0, vendored in `lib/` | BSD 2-Clause |

The MASSP atlas is in MNI2009b space and the background is the MNI2009a symmetric template, so
small offsets of about a millimetre are possible.

### Rebuilding the atlas files

`tools/build_subcortex.py` turns the MASSP 2.0 average probability maps into the files in `data/`:

```bash
pip install nibabel nilearn numpy scipy
python tools/build_subcortex.py <folder with MASSP 2.0 proba_*_avg-* files> data
```

It resamples every probability map to the 1 mm template and stores, for each voxel in a box around
the subcortex, the two most likely structures and their probabilities (`subcortex_prob.bin.gz`,
about 200 KB). The browser looks up the pointer position in that file.

Structure summaries are in `data/structures.json` and are a first draft to be checked by a neuroscientist.
