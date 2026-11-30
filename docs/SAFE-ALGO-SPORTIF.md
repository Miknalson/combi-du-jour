# Safe et Algo sportifs : cohorte expérimentale distincte

Cette version est **fictive uniquement**. Aucun ordre, identifiant bookmaker, notification
externe supplémentaire ou bouton de mise réelle n'est ajouté. Les anciens fichiers de
résultats, `data/model-report.json`, les tickets et les sauvegardes locales restent intacts.
Les autres moteurs existants ne sont pas remplacés silencieusement.

## Probabilités indépendantes des prix

`scripts/sports_probability.py` estime des forces d'attaque et de défense séparées à
domicile et à l'extérieur à partir des **scores des jours précédents**. Les observations
ont une demi-vie de 180 jours ; les moyennes de championnat, 365 jours. La régularisation
correspond à dix matchs. Une grille de Poisson corrigée selon Dixon–Coles fournit le 1N2.
La calibration température/biais ne voit que les résultats sportifs de l'apprentissage.
Aucune cote, ni Winamax ni consensus, ne sert de variable de ce modèle.

L'étude porte sur PL, L1, BL, SA et LIGA. Le paramètre Dixon–Coles est choisi sur
l'apprentissage parmi -0,12, -0,08, -0,04 et 0 ; la validation choisit entre modèle brut
et modèle calibré, sur la perte logarithmique, jamais sur le rendement final.

Les périodes sont identiques à l'étude précédente : apprentissage 2009–2019,
validation 2019–2022 et évaluation 2022–2024. Toutes les prédictions d'une date précèdent
la mise à jour des scores de cette date. Les forces peuvent s'actualiser avec les scores
des dates précédentes du test, **sans réestimation des paramètres de calibration**.
Cette période de test a déjà été explorée : il ne s'agit pas d'une nouvelle preuve
confirmatoire. Les cinq CSV restent figés par révision et SHA-256 comme dans l'étude initiale.
L'échantillon commun contient les résultats et cotes d'ouverture valides pour permettre
la comparaison ; aucune cote de clôture ni maximum de prix ne sert de variable.

## Résultats de l'étude exploratoire

Sur 4 131 matchs, la perte logarithmique sportive calibrée est de **0,9982**, contre
**0,9711** pour le marché (plus bas = meilleur). Le modèle brut étudié précédemment
était à environ 1,0053. Une amélioration sur le brut ne signifie pas qu'on bat le marché.

| Règle fixée | Tickets | Gagnés | Net (u) | ROI | Intervalle bootstrap 95 % | Pire baisse (u) |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| Safe sportif | 62 | 29 | -10,02 | -16,16 % | -38,33 à +6,40 % | 11,60 |
| Algo sportif | 2 | 1 | +0,516 | +25,80 % | -100 à +151,60 % | 1,00 |

Les rendements utilisent les **moyennes d'ouverture historiques**, pas des cotes Winamax
exécutables. L'intervalle est obtenu par rééchantillonnage de semaines (2 000 tirages,
seed fixe). Deux tickets ne constituent aucune évidence pour Algo. Aucun résultat de
cette étude n'autorise le passage en argent réel ; `productionEnabled` reste faux.
Le rapport inclut également Brier, calibration par tranches et résultats annuels.

## Comparaison prospective Winamax et abstention

Le nouveau suivi applique les paramètres appris aux scores récents de `data/days/`,
**sans réutiliser les forces d'équipes de 2024**. Noms normalisés exactement, sans
rapprochement flou : une équipe inconnue reste inconnue. Il faut six résultats par équipe,
trente dans le championnat, et un dernier match datant au maximum de soixante jours.
Cela n'est pas une preuve de précision avec six matchs, seulement une condition minimale.
Les matchs du jour, futurs, en direct, les scores hors temps réglementaire et les
scores contradictoires sont exclus des entrées ; les mises à jour datées dans le futur
sont également exclues. Un score ancien sans horodatage d'acquisition est supposé connu
au moment de la collecte actuelle : ces fichiers ne permettent pas de recréer des
pronostics passés vérifiables. Aucun ticket n'est reconstitué rétroactivement.

Les prix sont les paires 1N2 complètes de Winamax dans `data/sports/football*.json`,
horodatées de moins de 60 minutes, avant coup d'envoi. Les moyennes de marché, prix
estimés et prix saisis par l'utilisateur ne peuvent pas servir de prix exécutables.
La probabilité du marché hors marge est **une référence affichée**, pas une entrée sportive.

Règles fixées, communes à la simulation historique et au suivi prospectif :

- Safe sportif : victoire simple, cote totale 1,50–2,00, probabilité au moins 60 %.
- Algo sportif : deux victoires sur des équipes distinctes, cote totale 2,00–3,00,
  probabilité individuelle au moins 55 %, probabilité jointe au moins 50 %.
- Chaque sélection doit présenter un avantage d'au moins 5 % après retrait de
  trois points de probabilité. Le combiné doit aussi respecter ce seuil en multipliant
  les probabilités prudentes. L'indépendance entre matchs reste une hypothèse.
- Un ticket maximum par méthode et par jour ; aucun critère n'est relâché pour en produire.
- Le retrait de trois points est une hypothèse de prudence, **pas une borne statistique**.
- 100 € fictifs par Safe, 50 € fictifs par Algo ; mise constante pour les comparaisons.

Les simulations Safe et Algo peuvent se recouper : ne pas additionner leurs performances
comme s'il s'agissait d'observations indépendantes. Ces cohortes de recherche sont
séparées de la répartition des autres tickets existants pour ne pas en modifier les choix.

`data/sports-paper-v1.json` contient uniquement les nouvelles propositions figées avant
match. Le manifeste fige les règles, l'empreinte du rapport et celles des deux scripts.
Si ces éléments changent, seules les issues en attente sont réglées ; les nouvelles
propositions sont suspendues jusqu'à création explicite d'une nouvelle cohorte.
Chaque ticket conserve la cote, son heure, la probabilité sportive, la référence du
marché, l'avantage prudent et les empreintes du rapport et des scores. Les résultats
actualisent seulement le statut, pas les choix ni leurs probabilités. Les annulations,
reports ou remboursements sans score final demeurent en attente de vérification.
Les journées sans cote fraîche sont réessayées ; une journée avec données mais sans
avantage devient `no_pick`, avec zéro mise fictive.

## Reproduction

```sh
python -m pip install -r scripts/requirements-research.txt
python scripts/research_sports.py --cache /tmp/combi-history
python -m unittest discover -s tests -p 'test_sports*.py'
python -m unittest discover -s tests -p 'test_research*.py'
python scripts/sports_paper.py
```

La recherche télécharge les mêmes cinq CSV publics que l'étude initiale, sans secret.
Le suivi quotidien n'a aucune dépendance Python externe, ni appel réseau : il lit les
scores et cotes déjà collectés. Le workflow existant le lance après les collectes.
Les résultats sont consultables dans la section « Safe et Algo sportifs » sur Analyse
et Tickets ; les mises réelles ne sont jamais proposées dans les cartes de ces tests.

### Vérifications de cette livraison

Les 98 tests Node existants, les 3 nouveaux tests de présentation et 53 tests Python
(hors ancien scénario navigateur Safe) passent. Le nouveau contrôle
`python tests/sports-study-browser.py` vérifie Analyse et Tickets à 320, 390, 768 et
1280 pixels : aucun débordement supplémentaire ni erreur JavaScript, et aucune
saisie de mise réelle sur une carte sportive fictive en attente.

Le scénario préexistant `tests/test_safe_browser.py` échoue sur ses fixtures rugby
manquantes (`rugby_xv` / `rugby_xiii`) ; ses fichiers et ceux de l'écran Safe ne sont pas
modifiés ici. La page Tickets préexistante déborde déjà à 320 pixels ; la nouvelle
section reste dans la largeur disponible et n'aggrave pas ce débordement.
