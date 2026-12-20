"""Build the "dark matter" catalogue: subcortical grey-matter structures, how many
PubMed papers mention each, and whether the viewer has a 3D map of it.

Sources:
  * Terminologia Anatomica (TA98) terms for the brainstem, diencephalon and basal
    forebrain, taken from Wikidata (property P1323). Wikidata covers only part of TA98,
    so this list is provisional: Alkemade et al. 2013 counted 455 subcortical grey-matter
    structures in the full TA98.
  * Every subcortical structure in MASSP 2.0 and Julich-Brain v3.1 (data/*_meta.json).
Paper counts: PubMed E-utilities esearch, "<name or synonym>"[Title/Abstract] OR ... (all species).
Usage: python build_darkmatter.py <data folder>
"""
import csv, io, json, os, re, sys, time, urllib.parse, urllib.request

data = sys.argv[1]
UA = {"User-Agent": "brain-viewer-dark-matter/0.1"}

def get(url, accept=None):
    req = urllib.request.Request(url, headers=dict(UA, **({"Accept": accept} if accept else {})))
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode()

# ---- 1. TA98 subcortical grey matter from Wikidata ----
q = ('SELECT ?item ?ta ?label WHERE { ?item wdt:P1323 ?ta . FILTER(STRSTARTS(?ta, "A14.1.0")) '
     '?item rdfs:label ?label FILTER(LANG(?label)="en") }')
# A cached copy of the query result (tools/ta98_cns_wikidata.csv) is used when present,
# because the Wikidata query service rate-limits heavily.
cached = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ta98_cns_wikidata.csv")
text = open(cached).read() if os.path.exists(cached) else \
    get("https://query.wikidata.org/sparql?query=" + urllib.parse.quote(q), accept="text/csv")
rows = list(csv.DictReader(io.StringIO(text)))
REGION = {"A14.1.04": "Medulla", "A14.1.05": "Pons", "A14.1.06": "Midbrain",
          "A14.1.08": "Diencephalon", "A14.1.09": "Basal forebrain / basal ganglia"}
KEEP = re.compile(r"nucle|ganglion|substantia|area|grey|gray|colliculus|claustrum|habenul|zona incerta|locus|"
                  r"pulvinar|geniculate|septal|nigra|amygd|putamen|caudate|pallid|accumbens|mammillary|"
                  r"subthalam|preoptic|olive|tuber|island", re.I)
DROP = re.compile(r"tract|fasciculus|lemniscus|commissure|sulcus|adhesion|stria|taenia|peduncle|capsule|"
                  r"radiation|^grey matter|^gray matter|^white matter|list of|lamina|fibers|fibres|decussation|"
                  r"cortex|gyrus|lobe|ventricle|recess|trigone|body$|tegmentum$|^epithalamus$|^thalamus$|"
                  r"^hypothalamus$|^subthalamus$|^metathalamus$|^raphe nuclei$|nuclei$|cerebral|basal nuclei", re.I)
cat = {}
for r in rows:
    sec = r["ta"][:8]
    if sec not in REGION:
        continue
    name = r["label"].strip()
    if not KEEP.search(name) or DROP.search(name):
        continue
    key = name.lower()
    if key not in cat:
        cat[key] = dict(name=name[0].upper() + name[1:], ta98=r["ta"], region=REGION[sec], source="TA98 (Wikidata)")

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
# TA98 names (lower case) that are the same structure as an atlas entry above.
TA_ALIAS = {
    "medial dorsal nucleus": "Mediodorsal thalamic nucleus",
    "lateral dorsal nucleus of thalamus": "Lateral dorsal thalamic nucleus",
    "lateral posterior nucleus of thalamus": "Lateral posterior thalamic nucleus",
    "lateral habenular nucleus": "Lateral habenular nucleus",
    "nucleus basalis": "Basal nucleus of Meynert",
    "basal nucleus": "Basal nucleus of Meynert",
}
julich_labels = {l["label"] for l in json.load(open(os.path.join(data, "julich_meta.json")))["labels"]}
for name, keys, terms in ATLAS:
    bad = [k for k in keys if k.startswith("julich:") and k[7:] not in julich_labels]
    if bad:
        print("warning: unknown Julich labels", bad)
    hit = next((cat[t.lower()] for t in [name] + terms if t.lower() in cat), None)
    if hit is None:
        hit = next((cat[k] for k, v in TA_ALIAS.items() if v == name and k in cat), None)
    if hit is None:
        hit = cat.setdefault(name.lower(), dict(name=name, ta98="", region="", source="atlas"))
    else:
        hit["name"] = name
    hit["atlas_keys"] = sorted(set(hit.get("atlas_keys", []) + keys))
    hit["terms"] = terms

# Common synonyms for TA98 names whose official form is rarely used in papers.
TA_TERMS = {
    "dorsal nucleus of vagus nerve": ["dorsal motor nucleus of the vagus", "dorsal motor nucleus of vagus", "dorsal vagal nucleus"],
    "principal sensory nucleus of trigeminal nerve": ["principal sensory trigeminal nucleus", "main sensory trigeminal nucleus", "principal trigeminal nucleus"],
    "mesencephalic nucleus of trigeminal nerve": ["mesencephalic trigeminal nucleus", "mesencephalic nucleus of the trigeminal"],
    "anterior nuclei of thalamus": ["anterior thalamic nucleus", "anterior thalamic nuclei", "anterior nucleus of the thalamus"],
    "midline nuclear group": ["midline thalamic nuclei", "midline thalamus"],
    "tegmental pontine reticular nucleus": ["nucleus reticularis tegmenti pontis", "reticulotegmental nucleus"],
    "posterior nucleus of hypothalamus": ["posterior hypothalamic nucleus", "posterior hypothalamus"],
    "superior salivary nucleus": ["superior salivatory nucleus", "superior salivary nucleus"],
    "gracile tubercle": ["gracile tubercle", "gracile nucleus"],
}
for k, terms in TA_TERMS.items():
    if k in cat and "terms" not in cat[k]:
        cat[k]["terms"] = [k] + terms

REGION_OF = {"tha": "Diencephalon", "stn": "Diencephalon", "lh": "Diencephalon", "lgn": "Diencephalon", "mgn": "Diencephalon",
             "sn": "Midbrain", "rn": "Midbrain", "vta": "Midbrain", "pag": "Midbrain", "sco": "Midbrain", "ico": "Midbrain",
             "ppn": "Pons", "drn": "Midbrain", "mrn": "Pons"}
for d in cat.values():
    if d.get("region") or not d.get("atlas_keys"):
        continue
    k = d["atlas_keys"][0]
    if k.startswith("massp:"):
        d["region"] = REGION_OF.get(k[6:], "Basal forebrain / basal ganglia")
    else:
        g = k[7:].split("-")[0]
        d["region"] = {"Thalamus": "Diencephalon", "Subthalamus": "Diencephalon", "Metathalamus": "Diencephalon",
                       "Midbrain": "Midbrain", "Cerebellum": "Cerebellum"}.get(g, "Basal forebrain / basal ganglia")

# ---- 3. PubMed counts ----
def query(terms):
    return " OR ".join(f'"{t}"[Title/Abstract]' for t in terms)

def count(terms):
    url = ("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&rettype=count&retmode=json&term="
           + urllib.parse.quote(query(terms)))
    for attempt in range(4):
        try:
            return int(json.loads(get(url))["esearchresult"]["count"])
        except Exception:
            time.sleep(2 + attempt * 2)
    return None

items = sorted(cat.values(), key=lambda d: d["name"].lower())
for i, d in enumerate(items):
    terms = d.setdefault("terms", [d["name"].lower()])
    d["papers"] = count(terms)
    d["pubmed_url"] = "https://pubmed.ncbi.nlm.nih.gov/?term=" + urllib.parse.quote(query(terms))
    time.sleep(0.4)
    if i % 25 == 0:
        print(i, d["name"], d["papers"], flush=True)

out = dict(
    note=("Provisional catalogue. Names from Terminologia Anatomica via Wikidata (partial coverage) plus the "
          "subcortical structures of the viewer's atlases. Paper counts are PubMed records with the name (or listed "
          "synonyms) in the title or abstract, any species, so ambiguous names are over- or under-counted."),
    built=time.strftime("%Y-%m-%d"),
    reference_total=455,
    reference="Alkemade, Keuken & Forstmann 2013, Front Neuroanat, doi:10.3389/fnana.2013.00040",
    structures=items,
)
json.dump(out, open(os.path.join(data, "darkmatter.json"), "w"), indent=0)
print(len(items), "structures;", sum(1 for d in items if d.get("atlas_keys")), "mapped in the viewer")
