# Découpage en modules et ordre de construction

## Modules

| # | Module | Périmètre (V1) | État |
|---|---|---|---|
| 1 | `arp_caps_base` | Référentiel des indicateurs, directions, cibles par année, rôles, interface allégée | **Construit** |
| 2 | `arp_caps_saisie` | Saisie par période, justificatifs, commentaires, circuit de validation, journal ALCOA+ | **Construit** |
| 3 | `arp_caps_import` | Import Excel du référentiel (les 57 indicateurs et leurs cibles), puis de l'historique N-2 et N-1, avec un rapport d'erreurs ligne par ligne | À faire |
| 4 | `arp_caps_relances` | Relances automatiques : avant l'échéance, en cas de retard, et pour les saisies en attente de validation depuis plus de N jours ; récapitulatif hebdomadaire pour les responsables | À faire |
| 5 | `arp_caps_tableaux` | Accueil à grandes tuiles et tableaux de bord par profil (direction, suivi-évaluation, Secrétaire général) : complétude, atteinte des cibles, tendances N-2 → N | À faire |
| 6 | `arp_caps_export` | Exports CSV et Excel pour les rapports ; flux en lecture seule (CSV/JSON, jeton d'accès) pour Power BI, Open Hexa ou un autre outil de visualisation | À faire |

## Ordre proposé et pourquoi

1. **Référentiel**, puis **saisie et validation** : c'est le cœur, tout le reste en dépend.
2. **Import** : il faut charger les 57 indicateurs réels avant de former quiconque. L'historique N-2 et N-1
   donne de la matière aux tableaux de bord. Les valeurs importées entrent comme « Validé », avec l'origine
   « Import de l'historique » ; le fichier source est conservé et le journal note qui a importé quoi.
3. **Relances** : elles ont du sens dès que les directions saisissent pour de vrai.
4. **Tableaux de bord** : ils exigent des données réelles et un échange avec les utilisateurs sur ce qu'ils
   veulent voir (activité prévue en août 2025 dans le plan d'action de l'ARP).
5. **Exports** : simples une fois le modèle stabilisé.

## Ne pas fermer la porte à ILIS 4.0

Rien n'est relié au hub, qui est hors périmètre. Quatre choix gardent la porte ouverte, sans coût :

- **Codes d'indicateurs stables et uniques** : ce sont eux qui serviront de clé d'échange, pas les
  identifiants internes d'Odoo.
- **Codes de période au format DHIS2** (`202503`, `2025Q1`, `2025S1`, `2025`).
- **Origine, auteur, date et statut de validation sur chaque valeur** : un hub qui applique ALCOA+ pourra
  vérifier la provenance des données.
- **Un module d'export séparé (n° 6)** : un futur connecteur ILIS s'ajoutera à côté, sans toucher la saisie.

## Mode hors ligne : proposition, pas encore construite

**Option recommandée : une feuille Excel à remplir hors ligne, puis à déposer**

1. Depuis « Mes saisies », l'agent télécharge un fichier Excel déjà rempli avec ses saisies à faire :
   code, période, unité et cible y figurent déjà.
2. Il remplit le fichier hors connexion.
3. De retour sur le réseau, il dépose le fichier. Les valeurs passent par les mêmes contrôles et le même
   journal qu'une saisie à l'écran ; il ne reste qu'à cliquer sur « Envoyer pour validation ».

- Coût estimé : **2 à 3 jours** de développement en plus du module d'import, dont il réutilise la mécanique.
- Pas d'application à installer, pas de conflit de synchronisation, maintenance faible.
- Limite : ce n'est pas un formulaire qui fonctionne sans réseau dans le navigateur.

**Option lourde : formulaire hors ligne dans le navigateur**

- Une application web installable (PWA) garde les saisies dans le navigateur et les synchronise au retour
  du réseau.
- Coût estimé : **3 à 4 semaines**, plus une maintenance plus lourde.
- Il faut gérer les conflits, par exemple une saisie modifiée en ligne pendant qu'un agent la remplissait
  hors ligne. La partie gestion d'Odoo Community ne fonctionne pas hors ligne ; seule la caisse le fait.

Ces chiffres sont des estimations, à confirmer après le module d'import.

## Hébergement et données : questions ouvertes (aucun déploiement sans accord)

- Hébergement au Sénégal (serveur de l'ARP, datacenter national) ou à l'étranger ?
- Déclaration à la CDP (loi 2008-12) : les données sont surtout agrégées, mais la plateforme traite les
  comptes des agents et le journal nominatif des modifications.
- Responsable du traitement côté ARP ; personnes d'ARC ayant un accès administrateur.
- Sauvegardes : fréquence, chiffrement, lieu de stockage, durée de conservation du journal.
