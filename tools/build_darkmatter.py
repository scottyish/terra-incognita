"""Build the "dark matter" catalogue: subcortical grey-matter structures, how many
PubMed papers mention each, and whether the viewer has a 3D map of it.

Sources:
  * The Forstmann lab's list of subcortical structures from the FCAT Terminologia Anatomica
    (TA98), as used in Keuken et al. 2018, Sci Rep 8:15854, doi:10.1038/s41598-018-33796-y.
    Their file structures_eng_lat.txt (OSF project nf482, https://osf.io/nf482/) is cached in
    tools/keuken2018_structures_eng_lat.txt. Lines 1-424 are the English names, in FCAT order;
    the rest are synonyms and Latin names. Alkemade et al. 2013 counted 455 in the same source.
  * Every subcortical structure in MASSP 2.0 and Julich-Brain v3.1 (data/*_meta.json). Atlas
    structures with no entry in the FCAT list are added as extras (source "atlas").
Paper counts: PubMed E-utilities esearch, "<name or synonym>"[Title/Abstract] OR ... (all species).
Names that are ambiguous on their own (e.g. "posterior nucleus") also require a word for their
region (thalamus, hypothalamus, cerebellum) in the title or abstract.
Usage: python build_darkmatter.py <data folder>
"""
import json, os, re, sys, time, urllib.parse, urllib.request

data = sys.argv[1]
UA = {"User-Agent": "terra-incognita-dark-matter/0.2"}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read().decode()

# ---- 1. the FCAT subcortical list (Keuken et al. 2018) ----
here = os.path.dirname(os.path.abspath(__file__))
lines = [l.strip() for l in open(os.path.join(here, "keuken2018_structures_eng_lat.txt"))][:424]
# Line ranges (1-based, in FCAT order) -> region, and a context word for ambiguous names.
SECTIONS = [(1, 89, "Medulla", None), (90, 161, "Pons", None), (162, 222, "Midbrain", None),
            (223, 227, "Cerebellum", "cerebell*"), (228, 240, "Diencephalon", None),
            (241, 297, "Diencephalon", "thalam*"), (298, 315, "Diencephalon", None),
            (316, 361, "Diencephalon", "hypothalam*"), (362, 424, "Basal forebrain / basal ganglia", None)]
SPELL = {"medula oblongata": "medulla oblongata", "telecephalon": "telencephalon",
         "periventricularpreoptic nucleus": "periventricular preoptic nucleus",
         "perihypogiossal nuclei": "perihypoglossal nuclei"}
cat, order = {}, []
for i, raw in enumerate(lines, 1):
    name = SPELL.get(raw.lower(), raw.lower())
    region, ctx = next((r, c) for a, b, r, c in SECTIONS if a <= i <= b)
    key = name
    if key in cat:
        if cat[key]["region"] == region or name != "dorsomedial nucleus":
            continue  # listed twice in the source
        key = name + " (hypothalamus)"
        cat["dorsomedial nucleus"]["name"] = "Dorsomedial nucleus (thalamus)"
    if ctx and ctx[:-1] in name:
        ctx = None
    cat[key] = dict(name=(key[0].upper() + key[1:]), fcat=raw, fcat_line=i, region=region,
                    source="fcat", context=ctx, terms=[name])
    order.append(key)

# ---- 2. structures mapped in the viewer ----
# (display name, atlas keys, PubMed search terms). Terms are OR'd; the first is also used to
# merge with a TA98 name when they match.
TH = lambda x: [f"{x} thalamic nucleus", f"{x} nucleus of the thalamus", f"{x} nucleus of thalamus"]
ATLAS = [
    ("Thalamus", ["massp:tha"], ["thalamus"]),
    ("Subthalamic nucleus", ["massp:stn", "julich:Subthalamus-STN"], ["subthalamic nucleus"]),
    ("Substantia nigra", ["massp:sn"], ["substantia nigra"]),
    ("Substantia nigra pars compacta", ["julich:Midbrain-SNC"], ["substantia nigra pars compacta"]),
    ("Substantia nigra pars reticulata", ["julich:Midbrain-SNR"], ["substantia nigra pars reticulata"]),
    ("Red nucleus", ["massp:rn"], ["red nucleus"]),
    ("Red nucleus, magnocellular part", ["julich:Midbrain-NRm"], ["magnocellular red nucleus", "red nucleus magnocellular"]),
    ("Red nucleus, parvocellular part", ["julich:Midbrain-NRp"], ["parvocellular red nucleus", "red nucleus parvocellular"]),
    ("Globus pallidus, internal segment", ["massp:gpi"], ["globus pallidus internus", "internal globus pallidus", "globus pallidus interna", "internal pallidum"]),
    ("Globus pallidus, external segment", ["massp:gpe"], ["globus pallidus externus", "external globus pallidus", "globus pallidus externa", "external pallidum"]),
    ("Ventral tegmental area", ["massp:vta"], ["ventral tegmental area"]),
    ("Periaqueductal gray", ["massp:pag"], ["periaqueductal gray", "periaqueductal grey"]),
    ("Pedunculopontine nucleus", ["massp:ppn"], ["pedunculopontine nucleus", "pedunculopontine tegmental nucleus"]),
    ("Superior colliculus", ["massp:sco"], ["superior colliculus"]),
    ("Inferior colliculus", ["massp:ico"], ["inferior colliculus"]),
    ("Lateral habenular nucleus", ["massp:lh"], ["lateral habenula", "lateral habenular nucleus"]),
    ("Lateral geniculate nucleus", ["massp:lgn", "julich:Metathalamus-CGL"], ["lateral geniculate nucleus"]),
    ("Medial geniculate nucleus", ["massp:mgn", "julich:Metathalamus-CGM"], ["medial geniculate nucleus", "medial geniculate body"]),
    ("Dorsal raphe nucleus", ["massp:drn"], ["dorsal raphe nucleus", "dorsal raphe"]),
    ("Median raphe nucleus", ["massp:mrn"], ["median raphe nucleus", "median raphe"]),
    ("Caudate nucleus", ["massp:cau"], ["caudate nucleus"]),
    ("Putamen", ["massp:put"], ["putamen"]),
    ("Nucleus accumbens", ["massp:acc", "julich:VentralStriatum-AcbL", "julich:VentralStriatum-AcbM"], ["nucleus accumbens"]),
    ("Amygdala", ["massp:amg"], ["amygdala"]),
    ("Claustrum", ["massp:cl"], ["claustrum"]),
    ("Basal nucleus of Meynert", ["massp:chn", "julich:BasalForebrain-Ch-4"], ["nucleus basalis of meynert", "basal nucleus of meynert", "nucleus basalis"]),
    ("Bed nucleus of the stria terminalis", ["julich:BasalForebrain-BST"], ["bed nucleus of the stria terminalis", "bed nucleus of stria terminalis"]),
    ("Ventral pallidum", ["julich:VentralPallidum-VP"], ["ventral pallidum"]),
    ("Fundus of caudate nucleus", ["julich:VentralStriatum-FuCd"], ["fundus of the caudate", "fundus striati"]),
    ("Fundus of putamen", ["julich:VentralStriatum-FuP"], ["fundus of the putamen"]),
    ("Dentate nucleus (cerebellum)", ["julich:Cerebellum-Ndentd", "julich:Cerebellum-Ndentv"], ["cerebellar dentate nucleus", "dentate nucleus of the cerebellum", "dentate nucleus"]),
    ("Fastigial nucleus", ["julich:Cerebellum-Nfast"], ["fastigial nucleus"]),
    ("Interposed nucleus", ["julich:Cerebellum-Ninterp"], ["interposed nucleus", "interpositus nucleus", "nucleus interpositus"]),
    ("Zona incerta", ["julich:Thalamus-ZI"], ["zona incerta"]),
    ("Anteromedial thalamic nucleus", ["julich:Thalamus-AM"], TH("anteromedial")),
    ("Anteroventral thalamic nucleus", ["julich:Thalamus-AV"], TH("anteroventral")),
    ("Central lateral (intralaminar) thalamic nucleus", ["julich:Thalamus-CL"], TH("central lateral") + ["intralaminar thalamic nuclei"]),
    ("Centromedian nucleus", ["julich:Thalamus-CM"], ["centromedian nucleus", "centre median nucleus", "centromedian thalamic"]),
    ("Lateral dorsal thalamic nucleus", ["julich:Thalamus-LD"], TH("lateral dorsal") + TH("laterodorsal")),
    ("Lateral posterior thalamic nucleus", ["julich:Thalamus-LP"], TH("lateral posterior")),
    ("Limitans nucleus", ["julich:Thalamus-Li"], ["nucleus limitans", "limitans nucleus"]),
    ("Mediodorsal thalamic nucleus", ["julich:Thalamus-MD"], TH("mediodorsal") + ["mediodorsal thalamus"]),
    ("Medioventral (reuniens) thalamic nucleus", ["julich:Thalamus-MV"], ["nucleus reuniens", "reuniens nucleus", "medioventral nucleus"]),
    ("Anterior pulvinar", ["julich:Thalamus-PUa"], ["anterior pulvinar"]),
    ("Inferior pulvinar", ["julich:Thalamus-PUi"], ["inferior pulvinar"]),
    ("Lateral pulvinar", ["julich:Thalamus-PUl"], ["lateral pulvinar"]),
    ("Medial pulvinar", ["julich:Thalamus-PUm"], ["medial pulvinar"]),
    ("Parafascicular nucleus", ["julich:Thalamus-Pf"], ["parafascicular nucleus", "parafascicular thalamic"]),
    ("Posterior thalamic nucleus", ["julich:Thalamus-Po"], TH("posterior") + ["posterior thalamic nuclear group"]),
    ("Paraventricular thalamic nucleus", ["julich:Thalamus-Pv"], TH("paraventricular")),
    ("Reticular thalamic nucleus", ["julich:Thalamus-Rt"], TH("reticular") + ["thalamic reticular nucleus"]),
    ("Suprageniculate nucleus", ["julich:Thalamus-Sg"], ["suprageniculate nucleus"]),
    ("Ventral anterior thalamic nucleus", ["julich:Thalamus-VA", "julich:Thalamus-VAmc"], TH("ventral anterior") + TH("ventroanterior")),
    ("Ventral intermediate nucleus", ["julich:Thalamus-VIM"], ["ventral intermediate nucleus", "ventralis intermedius"]),
    ("Ventral lateral thalamic nucleus", ["julich:Thalamus-VLA", "julich:Thalamus-VLP"], TH("ventral lateral") + TH("ventrolateral")),
    ("Ventral medial thalamic nucleus", ["julich:Thalamus-VM"], TH("ventral medial") + TH("ventromedial")),
    ("Ventral posterolateral nucleus", ["julich:Thalamus-VPL"], ["ventral posterolateral nucleus", "ventral posterior lateral nucleus", "ventroposterolateral"]),
    ("Ventral posteromedial nucleus", ["julich:Thalamus-VPM", "julich:Thalamus-VPMpc"], ["ventral posteromedial nucleus", "ventral posterior medial nucleus", "ventroposteromedial"]),
    ("Ventral posterior inferior nucleus", ["julich:Thalamus-VPi"], ["ventral posterior inferior nucleus", "ventroposterior inferior"]),
    ("Subparafascicular nucleus", ["julich:Thalamus-sPf"], ["subparafascicular nucleus"]),
    ("Medial septal nucleus (Ch1-2)", ["julich:BasalForebrain-Ch-123"], ["medial septal nucleus", "medial septum", "diagonal band of broca"]),
]
# FCAT names (lower case) -> the ATLAS entry above that maps the same structure. The FCAT entry
# then takes that entry's atlas keys and search terms.
SAME = {
    "thalamus": "Thalamus", "subthalamic nucleus": "Subthalamic nucleus", "substantia nigra": "Substantia nigra",
    "compact part of substantia nigra": "Substantia nigra pars compacta",
    "reticular part of substantia nigra": "Substantia nigra pars reticulata",
    "red nucleus": "Red nucleus", "magnocellular part of red nucleus": "Red nucleus, magnocellular part",
    "parvocellular part of red nucleus": "Red nucleus, parvocellular part",
    "globus pallidus internal segment": "Globus pallidus, internal segment",
    "globus pallidus external segment": "Globus pallidus, external segment",
    "central gray substance": "Periaqueductal gray",
    "pedunculopontine tegmental nucleus": "Pedunculopontine nucleus",
    "superior colliculus": "Superior colliculus", "inferior colliculus": "Inferior colliculus",
    "lateral habenular nucleus": "Lateral habenular nucleus",
    "dorsal lateral geniculate nucleus": "Lateral geniculate nucleus",
    "medial geniculate body": "Medial geniculate nucleus",
    "posterior raphe nucleus": "Dorsal raphe nucleus", "median raphe nucleus": "Median raphe nucleus",
    "caudate nucleus": "Caudate nucleus", "putamen": "Putamen", "nucleus accumbens": "Nucleus accumbens",
    "amygdaloid body": "Amygdala", "claustrum": "Claustrum", "basal nucleus": "Basal nucleus of Meynert",
    "bed nucleus of stria terminalis": "Bed nucleus of the stria terminalis", "ventral pallidum": "Ventral pallidum",
    "dentate nucleus": "Dentate nucleus (cerebellum)", "fastigial nucleus": "Fastigial nucleus",
    "zona incerta": "Zona incerta", "anteromedial nucleus": "Anteromedial thalamic nucleus",
    "anteroventral nucleus": "Anteroventral thalamic nucleus",
    "central lateral nucleus": "Central lateral (intralaminar) thalamic nucleus",
    "centromedian nucleus": "Centromedian nucleus", "lateral dorsal nucleus": "Lateral dorsal thalamic nucleus",
    "lateral posterior nucleus": "Lateral posterior thalamic nucleus", "limitans nucleus": "Limitans nucleus",
    "dorsomedial nucleus": "Mediodorsal thalamic nucleus",
    "reuniens nucleus": "Medioventral (reuniens) thalamic nucleus",
    "anterior pulvinar nucleus": "Anterior pulvinar", "inferior pulvinar nucleus": "Inferior pulvinar",
    "lateral pulvinar nucleus": "Lateral pulvinar", "medial pulvinar nucleus": "Medial pulvinar",
    "parafascicular nucleus": "Parafascicular nucleus", "posterior nucleus": "Posterior thalamic nucleus",
    "paraventricular nuclei of thalamus": "Paraventricular thalamic nucleus",
    "thalamic reticular nucleus": "Reticular thalamic nucleus", "suprageniculate nucleus": "Suprageniculate nucleus",
    "ventral anterior nucleus": "Ventral anterior thalamic nucleus",
    "ventral intermediate nucleus": "Ventral intermediate nucleus",
    "ventral lateral complex": "Ventral lateral thalamic nucleus",
    "ventral medial complex": "Ventral medial thalamic nucleus",
    "ventral posterolateral nucleus": "Ventral posterolateral nucleus",
    "ventral posteromedial nucleus": "Ventral posteromedial nucleus",
    "ventral posterior inferior nucleus": "Ventral posterior inferior nucleus",
    "medial septal nucleus": "Medial septal nucleus (Ch1-2)",
}
# FCAT entries covered by part of an atlas structure: they get its keys but keep their own name and terms.
PART = {
    "emboliform nucleus": ["julich:Cerebellum-Ninterp"], "globose nucleus": ["julich:Cerebellum-Ninterp"],
    "anterior ventrolateral nucleus": ["julich:Thalamus-VLA"], "posterior ventrolateral nucleus": ["julich:Thalamus-VLP"],
    "magnocellular division of ventral anterior nucleus": ["julich:Thalamus-VAmc"],
    "parvicellular part of ventral posteromedial nucleus": ["julich:Thalamus-VPMpc"],
    "medial ventral nucleus": ["julich:Thalamus-MV"],
    "vertical limb of diagonal band": ["julich:BasalForebrain-Ch-123"],
    "lateral part of nucleus accumbens": ["julich:VentralStriatum-AcbL"],
    "medial part of nucleus accumbens": ["julich:VentralStriatum-AcbM"],
}
julich_labels = {l["label"] for l in json.load(open(os.path.join(data, "julich_meta.json")))["labels"]}
by_name = {name: (keys, terms) for name, keys, terms in ATLAS}
for k, v in SAME.items():
    assert k in cat and v in by_name, (k, v)
for k in PART:
    assert k in cat, k
used = set()
for k, v in SAME.items():
    keys, terms = by_name[v]
    cat[k].update(name=v, atlas_keys=list(keys), terms=terms, context=None)
    used.add(v)
for k, keys in PART.items():
    cat[k]["atlas_keys"] = keys
REGION_OF = {"tha": "Diencephalon", "stn": "Diencephalon", "lh": "Diencephalon", "lgn": "Diencephalon", "mgn": "Diencephalon",
             "sn": "Midbrain", "rn": "Midbrain", "vta": "Midbrain", "pag": "Midbrain", "sco": "Midbrain", "ico": "Midbrain",
             "ppn": "Pons", "drn": "Midbrain", "mrn": "Pons"}
for name, keys, terms in ATLAS:
    bad = [k for k in keys if k.startswith("julich:") and k[7:] not in julich_labels]
    if bad:
        print("warning: unknown Julich labels", bad)
    if name in used:
        continue
    k = keys[0]
    if k.startswith("massp:"):
        region = REGION_OF.get(k[6:], "Basal forebrain / basal ganglia")
    else:
        g = k[7:].split("-")[0]
        region = {"Thalamus": "Diencephalon", "Subthalamus": "Diencephalon", "Metathalamus": "Diencephalon",
                  "Midbrain": "Midbrain", "Cerebellum": "Cerebellum"}.get(g, "Basal forebrain / basal ganglia")
    cat["atlas:" + name] = dict(name=name, region=region, source="atlas", atlas_keys=list(keys), terms=terms, context=None)

# Common synonyms for FCAT names whose official form is rarely used in papers.
SYN = {
    "dorsal nucleus of vagus nerve": ["dorsal motor nucleus of the vagus", "dorsal motor nucleus of vagus", "dorsal vagal nucleus"],
    "principal sensory nucleus of trigeminal nerve": ["principal sensory trigeminal nucleus", "main sensory trigeminal nucleus"],
    "mesencephalic nucleus of trigeminal nerve": ["mesencephalic trigeminal nucleus", "mesencephalic nucleus of the trigeminal"],
    "spinal nucleus of the trigeminal nerve": ["spinal trigeminal nucleus", "spinal nucleus of the trigeminal"],
    "motor nucleus of trigeminal nerve": ["trigeminal motor nucleus", "motor trigeminal nucleus"],
    "anterior nucleus of thalamus": ["anterior thalamic nucleus", "anterior thalamic nuclei", "anterior nucleus of the thalamus"],
    "reticulotegmental nucleus": ["nucleus reticularis tegmenti pontis", "reticulotegmental nucleus"],
    "posterior nucleus of hypothalamus": ["posterior hypothalamic nucleus", "posterior hypothalamus"],
    "hypoglossal nerve nucleus": ["hypoglossal nucleus"], "nucleus of trochlear nerve": ["trochlear nucleus"],
    "nucleus of oculomotor nerve": ["oculomotor nucleus"], "nucleus paraventricularis hypothalami": ["paraventricular nucleus of the hypothalamus", "hypothalamic paraventricular nucleus"],
    "supra-optic nucleus": ["supraoptic nucleus"], "central gray substance": ["periaqueductal gray", "periaqueductal grey"],
    "innominate substance": ["substantia innominata"], "amygdaloid body": ["amygdala"],
    "inferior olivary complex": ["inferior olive", "inferior olivary nucleus"], "caerulean nucleus": ["locus coeruleus", "locus ceruleus"],
    "pineal body": ["pineal gland"], "lentiform nucleus": ["lentiform nucleus", "lenticular nucleus"],
    "nuclei of perizonal fields": ["fields of forel", "forel's field"],
    "lateral hypothalamic area": ["lateral hypothalamus"], "medial geniculate body": ["medial geniculate nucleus"],
}
for k, terms in SYN.items():
    if k in cat:
        cat[k]["terms"] = list(dict.fromkeys(cat[k]["terms"] + terms))

# More common names, written as papers use them (keyed by FCAT name, lower case, "the" dropped).
COMMON = {
    "principal inferior olivary nucleus": ["principal olive", "principal olivary nucleus"],
    "dorsal accessory inferior olivary nucleus": ["dorsal accessory olive", "dorsal accessory olivary nucleus"],
    "medial accessory inferior olivary nucleus": ["medial accessory olive", "medial accessory olivary nucleus"],
    "solitary tract nuclear complex": ["nucleus of the solitary tract", "nucleus tractus solitarius", "solitary nucleus"],
    "arcuate nucleus of medulla": ["medullary arcuate nucleus"],
    "obscurus raphe nucleus": ["raphe obscurus"], "pallidal raphe nucleus": ["raphe pallidus"],
    "magnus raphe nucleus": ["raphe magnus"], "pontine nuclear group": ["pontine nuclei"],
    "posterior cochlear nucleus": ["dorsal cochlear nucleus"], "anterior cochlear nucleus": ["ventral cochlear nucleus"],
    "subcaerulean nucleus": ["subcoeruleus", "subcoerulear nucleus", "subceruleus"],
    "retrorubral part of substantia nigra": ["retrorubral field", "retrorubral area"],
    "interfascicular nucleus of ventral tegmental area": ["interfascicular nucleus"],
    "inferior linear nucleus": ["caudal linear nucleus"], "superior linear nucleus": ["rostral linear nucleus"],
    "compact part of pedunculopontine tegmental nucleus": ["pedunculopontine nucleus pars compacta", "pedunculopontine tegmental nucleus pars compacta"],
    "dissipated part of pedunculopontine tegmental nucleus": ["pars dissipata"],
    "set of accessory nuclei of oculomotor nerve": ["edinger-westphal nucleus", "edinger westphal nucleus"],
    "dorsal accessory nucleus of optic tract": ["dorsal terminal nucleus"],
    "lateral accessory nucleus of optic tract": ["lateral terminal nucleus"],
    "medial accessory nucleus of optic tract": ["medial terminal nucleus"],
    "set of accessory nuclei of optic tract": ["accessory optic nuclei", "accessory optic system"],
    "superficial gray layer of superior colliculus": ["superficial layers of the superior colliculus"],
    "middle gray layer of superior colliculus": ["intermediate layers of the superior colliculus", "intermediate gray layer"],
    "deep gray layer of superior colliculus": ["deep layers of the superior colliculus"],
    "intralaminar nuclei of thalamus": ["intralaminar thalamic nuclei", "intralaminar nuclei", "intralaminar thalamus"],
    "median nuclei of thalamus": ["midline thalamic nuclei", "midline thalamus"],
    "medial nuclei of thalamus": ["medial thalamus", "medial thalamic nuclei"],
    "posterior nuclear group of thalamus": ["posterior thalamic nuclear group", "posterior thalamic nuclei"],
    "parvicellular part of medial dorsal nucleus": ["parvocellular mediodorsal", "mediodorsal nucleus pars parvocellularis"],
    "magnocellular part of medial dorsal nucleus": ["magnocellular mediodorsal", "mediodorsal nucleus pars magnocellularis"],
    "paralaminar part of medial dorsal nucleus": ["paralaminar mediodorsal"],
    "rhomboidal nucleus": ["rhomboid nucleus", "rhomboid thalamic nucleus"],
    "anterior ventrolateral nucleus": ["ventral lateral anterior nucleus", "ventrolateral anterior nucleus"],
    "posterior ventrolateral nucleus": ["ventral lateral posterior nucleus", "ventrolateral posterior nucleus"],
    "magnocellular division of ventral anterior nucleus": ["ventral anterior nucleus pars magnocellularis", "magnocellular ventral anterior"],
    "nucleus of medial field": ["field h of forel", "forel's field h"],
    "nucleus of dorsal field": ["field h1", "h1 field of forel"], "nucleus of ventral field": ["field h2", "h2 field of forel"],
    "koniocellular layer of dorsal nucleus of lateral geniculate body": ["koniocellular layers", "koniocellular layer"],
    "magnocellular layer of dorsal nucleus of lateral geniculate body": ["magnocellular layers of the lateral geniculate", "magnocellular lgn"],
    "parvocellular layer of dorsal nucleus of lateral geniculate body": ["parvocellular layers of the lateral geniculate", "parvocellular lgn"],
    "ventral nucleus of lateral geniculate body": ["ventral lateral geniculate nucleus", "ventral lateral geniculate"],
    "dorsal nucleus of medial geniculate body": ["dorsal medial geniculate"], "ventral nucleus of medial geniculate body": ["ventral medial geniculate"],
    "lateral nucleus of mammillary body": ["lateral mammillary nucleus"], "medial nucleus of mammillary body": ["medial mammillary nucleus"],
    "infundibulum of neurohypophysis": ["pituitary stalk", "infundibular stalk"],
    "neural lobe of neurohypophysis": ["posterior pituitary", "neural lobe of the pituitary"],
    "olfactory islets": ["islands of calleja", "islets of calleja"],
    "vascular organ of lamina terminalis": ["organum vasculosum of the lamina terminalis", "organum vasculosum laminae terminalis"],
    "motor nucleus of facial nerve": ["facial motor nucleus", "facial nucleus"],
    "caudal part of spinal nucleus of trigeminal nerve": ["subnucleus caudalis", "trigeminal nucleus caudalis", "spinal trigeminal nucleus caudalis"],
    "interpolar part of spinal nucleus of trigeminal nerve": ["subnucleus interpolaris", "trigeminal nucleus interpolaris"],
    "oral subnucleus of spinal nucleus of trigeminal nerve": ["subnucleus oralis", "trigeminal nucleus oralis"],
    "spinal nucleus of trigeminal nerve": ["spinal trigeminal nucleus"],
    "choroid plexus of cerebral hemisphere": ["choroid plexus"],
    "set of parabrachial nuclei": ["parabrachial nucleus"], "set of raphe nuclei": ["raphe nuclei"],
}
NOUN = {"thalamus": "thalamic", "hypothalamus": "hypothalamic", "pons": "pontine", "mammillary body": "mammillary",
        "trapezoid body": "trapezoid"}
def variants(name):
    """Rule-based spellings: drop "set of", add "the", "<x> nucleus" for "nucleus of <x> nerve", "<adj> nucleus"
    for "nucleus of thalamus/pons", grey/gray, parvicellular/parvocellular."""
    out = []
    n = name[7:] if name.startswith("set of ") else name
    out.append(n)
    m = re.fullmatch(r"(.*?)\bnucleus of (\w+) nerve", n)
    if m:
        out += [f"{m.group(1)}{m.group(2)} nucleus".strip(), f"{m.group(1)}{m.group(2)} nerve nucleus".strip()]
    m = re.fullmatch(r"(\w+) nerve nucleus", n)
    if m:
        out.append(f"{m.group(1)} nucleus")
    for noun, adj in NOUN.items():
        m = re.fullmatch(rf"(.*) (nucleus|nuclei|area|region) of {noun}", n)
        if m:
            out.append(f"{m.group(1)} {adj} {m.group(2)}")
    out += [re.sub(r"\bof (?!the\b)", "of the ", v) for v in list(out) if " of " in v]
    out += [v.replace("gray", "grey") for v in out if "gray" in v]
    out += [v.replace("parvicellular", "parvocellular") for v in out if "parvicellular" in v]
    return out
# Names that are unambiguous without a region word.
UNAMBIGUOUS = re.compile(r"pulvinar|centromedian|parafascicular|suprageniculate|reuniens|rhomboid|parataenial|geniculate|"
                         r"intralaminar|mammillary|supraoptic|suprachiasmatic|preoptic|emboliform|globose|fastigial|"
                         r"infundibul|limitans|koniocellular|field")
for k, d in cat.items():
    if d["source"] != "fcat" or k in SAME:  # SAME entries already have curated terms
        continue
    base = re.sub(r" \(.*\)$", "", k).replace(" the ", " ")
    extra = variants(base) + COMMON.get(base, [])
    d["terms"] = list(dict.fromkeys(d["terms"] + extra))
    if d.get("context") and UNAMBIGUOUS.search(k):
        d["context"] = None

# ---- 3. PubMed counts ----
def query(terms, context=None):
    q = " OR ".join(f'"{t}"[Title/Abstract]' for t in terms)
    return f"({q}) AND {context}[Title/Abstract]" if context else q

def count(terms, context=None):
    url = ("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&rettype=count&retmode=json&term="
           + urllib.parse.quote(query(terms, context)))
    for attempt in range(4):
        try:
            return int(json.loads(get(url))["esearchresult"]["count"])
        except Exception:
            time.sleep(2 + attempt * 2)
    return None

items = list(cat.values())
for i, d in enumerate(items):
    terms = d.setdefault("terms", [d["name"].lower()])
    ctx = d.pop("context", None)
    d["papers"] = count(terms, ctx)
    d["pubmed_url"] = "https://pubmed.ncbi.nlm.nih.gov/?term=" + urllib.parse.quote(query(terms, ctx))
    time.sleep(0.4)
    if i % 25 == 0:
        print(i, d["name"], d["papers"], flush=True)

fcat = [d for d in items if d["source"] == "fcat"]
out = dict(
    note=("Structure names are the FCAT Terminologia Anatomica subcortical list used by Keuken et al. 2018 "
          "(Forstmann lab), plus atlas structures that list does not name. Alkemade et al. 2013 counted 455 "
          "structures in the same terminology; the 2018 file has 424 entries, some listed twice. Paper counts are "
          "PubMed records with the name (or listed synonyms) in the title or abstract, any species, so ambiguous "
          "names are over- or under-counted."),
    built=time.strftime("%Y-%m-%d"),
    reference_total=len(fcat),
    reference=("Keuken et al. 2018, Sci Rep, doi:10.1038/s41598-018-33796-y; list at osf.io/nf482. "
               "455 figure: Alkemade, Keuken & Forstmann 2013, Front Neuroanat, doi:10.3389/fnana.2013.00040"),
    structures=items,
)
json.dump(out, open(os.path.join(data, "darkmatter.json"), "w"), indent=0)
print(len(fcat), "FCAT structures;", sum(1 for d in fcat if d.get("atlas_keys")), "of them mapped;",
      len(items) - len(fcat), "atlas extras")
