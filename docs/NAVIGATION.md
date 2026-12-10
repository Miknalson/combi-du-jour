# Navigation de l'application

- **Analyse** (`index.html`) : tendances du jour, fiches sportives détaillées repliées,
  recherche et comparaison. Études, simulation personnelle et réglages de collecte restent
  accessibles dans les sections repliées. Les bilans et archives ont leur propre page.
- **Tickets** (`tickets.html`) : seulement les tickets retenus de la journée dont toutes
  les rencontres sont à venir et dont le résultat est encore en attente. Les matchs,
  sélections, horaires et cotes enregistrées sont affichés. Pas de tendances générales,
  étude statistique ni bilan sur cette page. Depuis le 10/12/2026 : « J’ai joué ce ticket chez Winamax »
  (suivi sur l’appareil), et les boutons « Lancer la collecte » et filtre IA, à la demande de Nano.
  Une abstention reste explicite ; aucun ancien ticket n'est affiché pour remplir le vide.
- **Historique** (`historique.html`) : bilans fictifs, résultats et anciens tickets,
  y compris les anciens moteurs, plus les données personnelles déjà présentes sur
  l'appareil. Les simulations locales sont lues sans recalcul et leur antériorité au
  match reste indiquée. Les tendances archivées sont consultables par date dans une
  section repliée. Aucun journal, pari local ni proposition n'est réécrit par cette page.
- **Suivi** (`tableau.html`) : tableau de bord personnel existant.

La barre de navigation propose ces quatre destinations sur les pages principales.
Sur mobile, les quatre onglets tiennent sur une ligne. Les anciens liens vers les bilans
de Tickets redirigent vers Historique ; les anciens liens vers ses études redirigent
vers Analyse.

La modification est limitée à l'affichage. Les règles de sélection, probabilités,
empreintes des modèles, historiques et mises fictives ne changent pas.

Vérification : `python tests/navigation-browser.py` avec Chromium. Ce contrôle couvre
les pages Tickets et Historique à quatre largeurs, la conservation de `cdj.proposals`,
les filtres d'historique, les tickets déjà commencés, les abstentions et l'absence de
retour aux sélections de la veille. Les autres contrôles navigateur suivent les
nouvelles destinations d'Analyse et des archives.
