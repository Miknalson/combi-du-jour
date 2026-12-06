# Tendances quotidiennes et tickets retenus

La section « Tendances de chaque match » décrit toutes les rencontres du calendrier
du jour à Paris, sur Analyse et dans les archives de la page Historique. Elle est indépendante du sélecteur de tickets.
Une absence de pari admissible ne supprime plus la lecture du match.

Trois sources sont explicitement distinguées :

- **Modèle sportif** : même moteur contextuel appris, résultats acquis avant génération,
  scores des jours précédents, minimum de couverture de la cohorte sportive. Une cote
  fraîche et une actualité favorable ne sont pas nécessaires pour afficher cette
  estimation ; elles restent nécessaires pour les tickets.
- **Repère Winamax** : sans estimation sportive exploitable, lecture d'un triple 1N2
  API Winamax réellement disponible. Son heure et son éventuelle ancienneté sont indiquées.
- **Repère des cotes du calendrier** : nombres présents dans le calendrier, avec bookmaker
  et heure non vérifiés. Ce sont seulement des indications issues des cotes, jamais des
  probabilités sportives ni des prix exécutables.

Sans historique suffisant ni trois cotes valides, aucune tendance chiffrée n'est inventée.
Un favori relatif peut être sous 50 % ; les trois issues restent affichées et cette
faiblesse est signalée. Il n'y a ni promesse de gain, ni label « sûr » appliqué aux tendances.
La source des probabilités ne change pas si les cotes changent lorsque le modèle sportif
est disponible. La répartition implicite des cotes est calculée hors marge, comme repère.

Les détails donnent les résultats retrouvés, les buts, domicile/extérieur, le repos connu,
l'état du filtre d'actualité et les réserves disponibles du sélecteur. Ce calendrier et
cet historique peuvent être partiels ; xG et compositions officielles ne sont pas inventés.
« Retenu dans un ticket » ne provient que d'une référence réellement enregistrée dans le
journal contextuel. Les autres tendances portent « Hors ticket ». Aucune tendance ne
crée un ticket, une mise fictive ou une entrée de suivi réel.

## Avant et après le match

`scripts/daily_trends.py` n'effectue aucun appel réseau. Il lit les fichiers déjà collectés
et écrit uniquement `data/trends/YYYY-MM-DD.json`. Le workflow le lance après la génération
des tickets, afin d'indiquer les références réelles ; la prédiction de tendance elle-même
utilise les scores acquis et antérieurs, sans attendre qu'un pari soit admissible.

Les informations peuvent évoluer avant le coup d'envoi ; chaque modification conserve
la version précédente dans `revisions`. À partir du coup d'envoi, l'entrée est figée.
Un match commencé sans tendance préalable porte « Avant-match non enregistré » ; aucun
score final n'est utilisé pour fabriquer un ancien pronostic. Les fichiers des journées
précédentes sont conservés et consultables avec le sélecteur de date. Une archive absente
reste absente : le navigateur ne recalcule rien.

Chaque entrée conserve l'heure de génération et les empreintes du rapport, des entrées
sportives et du générateur. Un modèle contextuel dont le manifeste est incompatible
n'alimente pas une nouvelle estimation sportive ; les éventuels repères de cotes restent
étiquetés comme tels. Les seuils, coefficients et journaux des tickets sont inchangés.

## Vérification

```sh
python scripts/daily_trends.py
python -m unittest discover -s tests -p test_daily_trends.py
node tests/daily-trends.test.cjs
python tests/daily-trends-browser.py
```

Les tests vérifient la couverture sans cote fraîche, la séparation entre modèle et prix,
la provenance du repli, le gel après coup d'envoi, l'exclusion des scores futurs,
l'absence de révisions artificielles et l'intégrité des journaux existants. La QA locale
vérifie recherche, championnats, pagination, dates et absence de formulaire de mise réelle.
