# Tickets football contextuels — cohorte fictive v2

À compter du 6 décembre 2026, les nouvelles propositions football Très sûr, Safe et
Algo proviennent de `scripts/contextual_paper.py`. L'historique des anciens tickets
reste intact. Le workflow règle leurs résultats mais ne crée plus de nouveaux tickets
Réel, Très sûr ancien, Combiné très sûr, BTTS ancien ni Simulation automatique ancienne.
La simulation personnelle manuelle demeure indépendante ; elle n'est pas une prédiction
de ce nouveau modèle. Les autres sports continuent leur protocole existant.

**10 décembre 2026, choix de Nano :** Réel, Très sûr et BTTS Oui sont de nouveau créés chaque
matin (avant le modèle contextuel, qui continue en test). Liste dans
`data/football-model-policy.json` (`legacyMethods`), lue par la page Tickets.

## Ordre effectif

1. Relever les cotes et scores avec les collecteurs existants.
2. Collecter l'historique ESPN public (budgets existants : 12 requêtes/exécution,
   40/jour), en donnant priorité aux cinq championnats étudiés.
3. Calculer les candidats sportifs sans cotes dans les variables du modèle ; les
   comparer ensuite aux prix Winamax. `--preview` prépare uniquement les candidats
   pour le filtre d'actualité existant, sans journaliser de pari.
4. Le filtre d'actualité examine ces candidats dans son budget existant. Aucun appel
   OpenAI n'a été exécuté pendant le développement. Sans clé, source exploitable ou
   verdict favorable, le générateur final s'abstient.
5. Reconstruire le contexte avec les sources disponibles, appliquer les veto, puis
   figer le ticket et **sa copie du contexte avant match** dans le nouveau journal.

Les fiches ne sont donc plus seulement des explications construites après les tickets.
Une fiche plus récente peut évoluer jusqu'au coup d'envoi ; le `contextSnapshot` et
son empreinte SHA-256 dans le ticket ne changent pas. Les anciennes fiches après coup
restent marquées comme telles et n'ont pas servi à ces anciens tickets.

## Modèle sportif et données

Le socle attaque/défense domicile/extérieur, Poisson–Dixon–Coles et calibration de la
v1 est conservé comme référence. Une correction multinomiale apprise ajoute :

- différence Elo, mise à jour après résultats ;
- forme sur cinq matchs, mesurée relativement au niveau adverse attendu avant ces matchs ;
- différence de buts récente et dans le rôle domicile/extérieur ;
- différence de repos entre rencontres de championnat.

Les variables n'utilisent ni cotes ni résultats du jour à prédire. L'apprentissage
utilise les scores jusqu'en juin 2019 ; la validation 2019–2022 choisit le modèle de
base ou le résidu régularisé (10, 100, 1000). La perte logarithmique de validation est
le seul critère de choix. Les coefficients ne sont pas modifiés après lecture du test.
Le même `ContextState`, les mêmes coefficients et le même sélecteur servent à l'étude
et au suivi. Le repos du modèle est celui du championnat, car les CSV ne décrivent pas
les autres compétitions ; le veto prospectif ajoute le repos toutes compétitions connu.

En suivi, les résultats actuels de l'application et le cache ESPN sont fusionnés.
Les identités utilisent les alias explicites du catalogue, sans rapprochement flou.
Une identité ambiguë, deux scores contradictoires ou deux horaires incompatibles sont
exclus. Une rencontre commune aux deux sources compte une fois. Les matchs neutres,
du jour ou futurs sont exclus du calcul des forces. Les résultats acquis après l'heure
de génération sont exclus ; un score sans date d'acquisition est réputé acquis maintenant,
et ne permet jamais de prétendre reconstruire une ancienne prévision vérifiable.

Le modèle reste limité à PL, L1, BL, SA et LIGA. Il exige six scores par équipe,
trente par championnat, un résultat datant de moins de soixante jours et trois scores
par équipe dans le rôle domicile/extérieur. L'absence de couverture entraîne l'abstention.
Les nouvelles équipes conservent une forte régularisation ; ces minima ne prouvent pas
que leurs probabilités soient précisément calibrées.

## Veto et prix, fixés avant le nouveau suivi

Le contexte doit précéder le ticket et avoir moins d'une heure. Il faut cinq derniers
résultats connus par équipe, trois dans le rôle domicile/extérieur, aucune contradiction
signalée et au moins 72 heures connues entre coups d'envoi pour les deux équipes.
Au moins trois défaites de l'équipe soutenue sur ses cinq derniers matchs bloquent le
choix. Ces règles sont une politique de sélection conservatrice, pas des coefficients
dont l'effet rentable aurait été démontré.

Un verdict d'actualité `ok`, sourcé, de moins de 24 heures et portant sur **la sélection
précise** est indispensable. Un `ok` sur une équipe ne valide pas son adversaire.
Une recherche peut ne couvrir que l'équipe soutenue ; les fiches continuent de le dire.
Les absences ne donnent pas lieu à un bonus/malus numérique inventé. xG, déplacements
et compositions officielles ne sont pas collectés de façon complète et ne sont pas
présentés comme analysés. Un calendrier retrouvé n'est pas nécessairement exhaustif.

Les prix doivent être des triples 1N2 Winamax complets et horodatés de moins de 60 minutes.
Les flux API normalisés historiques peuvent omettre `quoteSource` ; leur bookmaker,
leur provenance de fichier de collecte et leur horodatage sont conservés. Une archive
ne rafraîchit jamais l'heure de la cote. Prix estimés, saisis par l'utilisateur, autres
bookmakers, rencontres commencées ou avec score déjà connu sont refusés.

Chaque sélection doit offrir au moins 5 % d'espérance estimée après retrait de trois
points de probabilité ; ce retrait est une hypothèse de prudence, pas un intervalle
de confiance. Le combiné respecte aussi ce seuil. Règles :

| Ticket | Choix | Cote totale | Probabilité estimée minimale | Mise fictive |
| --- | --- | --- | --- | --- |
| Très sûr contexte | Une victoire | 1,20–1,70 | 90 % | 100 € |
| Safe contexte | Une victoire | 1,50–2,00 | 60 % | 100 € |
| Algo contexte | Deux victoires, équipes distinctes | 2,00–3,00 | 55 % par sélection, 50 % pour le ticket | 50 € |

Le seuil 90 % exprime le niveau exigé pour émettre un Très sûr, pas une précision déjà
validée. L'étude ne produit aucun Très sûr admissible. Les trois méthodes sont des
expériences séparées : elles peuvent se recouper et leurs résultats ne sont pas
indépendants. On n'additionne pas leurs performances pour affirmer une robustesse.

## Résultats et limites de l'étude

Même source et empreintes CSV que la v1, 4 131 rencontres d'évaluation en 2022–2024.
Cette période a déjà été explorée : **ce n'est pas un nouveau test vierge**.

| Estimation 1N2 | Perte logarithmique, plus bas = meilleur |
| --- | ---: |
| Ancien modèle sportif | 0,9982 |
| Correction contextuelle sélectionnée | 0,9868 |
| Marché hors marge | 0,9711 |

L'estimation progresse mais ne bat pas le marché. Pour le noyau sportif et les veto
de forme calculables dans les CSV :

| Ticket | Gagnés / tickets | Net à 1 unité constante | ROI | Pire baisse |
| --- | ---: | ---: | ---: | ---: |
| Très sûr | 0 / 0 | 0 | non défini | 0 |
| Safe | 60 / 116 | −11,52 u | −9,93 % | 19,63 u |
| Algo | 2 / 13 | −8,2928 u | −63,79 % | 8,8088 u |

Ces prix sont des moyennes historiques d'ouverture, pas des prix Winamax exécutés.
Les absences horodatées et le calendrier toutes compétitions manquent dans les archives :
ces rendements ne valident **pas** le système complet avec veto d'actualité et de repos.
L'ancien modèle est présenté séparément dans `baselineRules`. Le rapport publie les
intervalles bootstrap par semaine ; aucun paramètre n'est retouché pour sauver le ROI.
Les résultats ne justifient aucune mise réelle. `productionEnabled=false` et les
nouveaux tickets ne disposent d'aucun formulaire de mise réelle.

## Journaux et vérifications

`data/contextual-paper-v2.json` fige les règles, le rapport et les empreintes des scripts.
Chaque premier ticket (ou première abstention quand des cotes sont disponibles) de la
journée est immuable. Sans cote fraîche, la collecte peut réessayer ultérieurement.
Un changement de règles, de rapport ou de dépendance suspend les nouvelles émissions,
mais continue à régler les résultats des tickets en attente. Aucun ticket passé n'est
recalculé. Les nouveaux fichiers sont distincts des cohortes existantes.

```sh
python scripts/research_contextual.py --cache /tmp/combi-history
python scripts/collect_match_history.py                     # cache seulement
python scripts/contextual_paper.py --preview
python scripts/contextual_paper.py
python -m unittest discover -s tests -p 'test_contextual*.py'
node tests/contextual-study.test.cjs
python tests/contextual-browser.py
```

La recherche nécessite `scripts/requirements-research.txt`. Le générateur quotidien
n'a aucune dépendance scientifique ni appel réseau. Les tests vérifient la séparation
entraînement/validation/test, le même moteur en historique et en suivi, l'exclusion des
scores futurs, le veto réel du contexte, les prix, le gel des prévisions, la conservation
des journaux et la suspension sur dérive. La QA navigateur utilise des réponses locales.
