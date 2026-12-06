# Fiches contextuelles par rencontre

**Mise à jour du 6 décembre 2026 :** les nouveaux tickets football sont maintenant
filtrés par ce contexte avant sélection, dans une cohorte distincte. Voir
[Tickets contextuels](TICKETS-CONTEXTUELS.md). Les règles ci-dessous décrivent la couche
de présentation initiale et le traitement des anciens tickets ; aucun ancien choix
n'est réécrit. Les effets des absences restent des veto, pas des ajustements chiffrés.

Cette couche affiche les faits qui doivent accompagner un pronostic : cinq derniers
résultats retrouvés, adversaires, résultats à domicile/extérieur, buts marqués/encaissés,
récupération entre coups d'envoi et absences remontées par le filtre d'actualité.
Elle n'invente pas de probabilité, ne place aucun pari et ne modifie aucun ticket figé.
Les coefficients du modèle sportif restent inchangés : l'effet quantitatif des absences,
rotations et déplacements doit être validé avant toute intégration aux probabilités.

## Sources et couverture

- Résultats de l'application dans `data/days/` (lecture seule).
- ESPN public : identification unique de l'équipe dans sa compétition domestique,
  puis calendrier toutes compétitions de la saison. Les rencontres amicales sont exclues.
- Absences et liens issus de `data/news-checks.json`, avec l'heure de vérification.
  Une liste peut ne concerner que l'équipe soutenue par la sélection : la fiche le dit.
- Prix réellement collectés dans `data/sports/football*.json`, ou relevés API Winamax
  explicitement identifiés dans le fichier du jour si le filtre a retiré le match du flux.
  Aucune cote estimée ou moyenne de marché ne remplace un prix manquant.

La récupération utilise les résultats terminés en temps réglementaire seulement. ESPN
représente parfois les scores comme des nombres décimaux entiers : `2.0` est accepté,
`2.5`, un score en direct ou un résultat après prolongation ne l'est pas.
Les compétitions ou équipes non couvertes restent en historique partiel ; aucun
rapprochement flou n'est tenté. Les alias explicites Olympiakos Piraeus/Olympiacos et
Inter Milan/Internazionale évitent les doublons connus. Une rencontre retrouvée dans
plusieurs sources est comptée une fois ; scores contradictoires ou identités adverses
ambiguës entraînent son exclusion avec avertissement.

La fiche ne prétend pas disposer d'un calendrier complet. Les points par match des
adversaires sont calculés sur les seules rencontres disponibles avant le duel concerné,
et affichés uniquement à partir de cinq observations. Ce n'est pas un classement officiel
ni une mesure validée de la force. xG et compositions officielles restent « non collectés /
non confirmées » ; leur absence ne devient jamais un signal rassurant.
La récupération est la durée entre coups d'envoi, pas un calcul médical de fatigue ni
une estimation des heures de voyage.

## Avant match et après coup

Le contexte est enregistré avec son heure réelle dans `data/match-analyses.json`.
La forme utilise uniquement des rencontres antérieures à l'heure de génération et au
coup d'envoi de la rencontre analysée. Les rencontres du futur et le match analysé
lui-même ne peuvent pas améliorer sa fiche.

Une fiche commencée avant le match est gelée à son coup d'envoi. Ses mises à jour
antérieures restent dans `revisions`. Les fiches ajoutées après le début du match sont
marquées **après coup** et ne sont pas présentées comme ayant guidé le ticket initial.
Une fiche ajoutée avant match mais après la création du ticket l'indique aussi.
Les fichiers de paris, leurs probabilités, leurs résultats et les anciennes simulations
ne sont jamais réécrits par cette fonctionnalité.

Les alertes sont descriptives : défaites récentes, buts encaissés, récupération inférieure
à 72 heures, réserves du filtre d'actualité ou données manquantes. Elles ne constituent
pas un ajustement numérique arbitraire de la probabilité. Le filtre d'actualité existant
conserve son rôle dans la sélection des tickets ; cette livraison en rend les faits et
les limites visibles, sans changer ses règles ni réactiver un modèle retiré.
Les marchés disponibles sont montrés pour comparaison, avec leur heure de collecte.
Leur présence n'est pas une recommandation : une cote vieille de plus d'une heure ou
un match commencé est signalé, et aucune double chance ni cote manquante n'est inventée.

## Collecte et budgets

`python scripts/collect_match_history.py` fonctionne sans réseau avec le cache et les
scores locaux. `--fetch` autorise uniquement les endpoints ESPN publics construits par le
programme ; aucun crédit Odds API, OddsPapi ou OpenAI n'est ajouté pour ces fiches.
Les URL internes `$ref` des réponses ne sont jamais suivies.

Le workflow existant lance la collecte après les tickets : 12 requêtes maximum par
exécution, 40 par jour (Paris), cache des calendriers de 12 heures, catalogue des équipes
de 7 jours et attente d'une heure après erreur. L'absence de source ou une panne ne
produit pas de résultat inventé. Les analyses couvrent jusqu'à 16 rencontres du jour ou
de la veille, en privilégiant les sélections enregistrées et les matchs déjà vérifiés par
le filtre. Les analyses antérieures sont conservées dans le document.

Le cache `data/match-history.json` ne contient que des identités et résultats sportifs
publics. Il n'envoie aucune mise, sauvegarde locale ou information personnelle à ESPN.

## Tests

```sh
python -m unittest discover -s tests -p test_match_context.py
node tests/match-analysis.test.cjs
python tests/match-analysis-browser.py
```

Les tests couvrent les doublons/alias, l'exclusion des scores contradictoires, la chronologie,
la séparation domicile/extérieur, la récupération, le niveau adverse sans résultat futur,
les absences non vérifiées, les plafonds réseau, le gel après coup d'envoi et l'intégrité
des anciens journaux. Le contrôle navigateur utilise des réponses locales et ne contacte
aucun bookmaker ; Analyse et Tickets sont vérifiés à quatre largeurs.

Les fiches sont affichées par groupes de seize pour garder la page lisible. Les liens
vers les anciennes fiches les ouvrent directement ; les données et révisions restent conservées.
