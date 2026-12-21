"""Give every unmapped structure in data/darkmatter.json an approximate MNI position, so the
viewer can show the "dark matter" as dots.

These are NOT measured locations. Each structure is matched by name to a hand-placed anchor for
its anatomical neighbourhood (MNI152 2009, mm, left hemisphere), and structures that share an
anchor are spread a few mm apart so they don't sit on top of each other. Paired structures get a
dot on each side; midline ones (raphe, median, linear nuclei...) one dot at x = 0.
Region-level terms (e.g. "rhombencephalon", "thalamus") get no dot.
Usage: python place_darkmatter.py <data folder>
"""
import json, math, os, re, sys

path = os.path.join(sys.argv[1], "darkmatter.json")
dm = json.load(open(path))

# (pattern, anchor name, (x, y, z) for the left side). First match wins; order matters.
ANCHORS = [
    (r"gracile|cuneate|pericuneate|cell nest|shell region|cell group [xz]", "dorsal column nuclei", (-4, -47, -57)),
    (r"spinal nucleus of (the )?trigeminal|retrotrigeminal|peritrigeminal|subtrigeminal|paratrigeminal", "spinal trigeminal nucleus", (-8, -43, -50)),
    (r"olivary|olive|hilum of inferior", "inferior olive", (-6, -36, -53)),
    (r"solitar|vagus|vagal|area postrema|commissural nucleus", "dorsal vagal complex", (-4, -44, -49)),
    (r"hypoglossal|intercalat|prepositus|roller", "hypoglossal area", (-2, -44, -51)),
    (r"vestibular", "vestibular nuclei", (-11, -40, -40)),
    (r"cochlear", "cochlear nuclei", (-15, -41, -41)),
    (r"ambiguus|retroambiguus|retro-ambiguus|retrofacial|lateral reticular|arcuate nucleus of medulla|subhypoglossal|pontobulbar|endolemniscal|marginal nucleus of restiform", "ventrolateral medulla", (-7, -40, -52)),
    (r"obscurus|pallidal raphe|magnus raphe|raphe nuclei", "medullary raphe", (0, -38, -47)),
    (r"gigantocellular|paramedian reticular|central reticular|parvocellular reticular|reticular nuclei|supraspinal|intermediate reticular|medial reticular|ventral reticular", "medullary reticular formation", (-5, -40, -46)),
    (r"obex|tenia of fourth|vestibular area|area vestibularis", "fourth ventricle floor", (0, -46, -42)),
    (r"nucleus of pons|nuclei of pons|pontine nuclear|peduncular nucleus of pons", "basilar pons", (-7, -24, -36)),
    (r"principal sensory nucleus of trigeminal|motor nucleus of trigeminal|trigeminal", "trigeminal nuclei", (-9, -32, -30)),
    (r"facial|abducens|salivatory|salivary|lacrimal", "facial and abducens nuclei", (-6, -38, -36)),
    (r"olivary nucleus|periolivary|trapezoid|superior olive", "superior olive", (-9, -34, -36)),
    (r"lateral lemniscus|sagulum|supralemniscal|paralemniscal", "lateral lemniscus", (-12, -34, -22)),
    (r"parabrachial|caerul|coerul|ceruleus", "parabrachial area", (-6, -38, -24)),
    (r"pontine reticular|pontine raphe|median raphe|superior central|reticulotegmental|tegmental nucleus|tegmental pontine", "pontine tegmentum", (-3, -32, -27)),
    (r"choroid plexus", "choroid plexus", (-28, -40, 10)),
    (r"substantia nigra|paranigral|parabrachial pigmented|retrorubral", "substantia nigra", (-10, -18, -12)),
    (r"oculomotor|edinger|accessory nuclei of oculomotor|visceral nuclei", "oculomotor complex", (-2, -25, -10)),
    (r"trochlear", "trochlear nucleus", (-3, -32, -14)),
    (r"posterior commissure|precommissural|interstitial nucleus of medial longitudinal|interstitial nuclei of medial longitudinal", "rostral midbrain tegmentum", (-3, -27, -1)),
    (r"accessory nucleus of optic tract|accessory nuclei of optic tract", "accessory optic nuclei", (-9, -23, -8)),
    (r"interpeduncular|linear nucleus|interfascicular", "ventral midline midbrain", (0, -17, -15)),
    (r"red nucleus", "red nucleus", (-5, -21, -9)),
    (r"pedunculopontine|cuneiform|subcuneiform|subbrachial|parabigeminal|peripeduncular|parapeduncular|laterodorsal tegmental", "mesopontine tegmentum", (-8, -31, -14)),
    (r"inferior colliculus", "inferior colliculus", (-5, -38, -10)),
    (r"superior colliculus|tectum", "superior colliculus", (-4, -32, -4)),
    (r"central gray|grey substance|periaqueductal", "periaqueductal grey", (-2, -30, -8)),
    (r"reticular formation", "midbrain reticular formation", (-6, -26, -8)),
    (r"dentate", "dentate nucleus", (-15, -57, -34)),
    (r"emboliform|globose|interpos", "interposed nuclei", (-10, -56, -30)),
    (r"fastigial", "fastigial nucleus", (-4, -56, -28)),
    (r"habenul", "habenula", (-3, -26, 3)),
    (r"pineal", "pineal gland", (0, -32, 2)),
    (r"pretectal|nucleus of optic tract", "pretectum", (-6, -28, 0)),
    (r"anterior nucleus of thalamus|anterodorsal|anteromedial|anteroventral", "anterior thalamus", (-7, -8, 10)),
    (r"medial dorsal|dorsomedial nucleus$|medial nuclei of thalamus", "mediodorsal thalamus", (-5, -16, 8)),
    (r"median nuclei of thalamus|paraventricular nuclei of thalamus|paraventricular nucleus of thalamus|parataenial|reuniens|rhomboid|medial ventral nucleus", "midline thalamus", (-2, -14, 6)),
    (r"intralaminar|central lateral|central medial|centromedian|paracentral|parafascicular", "intralaminar thalamus", (-8, -19, 5)),
    (r"pulvinar", "pulvinar", (-16, -28, 6)),
    (r"dorsal nuclei of thalamus|lateral dorsal|lateral posterior", "dorsal thalamus", (-13, -18, 12)),
    (r"posterior nuclear group|limitans|suprageniculate|^posterior nucleus$", "posterior thalamus", (-14, -24, 0)),
    (r"thalamic reticular", "reticular thalamic nucleus", (-19, -14, 6)),
    (r"^ventral (anterior|lateral|medial|posterior|intermediate|nuclear)|ventrobasal|submedial|ventrolateral nucleus|ventral medial|of ventral (anterior|posteromedial)|ventral posterior", "ventral thalamus", (-14, -16, 2)),
    (r"perizonal|field|zona incerta", "fields of Forel", (-8, -14, -4)),
    (r"lateral geniculate|koniocellular|intergeniculate", "lateral geniculate", (-22, -26, -4)),
    (r"medial geniculate", "medial geniculate", (-16, -26, -4)),
    (r"neurohypophysis|infundibulum", "pituitary stalk", (0, 0, -24)),
    (r"vascular organ|organum vasculosum", "lamina terminalis", (0, 6, -10)),
    (r"suprachiasmatic", "suprachiasmatic nucleus", (-2, 2, -14)),
    (r"supra-?optic", "supraoptic nucleus", (-10, 0, -14)),
    (r"preoptic|anterior hypothalamic|interstitial nuclei of anterior hypothalamus|anterior periventricular", "anterior hypothalamus", (-4, 2, -8)),
    (r"paraventricularis hypothalami|paraventricular nucleus of hypothalamus", "paraventricular hypothalamus", (-3, -4, -4)),
    (r"mammil|supramammillary|posterior hypothalamic|posterior nucleus of hypothalamus", "posterior hypothalamus", (-3, -10, -12)),
    (r"lateral hypothalamic|lateral zone|perifornical|lateral tuberal|tuberomammillary", "lateral hypothalamus", (-7, -6, -10)),
    (r"arcuate|infundibular|ventromedial|retrochiasmatic|periventricular", "tuberal hypothalamus", (-3, -3, -12)),
    (r"hypothalam|dorsomedial|endopeduncular|ansa lenticularis", "hypothalamus", (-5, -6, -8)),
    (r"amygdal|periamygdaloid|lateral olfactory tract", "amygdala", (-22, -4, -20)),
    (r"stria terminalis", "bed nucleus of the stria terminalis", (-6, 2, 0)),
    (r"basal nucleus|innominate|basal substance|sublenticular", "substantia innominata", (-16, 2, -10)),
    (r"diagonal band", "diagonal band", (-6, 6, -10)),
    (r"olfactory bulb", "olfactory bulb", (-10, 40, -24)),
    (r"anterior olfactory", "anterior olfactory nucleus", (-14, 30, -22)),
    (r"olfactory (tubercle|islets)|islands of calleja", "olfactory tubercle", (-14, 10, -14)),
    (r"olfactory|perforated", "olfactory trigone", (-15, 18, -18)),
    (r"septal|septofimbrial", "septum", (-3, 10, 4)),
    (r"subfornical", "subfornical organ", (0, -2, 14)),
    (r"accumbens|ventral striatum", "nucleus accumbens", (-10, 12, -8)),
    (r"head of caudate", "caudate head", (-12, 14, 8)),
    (r"body of caudate", "caudate body", (-15, -2, 18)),
    (r"tail of caudate", "caudate tail", (-26, -26, 8)),
    (r"globus pallidus|pallidum", "globus pallidus", (-18, -3, -1)),
    (r"lentiform|lenticular|striatum|putamen", "lentiform nucleus", (-22, 2, 0)),
]
REGION_TERMS = re.compile(r"^(rhombencephalon|myelencephalon|metencephalon|pons|mesencephalon|prosencephalon|"
                          r"diencephalon|telencephalon|telecephalon|epithalamus|thalamus|subthalamus|metathalamus|hypothalamus|"
                          r"basal forebrain|basal nuclei|medulla oblongata|zones of hypothalamus|midbrain tectum|"
                          r"set of reticular nuclei|reticular formation|corpus striatum|striatum|pallidum)$")
MIDLINE = re.compile(r"raphe|median|linear|interfascicular|interpeduncular|obex|tenia|pineal|subfornical|"
                     r"vascular organ|neurohypophysis|infundibulum of|superior central|paramedian|"
                     r"posterior commissure|precommissural|midline")
compiled = [(re.compile(p), name, xyz) for p, name, xyz in ANCHORS]
GOLDEN = math.pi * (3 - math.sqrt(5))
used = {}
placed = skipped = 0
for d in dm["structures"]:
    d.pop("approx_mm", None); d.pop("approx_near", None)
    if d.get("atlas_keys"):
        continue
    name = (d.get("fcat") or d["name"]).lower()
    if REGION_TERMS.match(name):
        skipped += 1
        continue
    hit = next(((n, xyz) for rx, n, xyz in compiled if rx.search(name)), None)
    if hit is None:
        print("no anchor:", name)
        continue
    anchor, (x, y, z) = hit
    k = used.get(anchor, 0); used[anchor] = k + 1
    # Spread structures that share an anchor on a small spiral (radius grows ~1.2 mm per ring).
    r = 1.6 * math.sqrt(k)
    dy, dz = r * math.cos(k * GOLDEN), r * math.sin(k * GOLDEN)
    pts = [[0.0, y + dy, z + dz]] if MIDLINE.search(name) else [[x, y + dy, z + dz], [-x, y + dy, z + dz]]
    d["approx_mm"] = [[round(v, 1) for v in p] for p in pts]
    d["approx_near"] = anchor
    placed += 1
dm["approx_note"] = ("Dots for unmapped structures are approximate: each is placed by name near a hand-picked "
                     "point for its anatomical neighbourhood, not from measured data.")
json.dump(dm, open(path, "w"), indent=0)
print(placed, "placed;", skipped, "region-level terms skipped")
