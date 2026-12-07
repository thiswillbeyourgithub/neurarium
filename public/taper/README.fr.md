# Planificateur de sevrage (bêta)

[English version](README.md)

Un outil qui propose un sevrage par paliers pour un médicament psychiatrique ou actif sur le système nerveux central, en suivant la forme hyperbolique de la courbe qui relie la dose à l'occupation de la cible : de grosses baisses en mg au début, de toutes petites à la fin. Il s'appuie sur les données de [neurarium](https://neurarium.olicorne.org/), du même auteur, un projet qui transforme les connaissances en neurosciences en données structurées, avec une visionneuse intuitive. Chaque entrée est un nœud sourcé de neurarium (les comprimés et gouttes commercialisés, la demi-vie, le temps jusqu'au pic, l'occupation cérébrale mesurée), si bien que le planificateur ne cite rien de nouveau : il calcule. Par exemple, l'arrêt du citalopram à partir de 40 mg/jour sur 8 semaines (cliquer sur l'image pour ouvrir ce plan) :

[![Planificateur de sevrage : citalopram 40 mg/jour sur 8 semaines, concentration modélisée et occupation du SERT](screenshot.fr.png)](https://neurarium.olicorne.org/taper#tpd=citalopram&tpdose=40)

**En ligne :** [neurarium.olicorne.org/taper](https://neurarium.olicorne.org/taper)

**Sommaire :** [Lire un plan](#lire-un-plan) · [Sources des données](#sources-des-données) · [Hébergement](#hébergement)

**C'est une aide à la planification et une expérience de pensée, pas un avis médical.** Un schéma de sevrage se décide avec le prescripteur, qui connaît le patient ; la page le rappelle sur chaque plan.

## Lire un plan

L'occupation suit `occ = D / (D + DE50)`, où `D` est la dose quotidienne et `DE50` la dose qui occupe la moitié de la cible. Pour le citalopram, deux études TEP chez l'humain placent la DE50 du transporteur de la sérotonine (SERT) vers 4,9 mg/jour, donc :

```python
DE50 = 4.9  # mg/jour, SERT, d'après deux mesures TEP (niveau A)
occ = lambda d: d / (d + DE50)
occ(40)    # 0.89 -> 40 mg/jour occupent environ 89 % du SERT
occ(17.3)  # 0.78
occ(9.86)  # 0.67
occ(0.614) # 0.11
```

Chaque palier retire la même part d'occupation (ici environ 11 points : 89 % -> 78 % -> 67 % -> ... -> 11 % -> arrêt), ce qui donne les cibles 17,3, 9,86, 6,15, 3,94, 2,46, 1,4 et 0,614 mg/jour. Diviser la dose par deux à chaque palier ne retirerait au contraire presque rien au début (passer de 40 à 20 mg fait passer de 89 % à 80 %) et créerait une falaise à la fin (de 2,5 à 0 mg, on passe de 34 % à 0 %).

La page doit ensuite fabriquer ces quantités avec ce que vend une pharmacie. Elle liste chaque spécialité orale française commercialisée du médicament (ici SEROPRAM 20 mg, un comprimé sécable en quatre) sous forme de case à cocher : décocher une spécialité en rupture recalcule le plan sans elle. Une quantité située entre deux doses réalisables s'obtient en répartissant les prises dans la journée et, si cela ne suffit pas, par un cycle de 2 à 3 jours, choisi en comparant la concentration modélisée à la cible. Les 17,3 mg/jour du premier palier deviennent par exemple 15 mg (un demi-comprimé le matin, un quart le soir) et 20 mg un jour sur deux, soit 17,5 mg/jour en moyenne. La dernière cible, 0,614 mg/jour, est en dessous de tout ce qu'un quart de comprimé permet, même espacé sur 3 jours : ce palier arrête donc le médicament, et la page indique qu'une forme plus fine, comme des gouttes, permettrait une fin plus douce. Le calendrier liste, palier par palier, quoi prendre à quelle heure, et le nombre d'unités de chaque spécialité à prescrire (18 comprimés ici) :

![Calendrier et prescription pour le même plan de citalopram](schedule.fr.png)

La façon dont la courbe d'occupation est connue est toujours écrite au-dessus du calendrier, selon trois niveaux :

- **A** une mesure TEP / TEMP chez l'humain (DE50 et occupations à une dose donnée, regroupées sur la cible la mieux couverte) ;
- **B** pas de mesure : un point d'ancrage supposé « X mg/jour occupent environ Y % », modifiable, tracé avec une bande de sensibilité ;
- **C** aucun point d'ancrage : chaque palier retire la même fraction de la dose, jusqu'à la plus petite quantité réalisable.

Les graphiques montrent la concentration modélisée (un compartiment, la demi-vie choisie, une absorption au temps jusqu'au pic sourcé) et, pour les niveaux A et B, l'occupation. On peut zoomer (molette ou pincement, glisser pour déplacer, double-clic pour réinitialiser) ou passer en **Jour par jour**. Tout le plan tient dans la barre d'adresse (`tpd` médicament, `tpdose` mg/jour actuels, `tpw` semaines, `tps` paliers, `tpn` prises par jour, ...), donc un lien le reproduit à l'identique.

Les mises en garde sous chaque plan nomment ce que le modèle laisse de côté : la variabilité enzymatique (le citalopram est éliminé par le CYP2C19, le CYP2D6 et le CYP3A4, dont l'activité varie d'une personne à l'autre), l'adaptation lente du cerveau que suivent réellement les symptômes de sevrage et, pour un médicament comme le citalopram dont la cinétique est signalée comme non linéaire, un avertissement que les niveaux modélisés ne sont pas fiables.

## Sources des données

Tout vient du jeu de données ouvert de neurarium, où chaque chiffre porte sa citation et son niveau de preuve :

- les spécialités et la façon dont chacune peut être coupée : la base de données publique des médicaments (BDPM, ANSM), ses tables de composition et le résumé des caractéristiques du produit (RCP) ;
- la demi-vie et le temps jusqu'au pic : le Prescriber's Guide de Stahl, les notices américaines et françaises, et les articles que neurarium détient ;
- les occupations : des résumés d'études TEP / TEMP chez l'humain, via Europe PMC.

Les mêmes données se lisent en Markdown sur [`llms.txt`](https://neurarium.olicorne.org/llms.txt) et [`/api/`](https://neurarium.olicorne.org/api/) (la page de chaque médicament liste ses unités de dose, sa cinétique et ses occupations). Le planificateur ajoute une seule hypothèse de son cru : tout comprimé à libération immédiate peut être coupé en deux ou en quatre avec un coupe-comprimé, alors que les gélules et les formes à libération prolongée ne sont jamais coupées au-delà de ce que leur RCP autorise.

Pour citer ou transmettre un plan, nommer la source « Neurarium, par [Olivier Cornelis](https://olicorne.org/en), psychiatre et développeur » et donner le lien de la page utilisée, pour que le lecteur puisse vérifier la source citée derrière chaque chiffre.

## Hébergement

<details>
<summary>Comment la page est hébergée et comment les images sont faites (cliquer pour déplier)</summary>

Le planificateur fait partie du dépôt neurarium : `public/taper.html`, démarré par `public/js/taper/main.js`, les calculs étant dans `public/js/taper/model.js` (dont l'en-tête liste chaque raccourci du modèle). Il réutilise le chargeur de données, l'état d'URL, le thème et le choix de langue de la visionneuse, et rien du code 3D. Le conteneur neurarium le sert sur `/taper`. Notes de conception : `docs/DRUGS.md`, section « Taper planner ».

Les deux images sont produites par `uv run tools/shot_taper.py` (le plan est son `DEFAULT_HASH`) : le relancer dès que l'apparence du planificateur ou les données du citalopram changent.

</details>

Cette page a été construite avec l'aide de [Claude Code](https://claude.com/claude-code).
