# Brain Viewer

An interactive 3D atlas of the human brain that runs entirely in the browser.
Hover over or click any point to see which structure you are probably in, how likely that is,
and a short summary of what the structure does.

**Status:** cortex (Julich-Brain, 227 areas), subcortex (MASSP 2.0, 35 structures) and a first
"dark matter" view are in.

## Dark matter

Of the 455 subcortical grey-matter structures named in human anatomy (Alkemade, Keuken & Forstmann 2013,
[doi:10.3389/fnana.2013.00040](https://doi.org/10.3389/fnana.2013.00040)), only a small share has a 3D
MRI map. The viewer shows this in two ways:

* **Colour by: How well studied** recolours every mapped subcortical structure by how many PubMed papers
  name it (pink = few, blue = many), including Julich-Brain's thalamic and other nuclei.
* **The Dark matter tab** lists the structures least studied first, marks which have a 3D map, and links
  each count to its PubMed search.

The structure list is provisional: it combines the Terminologia Anatomica terms that Wikidata holds
(`tools/ta98_cns_wikidata.csv`, partial coverage) with the atlases' own structures. Paper counts use
title/abstract matches for each name and a few synonyms, any species. Rebuild with
`python tools/build_darkmatter.py data` (needs network access to eutils.ncbi.nlm.nih.gov).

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
| Cortex and extra subcortical nuclei (227 areas per hemisphere) | Julich-Brain Cytoarchitectonic Atlas v3.1, Amunts et al. 2020, *Science*, [doi:10.1126/science.abb4588](https://doi.org/10.1126/science.abb4588); copy from [AFNI](https://afni.nimh.nih.gov/pub/dist/atlases/JulichBrain/) | CC BY-NC-SA 4.0 |
| Subcortex (35 structures, 63 left/right masks) | MASSP 2.0 lifespan probabilistic atlas, Bazin et al. 2025, *Imaging Neuroscience*, [doi:10.1162/imag_a_00560](https://doi.org/10.1162/imag_a_00560); files at [doi:10.21942/uva.27291579](https://doi.org/10.21942/uva.27291579) | CC BY 4.0 |
| Background brain | MNI152 2009 symmetric T1 template at 1 mm (as shipped with nilearn) | MNI template licence (free use with copyright notice) |
| Viewer | [NiiVue](https://github.com/niivue/niivue) 0.69.0, vendored in `lib/` | BSD 2-Clause |

The MASSP atlas is in MNI2009b space and the background is the MNI2009a symmetric template, so
small offsets of about a millimetre are possible.

**Licences to keep in mind.** Julich-Brain is CC BY-NC-SA 4.0: the site must stay non-commercial,
and the files built from it (`data/julich_*`) are shared under the same licence. MASSP 2.0 is CC BY 4.0.

### Rebuilding the atlas files

`tools/build_subcortex.py` turns the MASSP 2.0 average probability maps into the files in `data/`:

```bash
pip install nibabel nilearn numpy scipy
python tools/build_subcortex.py <folder with MASSP 2.0 proba_*_avg-* files> data
```

It resamples every probability map to the 1 mm template and stores, for each voxel in a box around
the subcortex, the two most likely structures and their probabilities (`subcortex_prob.bin.gz`,
about 200 KB). The browser looks up the pointer position in that file.

`tools/build_julich.py` does the same for the Julich-Brain probability maps (both hemispheres of all
227 areas), after `build_subcortex.py` has written `data/template.nii.gz`:

```bash
python tools/build_julich.py <JULICH folder from Julich_v3.1.tgz> data
```

Structure summaries are in `data/structures.json` (MASSP) and `data/julich_families.json` (Julich-Brain, by family) and are a first draft to be checked by a neuroscientist.
