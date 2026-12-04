"""Internationalization (en / fr) for the data generator.

The data file is bilingual. The anatomy is authored in English; every
translatable *display* string (region names, group headings, projection-kind
labels, neurotransmitters, pathway labels + descriptions, circuit names) is
wrapped with :func:`_t` when the records are built, turning "Foo" into
``{"en": "Foo", "fr": FR["Foo"]}``. The viewer (js/data.js +
window.__I18N__.pick) collapses that to the chosen language.

FR is the single French translation source, keyed by the exact English string
(so a string used in several places is translated once and stays consistent).
A missing key is collected in :data:`_MISSING_TRANSLATIONS` and raised at build
time (see ``build_records``), so the data can never silently ship a
half-translated record. Source citations + URLs are intentionally NOT translated.

Per-hemisphere names are composed, not stored: English prefixes "Right "/"Left "
to the lowercased base name; French suffixes the gender/number-agreed
"droit/droite/droits/droites" (right) or "gauche/gauches" (left). A paired
entry may set ``fr_gender`` ("m" default, "f", "mp", "fp") for that agreement.
"""

from __future__ import annotations

_FR_RIGHT = {"m": "droit", "f": "droite", "mp": "droits", "fp": "droites"}
_FR_LEFT = {"m": "gauche", "f": "gauche", "mp": "gauches", "fp": "gauches"}

# English -> French for every translatable data string.
FR: dict[str, str] = {
    # Group headings
    "Lobes": "Lobes",
    "Basal ganglia / deep nuclei": "Ganglions de la base / noyaux profonds",
    "Diencephalon": "Diencéphale",
    "Limbic": "Système limbique",
    "Hindbrain": "Rhombencéphale",
    # Projection-kind labels (the functional class shown next to the molecule)
    "excitatory": "excitateur",
    "inhibitory": "inhibiteur",
    "dopaminergic": "dopaminergique",
    "cholinergic": "cholinergique",
    "neuroendocrine": "neuroendocrine",
    "serotonergic": "sérotoninergique",
    "noradrenergic": "noradrénergique",
    # Sign-mode legend headings (capitalized; distinct from the lowercase kind
    # labels above, which read inline as "Glutamate (excitatory)").
    "Excitatory": "Excitateur",
    "Inhibitory": "Inhibiteur",
    "Modulatory": "Modulateur",
    # Neurotransmitters
    "Glutamate": "Glutamate",
    "GABA": "GABA",
    "Dopamine": "Dopamine",
    "Acetylcholine": "Acétylcholine",
    "Releasing hormones": "Hormones de libération",
    # Structure base names
    "Frontal lobe": "Lobe frontal",
    "Parietal lobe": "Lobe pariétal",
    "Temporal lobe": "Lobe temporal",
    "Occipital lobe": "Lobe occipital",
    "Insula": "Insula",
    "Caudate nucleus": "Noyau caudé",
    "Putamen": "Putamen",
    "Globus pallidus": "Globus pallidus",
    "Thalamus": "Thalamus",
    "Subthalamic nucleus": "Noyau subthalamique",
    "Substantia nigra": "Substance noire",
    "Nucleus accumbens": "Noyau accumbens",
    "Claustrum": "Claustrum",
    "Hippocampus": "Hippocampe",
    "Amygdala": "Amygdale",
    "Cingulate gyrus": "Gyrus cingulaire",
    "Fornix": "Fornix",
    "Olfactory bulb": "Bulbe olfactif",
    "Septal nuclei": "Noyaux septaux",
    "Hypothalamus": "Hypothalamus",
    "Mammillary bodies": "Corps mammillaires",
    "Pineal gland": "Glande pinéale",
    "Pituitary gland": "Hypophyse",
    "Cerebellum": "Cervelet",
    "Midbrain": "Mésencéphale",
    "Pons": "Pont",
    "Medulla": "Bulbe rachidien",
    # Monoamine source nuclei + their group heading
    "Brainstem nuclei": "Noyaux du tronc cérébral",
    "Raphe nuclei": "Noyaux du raphé",
    "Locus coeruleus": "Locus cœruleus",
    "Ventral tegmental area": "Aire tegmentale ventrale",
    "Tuberomammillary nucleus": "Noyau tubéromammillaire",
    "Nucleus basalis of Meynert": "Noyau basal de Meynert",
    "Pedunculopontine nucleus": "Noyau pédonculopontin",
    "Laterodorsal tegmental nucleus": "Noyau tegmental latérodorsal",
    "Suprachiasmatic nucleus": "Noyau suprachiasmatique",
    "Periaqueductal gray": "Substance grise périaqueducale",
    "Area postrema": "Area postrema",
    # Circuit names
    "Direct pathway (motor)": "Voie directe (motrice)",
    "Indirect pathway": "Voie indirecte",
    "Nigrostriatal (dopamine)": "Voie nigrostriée (dopamine)",
    "Cortico-cerebellar (motor)": "Cortico-cérébelleux (moteur)",
    "Hippocampal / limbic (Papez)": "Hippocampique / limbique (Papez)",
    "Commissures (interhemispheric)": "Commissures (interhémisphériques)",
    # Projection labels
    "Corticostriatal (motor)": "Corticostriée (motrice)",
    "Corticostriatal (associative)": "Corticostriée (associative)",
    "Corticostriatal (parietal)": "Corticostriée (pariétale)",
    "Corticostriatal (temporal)": "Corticostriée (temporale)",
    "Hyperdirect (corticosubthalamic)": "Hyperdirecte (cortico-subthalamique)",
    "Striatopallidal (direct)": "Striatopallidale (directe)",
    "Striatonigral (direct)": "Striatonigrale (directe)",
    "Pallidosubthalamic (indirect)": "Pallidosubthalamique (indirecte)",
    "Subthalamopallidal": "Subthalamopallidale",
    "Nigrostriatal": "Nigrostriée",
    "Pallidothalamic": "Pallidothalamique",
    "Nigrothalamic": "Nigrothalamique",
    "Thalamocortical": "Thalamocorticale",
    "Corticothalamic (visual)": "Corticothalamique (visuelle)",
    "Corticopontine": "Corticopontique",
    "Pontocerebellar (mossy fibers)": "Pontocérébelleuse (fibres moussues)",
    "Cerebellothalamic (dentatothalamic)": "Cérébellothalamique (dentatothalamique)",
    "Perforant path": "Voie perforante",
    "Fornix (hippocampal output)": "Fornix (sortie hippocampique)",
    "Postcommissural fornix": "Fornix postcommissural",
    "Mammillothalamic tract": "Faisceau mammillothalamique",
    "Anterior thalamocingulate": "Thalamo-cingulaire antérieure",
    "Cingulum (to hippocampus)": "Cingulum (vers l'hippocampe)",
    "Olfactory projection (to amygdala)": "Projection olfactive (vers l'amygdale)",
    "Olfactory projection (to olfactory cortex)":
        "Projection olfactive (vers le cortex olfactif)",
    "Stria terminalis": "Strie terminale",
    "Hippocamposeptal projection": "Projection hippocamposeptale",
    "Septohippocampal pathway": "Voie septohippocampique",
    "Accumbens to ventral pallidum": "Accumbens vers pallidum ventral",
    "Hypothalamo-hypophyseal axis": "Axe hypothalamo-hypophysaire",
    "Corpus callosum (frontal)": "Corps calleux (frontal)",
    "Corpus callosum (parietal)": "Corps calleux (pariétal)",
    "Corpus callosum (splenium / occipital)": "Corps calleux (splénium / occipital)",
    "Anterior commissure": "Commissure antérieure",
    "Claustro-frontal projection": "Projection claustro-frontale",
    "Claustro-insular projection": "Projection claustro-insulaire",
    "Salience network link": "Lien du réseau de saillance",
    "Basolateral amygdala to accumbens": "Amygdale basolatérale vers accumbens",
    "Septohypothalamic projection": "Projection septo-hypothalamique",
    # Ascending monoamine system labels (the brainstem source nuclei)
    "Ascending serotonergic (prefrontal)":
        "Sérotoninergique ascendante (préfrontale)",
    "Ascending serotonergic (hippocampal)":
        "Sérotoninergique ascendante (hippocampique)",
    "Ascending serotonergic (amygdala)":
        "Sérotoninergique ascendante (amygdale)",
    "Ascending serotonergic (hypothalamic)":
        "Sérotoninergique ascendante (hypothalamique)",
    "Ascending noradrenergic (prefrontal)":
        "Noradrénergique ascendante (préfrontale)",
    "Ascending noradrenergic (hippocampal)":
        "Noradrénergique ascendante (hippocampique)",
    "Ascending noradrenergic (amygdala)":
        "Noradrénergique ascendante (amygdale)",
    "Ascending serotonergic (thalamic)":
        "Sérotoninergique ascendante (thalamique)",
    "Ascending serotonergic (parietal)":
        "Sérotoninergique ascendante (pariétale)",
    "Ascending serotonergic (temporal)":
        "Sérotoninergique ascendante (temporale)",
    "Ascending serotonergic (occipital)":
        "Sérotoninergique ascendante (occipitale)",
    "Ascending serotonergic (cingulate)":
        "Sérotoninergique ascendante (cingulaire)",
    "Ascending serotonergic (accumbens)":
        "Sérotoninergique ascendante (accumbens)",
    "Ascending serotonergic (caudate)":
        "Sérotoninergique ascendante (noyau caudé)",
    "Ascending serotonergic (putamen)":
        "Sérotoninergique ascendante (putamen)",
    "Ascending serotonergic (nigral)":
        "Sérotoninergique ascendante (nigrale)",
    "Ascending serotonergic (pallidal)":
        "Sérotoninergique ascendante (pallidale)",
    "Dorsal raphe serotonin projects to the globus pallidus.":
        "La sérotonine du raphé dorsal projette vers le globus pallidus.",
    "Noradrenergic (caudate)": "Noradrénergique (noyau caudé)",
    "Noradrenergic (putamen)": "Noradrénergique (putamen)",
    "Noradrenergic (pallidal)": "Noradrénergique (pallidale)",
    "Noradrenergic (nigral)": "Noradrénergique (nigrale)",
    "Locus coeruleus neurons project to the caudate nucleus.":
        "Les neurones du locus cœruleus projettent vers le noyau caudé.",
    "Locus coeruleus neurons project to the putamen.":
        "Les neurones du locus cœruleus projettent vers le putamen.",
    "Locus coeruleus neurons project to the internal pallidum.":
        "Les neurones du locus cœruleus projettent vers le pallidum interne.",
    "Locus coeruleus neurons project to the substantia nigra.":
        "Les neurones du locus cœruleus projettent vers la substance noire.",
    "Mesocortical (parietal)": "Mésocorticale (pariétale)",
    "Ventral tegmental dopamine neurons project to the parietal cortex (primate "
    "tract-tracing).":
        "Les neurones dopaminergiques de l'aire tegmentale ventrale projettent vers le "
        "cortex pariétal (traçage chez le primate).",
    "Ascending noradrenergic (thalamic)":
        "Noradrénergique ascendante (thalamique)",
    "Ascending noradrenergic (parietal)":
        "Noradrénergique ascendante (pariétale)",
    "Ascending noradrenergic (temporal)":
        "Noradrénergique ascendante (temporale)",
    "Ascending noradrenergic (occipital)":
        "Noradrénergique ascendante (occipitale)",
    "Ascending noradrenergic (cingulate)":
        "Noradrénergique ascendante (cingulaire)",
    "Ascending noradrenergic (hypothalamic)":
        "Noradrénergique ascendante (hypothalamique)",
    "Ascending noradrenergic (cerebellar)":
        "Noradrénergique ascendante (cérébelleuse)",
    "Mesolimbic (VTA)": "Mésolimbique (ATV)",
    "Mesocortical": "Mésocorticale",
    "Mesolimbic (amygdala)": "Mésolimbique (amygdale)",
    "Mesolimbic (hippocampal)": "Mésolimbique (hippocampique)",
    "Ascending histaminergic (prefrontal)":
        "Histaminergique ascendante (préfrontale)",
    "Ascending histaminergic (thalamic)":
        "Histaminergique ascendante (thalamique)",
    "Ascending histaminergic (hypothalamic)":
        "Histaminergique ascendante (hypothalamique)",
    "Ascending histaminergic (basal forebrain)":
        "Histaminergique ascendante (prosencéphale basal)",
    "Ascending histaminergic (parietal)":
        "Histaminergique ascendante (pariétale)",
    "Ascending histaminergic (temporal)":
        "Histaminergique ascendante (temporale)",
    "Ascending histaminergic (occipital)":
        "Histaminergique ascendante (occipitale)",
    "Ascending histaminergic (cingulate)":
        "Histaminergique ascendante (cingulaire)",
    "Ascending histaminergic (hippocampal)":
        "Histaminergique ascendante (hippocampique)",
    "Ascending histaminergic (amygdala)":
        "Histaminergique ascendante (amygdalienne)",
    "Ascending histaminergic (accumbens)":
        "Histaminergique ascendante (accumbens)",
    "Ascending histaminergic (caudate)":
        "Histaminergique ascendante (noyau caudé)",
    "Ascending histaminergic (putamen)":
        "Histaminergique ascendante (putamen)",
    "Ascending histaminergic (olfactory)":
        "Histaminergique ascendante (olfactive)",
    "Descending histaminergic (midbrain)":
        "Histaminergique descendante (mésencéphalique)",
    "Descending histaminergic (pontine)":
        "Histaminergique descendante (pontique)",
    "Descending histaminergic (medullary)":
        "Histaminergique descendante (bulbaire)",
    "Descending histaminergic (cerebellar)":
        "Histaminergique descendante (cérébelleuse)",
    "Pedunculopontine cholinergic (thalamic)":
        "Cholinergique pédonculopontine (thalamique)",
    "Laterodorsal tegmental cholinergic (thalamic)":
        "Cholinergique tegmentale latérodorsale (thalamique)",
    "Pedunculopontine cholinergic (VTA)":
        "Cholinergique pédonculopontine (ATV)",
    "Laterodorsal tegmental cholinergic (VTA)":
        "Cholinergique tegmentale latérodorsale (ATV)",
    "Periaqueductal gray to raphe (pain control)":
        "Substance grise périaqueducale vers le raphé (contrôle de la douleur)",
    "Mesopontine cholinergic (nigral)":
        "Cholinergique mésopontine (nigrale)",
    "Descending serotonergic (cerebellar)":
        "Sérotoninergique descendante (cérébelleuse)",
    "Descending serotonergic (medullary)":
        "Sérotoninergique descendante (bulbaire)",
    "Mesolimbic (septal)": "Mésolimbique (septale)",
    "Tectothalamic projection": "Projection tectothalamique",
    "Solitary tract to hypothalamus": "Faisceau solitaire vers l'hypothalamus",
    "Solitary tract to amygdala": "Faisceau solitaire vers l'amygdale",
    "Branching dopaminergic axons of the ventral midbrain reach the septal area.":
        "Les axones dopaminergiques ramifiés du mésencéphale ventral atteignent l'aire septale.",
    "The inferior colliculus relays hearing to the medial geniculate nucleus and the superior colliculus vision to the pulvinar.":
        "Le colliculus inférieur relaie l'audition vers le corps géniculé médial et le colliculus supérieur la vision vers le pulvinar.",
    "The nucleus of the solitary tract relays visceral (vagal, glossopharyngeal) signals to the paraventricular nucleus.":
        "Le noyau du faisceau solitaire relaie les signaux viscéraux (vagaux, glossopharyngiens) vers le noyau paraventriculaire.",
    "The nucleus of the solitary tract and ventrolateral medulla project to the central amygdaloid nucleus.":
        "Le noyau du faisceau solitaire et le bulbe ventrolatéral se projettent vers le noyau central de l'amygdale.",
    "Ascending serotonergic (septal)":
        "Sérotoninergique ascendante (septale)",
    "Ascending serotonergic (olfactory bulb)":
        "Sérotoninergique ascendante (bulbe olfactif)",
    "Noradrenergic (pontine)":
        "Noradrénergique (pontique)",
    "Noradrenergic (midbrain)":
        "Noradrénergique (mésencéphalique)",
    "Noradrenergic (medullary)":
        "Noradrénergique (bulbaire)",
    "Locus coeruleus noradrenaline reaches the tectum and periaqueductal grey of "
    "the midbrain.":
        "La noradrénaline du locus coeruleus atteint le tectum et la substance "
        "grise périaqueducale du mésencéphale.",
    "Locus coeruleus noradrenaline reaches the inferior olive in the medulla.":
        "La noradrénaline du locus coeruleus atteint l'olive inférieure du bulbe "
        "rachidien.",
    "Mesocortical (temporal)":
        "Mésocorticale (temporale)",
    "Mesocortical (cingulate)":
        "Mésocorticale (cingulaire)",
    "Ascending dopaminergic (thalamic)":
        "Dopaminergique ascendante (thalamique)",
    "Ascending dopaminergic (hypothalamic)":
        "Dopaminergique ascendante (hypothalamique)",
    "Dopaminergic (raphe)":
        "Dopaminergique (raphé)",
    "Dopaminergic (locus coeruleus)":
        "Dopaminergique (locus coeruleus)",
    "Raphe serotonin neurons project to the cerebellum.":
        "Les neurones sérotoninergiques du raphé se projettent vers le cervelet.",
    "Medullary raphe serotonin neurons project throughout the medulla, tuning "
    "pain, breathing and autonomic control.":
        "Les neurones sérotoninergiques du raphé bulbaire se projettent dans tout "
        "le bulbe rachidien, réglant douleur, respiration et contrôle autonome.",
    "Median raphe serotonin projects to the septum.":
        "La sérotonine du raphé médian se projette vers le septum.",
    "Dorsal raphe serotonin projects to the olfactory bulb.":
        "La sérotonine du raphé dorsal se projette vers le bulbe olfactif.",
    "Locus coeruleus noradrenaline reaches the pontine nuclei.":
        "La noradrénaline du locus coeruleus atteint les noyaux du pont.",
    "VTA dopamine projects to the temporal cortex.":
        "La dopamine de l'ATV se projette vers le cortex temporal.",
    "VTA dopamine reaches the cingulate cortex, one of its limbic targets.":
        "La dopamine de l'ATV atteint le cortex cingulaire, l'une de ses cibles "
        "limbiques.",
    "VTA (A10) dopamine innervates the thalamus.":
        "La dopamine de l'ATV (A10) innerve le thalamus.",
    "VTA (A10) dopamine innervates the hypothalamus.":
        "La dopamine de l'ATV (A10) innerve l'hypothalamus.",
    "VTA (A10) dopamine reaches the dorsal raphe nucleus.":
        "La dopamine de l'ATV (A10) atteint le noyau du raphé dorsal.",
    "VTA (A10) dopamine reaches the locus coeruleus.":
        "La dopamine de l'ATV (A10) atteint le locus coeruleus.",
    "Pedunculopontine cholinergic neurons excite the dopamine neurons of the VTA.":
        "Les neurones cholinergiques pédonculopontins excitent les neurones "
        "dopaminergiques de l'ATV.",
    "Laterodorsal tegmental cholinergic neurons excite the dopamine neurons of "
    "the VTA.":
        "Les neurones cholinergiques tegmentaux latérodorsaux excitent les neurones "
        "dopaminergiques de l'ATV.",
    "The periaqueductal gray drives the nucleus raphe magnus, the first relay of "
    "the descending pain-control system where opioids act.":
        "La substance grise périaqueducale active le noyau du raphé magnus, premier "
        "relais du système descendant de contrôle de la douleur, où agissent les "
        "opioïdes.",
    "Pedunculopontine cholinergic neurons excite the substantia nigra.":
        "Les neurones cholinergiques pédonculopontins excitent la substance noire.",
    "Pineal melatonin (suprachiasmatic)":
        "Mélatonine pinéale (suprachiasmatique)",
    "Basal forebrain cholinergic (frontal)":
        "Cholinergique du prosencéphale basal (frontale)",
    "Basal forebrain cholinergic (parietal)":
        "Cholinergique du prosencéphale basal (pariétale)",
    "Basal forebrain cholinergic (temporal)":
        "Cholinergique du prosencéphale basal (temporale)",
    "Basal forebrain cholinergic (occipital)":
        "Cholinergique du prosencéphale basal (occipitale)",
    "Basal forebrain cholinergic (cingulate)":
        "Cholinergique du prosencéphale basal (cingulaire)",
    "Basal forebrain cholinergic (amygdala)":
        "Cholinergique du prosencéphale basal (amygdalienne)",
    # Projection descriptions
    "Dorsal raphe serotonin neurons project diffusely to the prefrontal cortex, "
    "shaping mood and cognition.":
        "Les neurones sérotoninergiques du raphé dorsal projettent de façon "
        "diffuse vers le cortex préfrontal, modulant l'humeur et la cognition.",
    "Median raphe serotonin projects to the hippocampus.":
        "La sérotonine du raphé médian projette vers l'hippocampe.",
    "Raphe serotonin modulates the amygdala, tuning emotional reactivity.":
        "La sérotonine du raphé module l'amygdale, ajustant la réactivité "
        "émotionnelle.",
    "Raphe serotonin projects to the hypothalamus, influencing sleep, appetite "
    "and neuroendocrine rhythms.":
        "La sérotonine du raphé projette vers l'hypothalamus, influençant le "
        "sommeil, l'appétit et les rythmes neuroendocriniens.",
    "Locus coeruleus noradrenaline projects diffusely to the cortex, driving "
    "arousal and attention.":
        "La noradrénaline du locus cœruleus projette de façon diffuse vers le "
        "cortex, soutenant l'éveil et l'attention.",
    "Locus coeruleus noradrenaline projects to the hippocampus.":
        "La noradrénaline du locus cœruleus projette vers l'hippocampe.",
    "Locus coeruleus noradrenaline sharpens amygdala-dependent emotional "
    "memory.":
        "La noradrénaline du locus cœruleus renforce la mémoire émotionnelle "
        "dépendante de l'amygdale.",
    "Raphe serotonin projects to the thalamus, colouring the sensory traffic it "
    "relays to the cortex.":
        "La sérotonine du raphé projette vers le thalamus, colorant le trafic "
        "sensoriel qu'il relaie vers le cortex.",
    "Raphe serotonin fibers reach the parietal cortex.":
        "Les fibres sérotoninergiques du raphé atteignent le cortex pariétal.",
    "Raphe serotonin fibers reach the temporal cortex.":
        "Les fibres sérotoninergiques du raphé atteignent le cortex temporal.",
    "Raphe serotonin fibers reach the occipital cortex.":
        "Les fibres sérotoninergiques du raphé atteignent le cortex occipital.",
    "Raphe serotonin innervates the cingulate cortex, part of the mood "
    "circuitry an antidepressant acts on.":
        "La sérotonine du raphé innerve le cortex cingulaire, l'un des circuits "
        "de l'humeur sur lesquels agit un antidépresseur.",
    "Dorsal raphe serotonin projects to the ventral striatum, damping reward "
    "drive.":
        "La sérotonine du raphé dorsal projette vers le striatum ventral, "
        "atténuant la motivation liée à la récompense.",
    "Dorsal raphe serotonin projects to the caudate nucleus.":
        "La sérotonine du raphé dorsal projette vers le noyau caudé.",
    "Dorsal raphe serotonin projects to the putamen.":
        "La sérotonine du raphé dorsal projette vers le putamen.",
    "Median raphe serotonin reaches the substantia nigra, restraining its "
    "dopamine neurons.":
        "La sérotonine du raphé médian atteint la substance noire, freinant ses "
        "neurones dopaminergiques.",
    "Locus coeruleus noradrenaline projects to the thalamus.":
        "La noradrénaline du locus cœruleus projette vers le thalamus.",
    "Locus coeruleus noradrenaline reaches the parietal cortex.":
        "La noradrénaline du locus cœruleus atteint le cortex pariétal.",
    "Locus coeruleus noradrenaline reaches the temporal cortex.":
        "La noradrénaline du locus cœruleus atteint le cortex temporal.",
    "Locus coeruleus noradrenaline reaches the occipital cortex.":
        "La noradrénaline du locus cœruleus atteint le cortex occipital.",
    "Locus coeruleus noradrenaline reaches the cingulate cortex.":
        "La noradrénaline du locus cœruleus atteint le cortex cingulaire.",
    "Locus coeruleus noradrenaline projects to the hypothalamus, coupling "
    "arousal to autonomic and endocrine control.":
        "La noradrénaline du locus cœruleus projette vers l'hypothalamus, "
        "couplant l'éveil au contrôle autonome et endocrinien.",
    "Locus coeruleus noradrenaline innervates the cerebellar cortex, setting "
    "the gain of its circuitry.":
        "La noradrénaline du locus cœruleus innerve le cortex cérébelleux, "
        "réglant le gain de ses circuits.",
    "VTA dopamine projects to the nucleus accumbens, the core of the reward "
    "pathway.":
        "La dopamine de l'ATV projette vers le noyau accumbens, cœur du circuit "
        "de la récompense.",
    "VTA dopamine projects to the prefrontal cortex, supporting motivation and "
    "executive control.":
        "La dopamine de l'ATV projette vers le cortex préfrontal, soutenant la "
        "motivation et le contrôle exécutif.",
    "VTA dopamine innervates the amygdala.":
        "La dopamine de l'ATV innerve l'amygdale.",
    "VTA dopamine projects to the hippocampus, gating reward-related memory.":
        "La dopamine de l'ATV projette vers l'hippocampe, contrôlant la mémoire "
        "liée à la récompense.",
    "Tuberomammillary histamine neurons project diffusely to the cortex, "
    "promoting wakefulness and arousal.":
        "Les neurones histaminergiques tubéromammillaires projettent de façon "
        "diffuse vers le cortex, favorisant l'éveil et la vigilance.",
    "Tuberomammillary histamine projects to the thalamus, gating cortical "
    "arousal.":
        "L'histamine tubéromammillaire projette vers le thalamus, contrôlant "
        "l'activation corticale.",
    "Tuberomammillary histamine projects within the hypothalamus, supporting "
    "the sleep-wake switch.":
        "L'histamine tubéromammillaire projette au sein de l'hypothalamus, "
        "soutenant le basculement veille-sommeil.",
    "Tuberomammillary histamine projects to the basal forebrain, reinforcing "
    "cortical activation.":
        "L'histamine tubéromammillaire projette vers le prosencéphale basal, "
        "renforçant l'activation corticale.",
    "Tuberomammillary histamine reaches the parietal cortex.":
        "L'histamine tubéromammillaire atteint le cortex pariétal.",
    "Tuberomammillary histamine reaches the temporal cortex.":
        "L'histamine tubéromammillaire atteint le cortex temporal.",
    "Tuberomammillary histamine reaches the occipital cortex.":
        "L'histamine tubéromammillaire atteint le cortex occipital.",
    "Tuberomammillary histamine reaches the cingulate cortex.":
        "L'histamine tubéromammillaire atteint le cortex cingulaire.",
    "Tuberomammillary histamine innervates the hippocampus, where H1 blockade by "
    "an antihistamine dulls memory.":
        "L'histamine tubéromammillaire innerve l'hippocampe, où le blocage des "
        "récepteurs H1 par un antihistaminique émousse la mémoire.",
    "Tuberomammillary histamine innervates the amygdala.":
        "L'histamine tubéromammillaire innerve l'amygdale.",
    "Tuberomammillary histamine reaches the ventral striatum.":
        "L'histamine tubéromammillaire atteint le striatum ventral.",
    "Tuberomammillary histamine reaches the caudate nucleus.":
        "L'histamine tubéromammillaire atteint le noyau caudé.",
    "Tuberomammillary histamine reaches the putamen.":
        "L'histamine tubéromammillaire atteint le putamen.",
    "Tuberomammillary histamine reaches the olfactory bulb.":
        "L'histamine tubéromammillaire atteint le bulbe olfactif.",
    "Tuberomammillary histamine descends into the midbrain.":
        "L'histamine tubéromammillaire descend dans le mésencéphale.",
    "Tuberomammillary histamine descends into the pons.":
        "L'histamine tubéromammillaire descend dans le pont.",
    "Tuberomammillary histamine descends into the medulla, on its way to the "
    "spinal cord.":
        "L'histamine tubéromammillaire descend dans le bulbe rachidien, en route "
        "vers la moelle épinière.",
    "Tuberomammillary histamine innervates the cerebellum.":
        "L'histamine tubéromammillaire innerve le cervelet.",
    "Melatonin from the pineal gland reaches the MT1 and MT2 receptors of the "
    "suprachiasmatic nucleus, the body clock. A hormonal route through the CSF "
    "and the bloodstream, not an axonal tract.":
        "La mélatonine de la glande pinéale atteint les récepteurs MT1 et MT2 du "
        "noyau suprachiasmatique, l'horloge biologique. Une voie hormonale par le "
        "liquide céphalo-rachidien et le sang, non un faisceau axonal.",
    "Pedunculopontine cholinergic neurons innervate the thalamus, gating what "
    "it relays to the cortex across the sleep-wake cycle.":
        "Les neurones cholinergiques pédonculopontins innervent le thalamus, "
        "filtrant ce qu'il relaie vers le cortex au fil du cycle veille-sommeil.",
    "Laterodorsal tegmental cholinergic neurons innervate the thalamus.":
        "Les neurones cholinergiques tegmentaux latérodorsaux innervent le thalamus.",
    "Nucleus basalis cholinergic neurons innervate the frontal cortex, "
    "sustaining attention and cortical activation.":
        "Les neurones cholinergiques du noyau basal innervent le cortex frontal, "
        "soutenant l'attention et l'activation corticale.",
    "Nucleus basalis cholinergic fibers innervate the parietal cortex.":
        "Les fibres cholinergiques du noyau basal innervent le cortex pariétal.",
    "Nucleus basalis cholinergic fibers innervate the temporal cortex.":
        "Les fibres cholinergiques du noyau basal innervent le cortex temporal.",
    "Nucleus basalis cholinergic fibers innervate the occipital (visual) "
    "cortex.":
        "Les fibres cholinergiques du noyau basal innervent le cortex occipital "
        "(visuel).",
    "Nucleus basalis cholinergic fibers innervate the cingulate cortex.":
        "Les fibres cholinergiques du noyau basal innervent le cortex cingulaire.",
    "Basal forebrain cholinergic neurons also innervate the amygdala.":
        "Les neurones cholinergiques du prosencéphale basal innervent également "
        "l'amygdale.",
    "Sensorimotor frontal cortex drives the putamen, the motor input nucleus "
    "of the basal ganglia.":
        "Le cortex frontal sensorimoteur active le putamen, le noyau d'entrée "
        "moteur des ganglions de la base.",
    "Prefrontal cortex drives the caudate (associative striatum).":
        "Le cortex préfrontal active le noyau caudé (striatum associatif).",
    "Posterior parietal association cortex projects to the caudate.":
        "Le cortex associatif pariétal postérieur projette vers le noyau caudé.",
    "Temporal association cortex projects to the striatum.":
        "Le cortex associatif temporal projette vers le striatum.",
    "Cortex excites the subthalamic nucleus directly, the fast 'hyperdirect' "
    "brake on movement.":
        "Le cortex excite directement le noyau subthalamique, le frein "
        "« hyperdirect » rapide du mouvement.",
    "Direct-pathway striatal neurons inhibit the internal pallidum, releasing "
    "(disinhibiting) the thalamus.":
        "Les neurones striataux de la voie directe inhibent le pallidum "
        "interne, libérant (désinhibant) le thalamus.",
    "Caudate direct-pathway output to the internal pallidum.":
        "Sortie de la voie directe du noyau caudé vers le pallidum interne.",
    "Direct-pathway striatal output to the substantia nigra pars reticulata.":
        "Sortie striatale de la voie directe vers la substance noire pars "
        "reticulata.",
    "Caudate direct-pathway output to the substantia nigra.":
        "Sortie de la voie directe du noyau caudé vers la substance noire.",
    "External pallidum inhibits the STN in the indirect pathway.":
        "Le pallidum externe inhibe le noyau subthalamique dans la voie "
        "indirecte.",
    "The STN excites the pallidum, amplifying basal-ganglia output "
    "(indirect/hyperdirect pathways).":
        "Le noyau subthalamique excite le pallidum, amplifiant la sortie des "
        "ganglions de la base (voies indirecte/hyperdirecte).",
    "Substantia nigra pars compacta dopamine sets the balance between the "
    "direct and indirect striatal pathways.":
        "La dopamine de la substance noire pars compacta règle l'équilibre "
        "entre les voies striatales directe et indirecte.",
    "Dopaminergic modulation of the caudate.":
        "Modulation dopaminergique du noyau caudé.",
    "The internal pallidum tonically inhibits the motor thalamus, the output "
    "gate of the loop.":
        "Le pallidum interne inhibe de façon tonique le thalamus moteur, la "
        "porte de sortie de la boucle.",
    "Substantia nigra pars reticulata inhibitory output to the thalamus.":
        "Sortie inhibitrice de la substance noire pars reticulata vers le "
        "thalamus.",
    "Motor thalamus excites frontal cortex, closing the "
    "cortico-basal-ganglia-thalamo-cortical loop.":
        "Le thalamus moteur excite le cortex frontal, fermant la boucle "
        "cortico-ganglions de la base-thalamo-corticale.",
    "Occipital (visual) cortex reciprocally connects with the thalamus "
    "(pulvinar / lateral geniculate).":
        "Le cortex occipital (visuel) est réciproquement connecté au thalamus "
        "(pulvinar / corps genouillé latéral).",
    "Cortex projects to the pontine nuclei (pons), the first leg of the "
    "cortico-ponto-cerebellar route.":
        "Le cortex projette vers les noyaux du pont, première "
        "étape de la voie cortico-ponto-cérébelleuse.",
    "Pontine nuclei send mossy fibers to the cerebellar cortex.":
        "Les noyaux du pont envoient des fibres moussues au cortex cérébelleux.",
    "Deep cerebellar nuclei drive the motor thalamus, feeding the cerebellar "
    "loop back to cortex.":
        "Les noyaux cérébelleux profonds activent le thalamus moteur, renvoyant "
        "la boucle cérébelleuse vers le cortex.",
    "Entorhinal (medial temporal) cortex drives the hippocampus via the "
    "perforant path.":
        "Le cortex entorhinal (temporal médial) active l'hippocampe via la voie "
        "perforante.",
    "The main output of the hippocampal formation, arising chiefly from the "
    "subiculum, gathers into the fornix, the great arching tract of the Papez circuit.":
        "La principale sortie de la formation hippocampique, issue surtout du "
        "subiculum, se rassemble dans le fornix, le grand faisceau arqué du circuit de Papez.",
    "The fornix carries hippocampal output forward to the mammillary bodies "
    "(Papez circuit).":
        "Le fornix transporte la sortie hippocampique vers les corps "
        "mammillaires (circuit de Papez).",
    "Mammillary bodies project to the anterior thalamic nuclei, continuing the "
    "Papez circuit.":
        "Les corps mammillaires projettent vers les noyaux thalamiques "
        "antérieurs, poursuivant le circuit de Papez.",
    "The anterior thalamic nuclei project to the cingulate gyrus, the next leg "
    "of the Papez circuit.":
        "Les noyaux thalamiques antérieurs projettent vers le gyrus cingulaire, "
        "étape suivante du circuit de Papez.",
    "The cingulate gyrus projects back to the hippocampus via the cingulum, "
    "closing the Papez loop.":
        "Le gyrus cingulaire reprojette vers l'hippocampe via le cingulum, "
        "fermant la boucle de Papez.",
    "Mitral cells of the olfactory bulb project to the corticomedial amygdala.":
        "Les cellules mitrales du bulbe olfactif projettent vers l'amygdale "
        "corticomédiale.",
    "Bulbar output reaches the piriform / insular olfactory cortex.":
        "La sortie bulbaire atteint le cortex olfactif piriforme / insulaire.",
    "The amygdala projects to the hypothalamus via the stria terminalis, "
    "driving autonomic / endocrine responses.":
        "L'amygdale projette vers l'hypothalamus via la strie terminale, "
        "déclenchant des réponses autonomes / endocrines.",
    "Hippocampal fibers run in the precommissural fornix to the septal nuclei.":
        "Les fibres hippocampiques cheminent dans le fornix précommissural vers "
        "les noyaux septaux.",
    "Medial septal cholinergic neurons project to the hippocampus, pacing the "
    "hippocampal theta rhythm.":
        "Les neurones cholinergiques du septum médial projettent vers "
        "l'hippocampe, cadençant le rythme thêta hippocampique.",
    "Midbrain dopaminergic neurons (VTA / substantia nigra) project to the "
    "nucleus accumbens, the reward hub.":
        "Les neurones dopaminergiques du mésencéphale (ATV / substance noire) "
        "projettent vers le noyau accumbens, le centre de la récompense.",
    "Nucleus accumbens medium spiny neurons project to the (ventral) pallidum, "
    "the ventral-striatal output.":
        "Les neurones épineux moyens du noyau accumbens projettent vers le "
        "pallidum (ventral), la sortie du striatum ventral.",
    "Hypothalamic neurons drive the pituitary via the median eminence / portal "
    "system and the posterior hypophyseal tract.":
        "Les neurones hypothalamiques commandent l'hypophyse via l'éminence "
        "médiane / le système porte et le tractus hypophysaire postérieur.",
    "Homotopic callosal fibers linking the two frontal lobes.":
        "Fibres calleuses homotopiques reliant les deux lobes frontaux.",
    "Homotopic callosal fibers linking the two parietal lobes.":
        "Fibres calleuses homotopiques reliant les deux lobes pariétaux.",
    "Splenial callosal fibers linking the two occipital lobes.":
        "Fibres calleuses spléniales reliant les deux lobes occipitaux.",
    "Older commissure linking the temporal lobes (and olfactory structures).":
        "Commissure plus ancienne reliant les lobes temporaux (et les "
        "structures olfactives).",
    "Reciprocal claustro-cortical link with prefrontal cortex (implicated in "
    "salience / attention).":
        "Lien claustro-cortical réciproque avec le cortex préfrontal (impliqué "
        "dans la saillance / l'attention).",
    "The claustrum tightly interconnects with the adjacent insular cortex.":
        "Le claustrum est étroitement interconnecté avec le cortex insulaire "
        "adjacent.",
    "The anterior insula and the cingulate co-activate as the salience network.":
        "L'insula antérieure et le cortex cingulaire s'activent ensemble comme "
        "réseau de saillance.",
    "Basolateral amygdala glutamatergic input to the ventral striatum "
    "(motivational salience).":
        "Entrée glutamatergique de l'amygdale basolatérale vers le striatum "
        "ventral (saillance motivationnelle).",
    "The mammillary bodies sit within and connect to the posterior "
    "hypothalamus.":
        "Les corps mammillaires se situent dans l'hypothalamus postérieur et "
        "s'y connectent.",
    "The septal nuclei project to the hypothalamus, a limbic-autonomic relay.":
        "Les noyaux septaux projettent vers l'hypothalamus, un relais "
        "limbique-autonome.",
    # --- Receptor family / class / synaptic labels + receptor neurotransmitters.
    # (Receptor descriptions are authored inline as {en, fr} pairs in RECEPTORS,
    #  not via this table, since each is unique.)
    "Adrenergic": "Adrénergique",
    "Cholinergic": "Cholinergique",
    "Dopaminergic": "Dopaminergique",
    "GABAergic": "GABAergique",
    "Glutamatergic": "Glutamatergique",
    "Glycinergic": "Glycinergique",
    "Histaminergic": "Histaminergique",
    "Opioidergic": "Opioïdergique",
    "Serotonergic": "Sérotoninergique",
    "Cannabinoid": "Cannabinoïde",
    "Purinergic": "Purinergique",
    "Sigma": "Sigma",
    "Melatonergic": "Mélatoninergique",
    "Tachykinin": "Tachykinine",
    "Ionotropic (ligand-gated ion channel)":
        "Ionotrope (canal ionique ligand-dépendant)",
    "Metabotropic (GPCR)": "Métabotrope (RCPG)",
    "Intracellular chaperone": "Chaperon intracellulaire",
    "Presynaptic": "Présynaptique",
    "Postsynaptic": "Postsynaptique",
    "Pre- and postsynaptic": "Pré- et postsynaptique",
    # Drug-target type tags (the merged "Receptors & targets" legend).
    "Receptor": "Récepteur",
    "Transporter": "Transporteur",
    "Enzyme": "Enzyme",
    "Ion channel": "Canal ionique",
    "Vesicle protein": "Protéine vésiculaire",
    "Ion cotransporter": "Cotransporteur ionique",
    "Receptor group": "Groupe de récepteurs",
    "Peptide receptor": "Récepteur peptidique",
    "Noradrenaline": "Noradrénaline",
    "Serotonin": "Sérotonine",
    "Histamine": "Histamine",
    "Opioid peptides": "Peptides opioïdes",
    "Glycine": "Glycine",
    "Endocannabinoids": "Endocannabinoïdes",
    "Adenosine": "Adénosine",
    "Substance P": "Substance P",
    "Sigma ligands": "Ligands sigma",
    "Melatonin": "Mélatonine",
}

# English strings reached by _t() that had no FR entry; build_records raises with
# the full list so a missing translation fails the build instead of shipping.
_MISSING_TRANSLATIONS: set[str] = set()


def _t(text: str) -> dict[str, str]:
    """Wrap an English display string as a bilingual ``{"en", "fr"}`` object.

    The French comes from :data:`FR` (the single translation source). A string
    with no FR entry is recorded in :data:`_MISSING_TRANSLATIONS` (and falls back
    to English) so :func:`build_records` can fail loudly listing every
    untranslated string at once.
    """
    fr = FR.get(text)
    if fr is None:
        _MISSING_TRANSLATIONS.add(text)
        fr = text
    return {"en": text, "fr": fr}


# -------------------------------------------------------------------------
# Externalize pass (English-only emitted data + one deduplicated side table).
#
# Records are still *built* as bilingual ``{"en", "fr"}`` dicts (via ``_t`` etc.);
# at SERIALIZATION time every such dict is collapsed to its plain English string
# and the English->French mapping is collected once into :data:`TRANSLATIONS`,
# written out as ``public/data/translations.fr.json``. The viewer loads that side
# table only in French and looks each English string up (see js/i18n.js ``pick``).
#
# This keeps the emitted jsonl/meta English-only (French is fully recoverable via
# the side table) without touching how any record is constructed. Made with the
# help of Claude Code.
TRANSLATIONS: dict[str, str] = {}


def reset_translations() -> None:
    """Clear the accumulated English->French pairs (call once per generation)."""
    TRANSLATIONS.clear()


def _is_bilingual(obj: object) -> bool:
    """True for a dict whose keys are exactly ``{"en", "fr"}`` with string values."""
    return (
        isinstance(obj, dict)
        and set(obj.keys()) == {"en", "fr"}
        and isinstance(obj.get("en"), str)
        and isinstance(obj.get("fr"), str)
    )


def externalize(obj):
    """Recursively replace every ``{"en", "fr"}`` dict with its English string.

    Records the ``en -> fr`` pair into :data:`TRANSLATIONS`. A single English
    string mapping to two different French values is a hard error (the global FR
    model assumes en->fr is a function). Identical ``en == fr`` pairs are skipped
    (the viewer falls back to the English string, so they would only bloat the
    side table). Recurses through plain dicts and lists; other values pass through.
    """
    if _is_bilingual(obj):
        en = obj["en"]
        fr = obj["fr"]
        if en != fr:
            existing = TRANSLATIONS.get(en)
            if existing is not None and existing != fr:
                raise ValueError(
                    "translation conflict: English string "
                    f"{en!r} maps to both {existing!r} and {fr!r}"
                )
            TRANSLATIONS[en] = fr
        return en
    if isinstance(obj, dict):
        return {k: externalize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [externalize(v) for v in obj]
    return obj


# The record fields whose value is the name a visitor would type into search. A
# per-hemisphere ``name`` is skipped where a ``base_name`` exists: search lists one
# row per bilateral pair, under its base name.
SEARCH_NAME_KEYS = ("name", "base_name", "label")
SEARCH_NAME_COLLECTIONS = ("structures", "collectives", "functional_areas", "networks",
                           "projections", "circuits", "projection_groups", "receptors",
                           "drugs")


def search_names(data: dict) -> dict[str, str]:
    """The ``en -> fr`` pairs of every searchable name in ``data`` (pre-externalize).

    Walks each record of :data:`SEARCH_NAME_COLLECTIONS` (nested lists included, so
    a drug's metabolite names count) plus ``meta.drug_targets`` and the drug-class
    labels, keeping a bilingual value under a :data:`SEARCH_NAME_KEYS` key whose two
    sides differ. e.g. ``{"Hippocampus": "Hippocampe", "Frontal lobe": "Lobe frontal"}``.
    """
    out: dict[str, str] = {}

    def keep(value: object) -> None:
        if _is_bilingual(value) and value["en"] != value["fr"]:
            out[value["en"]] = value["fr"]

    def walk(obj: object) -> None:
        if isinstance(obj, list):
            for v in obj:
                walk(v)
        elif isinstance(obj, dict) and not _is_bilingual(obj):
            for k, v in obj.items():
                if k in SEARCH_NAME_KEYS:
                    if not (k == "name" and "base_name" in obj):
                        keep(v)
                else:
                    walk(v)

    for name in SEARCH_NAME_COLLECTIONS:
        walk(data[name])
    meta = data["meta"]
    walk(meta.get("drug_targets") or {})
    for labels in ("drug_category_labels", "receptor_effect_labels"):
        for label in (meta.get(labels) or {}).values():
            keep(label)
    return out


def _side_name(base: dict[str, str], gender: str, side: str) -> dict[str, str]:
    """Compose a per-hemisphere display name in both languages from a base name.

    English prefixes ``Right``/``Left`` to the base with only its FIRST letter
    lowered (not the whole string, which would eat a proper noun mid-name:
    "Nucleus basalis of Meynert" -> "Right nucleus basalis of meynert"); French
    suffixes the agreed ``droit``/``gauche`` form (see :data:`_FR_RIGHT` /
    :data:`_FR_LEFT`).
    """
    word = "Right" if side == "R" else "Left"
    fr_word = (_FR_RIGHT if side == "R" else _FR_LEFT)[gender]
    en = base["en"]
    return {
        "en": f"{word} {en[:1].lower()}{en[1:]}",
        "fr": f"{base['fr']} {fr_word}",
    }
