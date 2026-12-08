# Plateforme de suivi des indicateurs CAPS – ARP

Suivi des indicateurs de la chaîne d'approvisionnement en produits de santé (CAPS) pour l'Agence
sénégalaise de Réglementation Pharmaceutique (ARP), accompagnée par Africa Resource Centre (ARC).
Construite sur **Odoo 19 Community**, en partant de zéro.

Le référentiel validé en ateliers compte 57 indicateurs : 25 indicateurs CAPS et 32 indicateurs internes.
**Le dépôt n'en contient aucun.** Ils seront chargés à partir du fichier officiel. Les tests et la base de
démonstration utilisent des indicateurs fictifs (codes `TEST-…` et `EX-…`).

Le découpage en modules et l'ordre de construction sont dans [docs/architecture.md](docs/architecture.md).

## Ce qui est construit

| Module | Contenu |
|---|---|
| `arp_caps_base` | Directions, référentiel des indicateurs, valeur de référence, cibles annuelles, rôles, interface allégée |
| `arp_caps_saisie` | Saisies par période, pièces justificatives, circuit de validation, journal des modifications |

### Référentiel (`arp_caps_base`)
- **Indicateur** : code, intitulé, catégorie (CAPS ou interne), définition, mode de calcul, type de valeur,
  unité, fréquence, direction responsable, source, sens d'amélioration, valeur de référence avec son année
  (la situation de départ), et cibles par année.
  Deux options complètent la fiche :
  - **mode de saisie** : la valeur elle-même, ou un numérateur et un dénominateur ;
  - **justificatif obligatoire**.
- **Code stable**, unique, mis en majuscules. Il sert de clé pour les exports et pour le futur hub ILIS 4.0.
- **Rien ne se supprime.** Un indicateur ou une direction s'archive. Une cible se modifie, et chaque
  changement est noté dans l'historique de l'indicateur.

### Saisie et validation (`arp_caps_saisie`)
- **Saisies préparées automatiquement.** Chaque nuit, une saisie « À saisir » est créée pour chaque
  période terminée de chaque indicateur actif. Le suivi-évaluation peut aussi lancer cette préparation à la
  main depuis la fiche d'un indicateur.
- **Codes de période au format DHIS2** : `202503` (mois), `2025Q1` (trimestre), `2025S1` (semestre),
  `2025` (année).
- **Date limite** : fin de période + 15 jours. Ce délai se règle dans le paramètre système
  `arp_caps.delai_saisie_jours`.
- **Circuit** : À saisir → Débuté → En cours de validation → Validé.

  | Qui | Peut faire |
  |---|---|
  | Agent de saisie | Saisir les indicateurs de ses directions, joindre un justificatif, commenter, envoyer pour validation |
  | Responsable de direction | Valider, ou renvoyer pour correction avec un motif, les saisies de ses directions ; rouvrir une saisie validée, avec un motif |
  | Suivi-évaluation | Les mêmes droits sur toutes les directions, et la tenue du référentiel et des cibles |
  | Secrétaire général | Tout consulter, sans rien modifier |
  | Administrateur | Tout, y compris les directions et les personnes |

  **Personne ne valide sa propre saisie.** Si un responsable saisit lui-même, une autre personne valide :
  le suivi-évaluation ou un autre responsable de la direction.
- **Intégrité des données (ALCOA+)**
  - Chaque changement de valeur, de commentaire, de justificatif ou de statut écrit une ligne dans le journal :
    qui, quand, avant, après, motif.
  - Le journal ne peut être ni modifié ni effacé, pas même par l'administrateur.
  - Une saisie envoyée ou validée est verrouillée.
  - Toute correction d'une saisie déjà envoyée exige un motif, qui est conservé.
  - Saisies, journal et pièces justificatives ne se suppriment pas.
- **Valeur de référence** : rappelée dans les repères de chaque saisie, avec son année. Une valeur de
  référence sans année est refusée ; une référence à 0 est valable dès que l'année est indiquée.
- **Comparaison à la cible** : taux d'atteinte et « cible atteinte / non atteinte », calculés selon le sens
  d'amélioration.
- **Interface allégée**
  - Les utilisateurs ne voient que l'application « Indicateurs CAPS ».
  - À la connexion, chacun arrive sur sa liste de travail : « Mes saisies à faire », « À valider »
    ou « Toutes les saisies ».
  - La case « Interface Odoo complète », sur la fiche d'une personne, rétablit tout le reste d'Odoo.
    Elle est prévue pour les administrateurs techniques.

## Installation pour le développement

Prérequis : Odoo 19 Community, PostgreSQL et Python 3.12 ou plus récent.

```bash
odoo-bin -d arp_caps --addons-path=<odoo>/addons,<ce dépôt>/addons -i arp_caps_saisie --load-language=fr_FR
```

## Tests automatiques

```bash
ODOO=<odoo>/odoo-bin ODOO_ADDONS=<odoo>/addons scripts/test.sh
```

Le script crée une base jetable, installe les modules, lance leurs tests (30 à ce jour) puis supprime la base.

## Ce qui est vérifié, et comment

- **Tests automatiques** (`addons/*/tests`) :
  - périodes ;
  - normalisation et unicité des codes ;
  - interdiction de supprimer ;
  - traçage des cibles ;
  - droits par rôle et par direction ;
  - préparation des saisies sans doublon ;
  - verrouillage après envoi ;
  - règle « personne ne valide sa propre saisie » ;
  - renvoi et réouverture avec motif ;
  - motif obligatoire pour corriger ;
  - calcul des ratios ;
  - atteinte des cibles dans les deux sens d'amélioration ;
  - retards ;
  - justificatifs ;
  - page d'accueil selon le rôle.
- **Navigateur** (Chromium, base de démonstration fictive) : le circuit complet a été joué avec quatre comptes
  (agent, responsable, suivi-évaluation, Secrétaire général). Les captures ont révélé trois défauts, tous
  corrigés, dont deux couverts par un test :
  - l'accueil du Secrétaire général était refusé ;
  - un agent ne pouvait pas renvoyer telle quelle une saisie qu'on lui avait retournée ;
  - les listes s'ouvraient repliées.
