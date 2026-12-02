{
    "name": "Indicateurs CAPS – Référentiel",
    "summary": "Référentiel des indicateurs de la chaîne d'approvisionnement en produits de santé, "
               "directions, cibles annuelles et rôles",
    "version": "19.0.1.0.0",
    "category": "Indicateurs CAPS",
    "author": "Africa Resource Centre (ARC)",
    "license": "LGPL-3",
    "depends": ["mail"],
    "data": [
        "security/arp_caps_security.xml",
        "security/ir.model.access.csv",
        "views/arp_caps_indicator_views.xml",
        "views/arp_caps_direction_views.xml",
        "views/res_users_views.xml",
        "views/arp_caps_menus.xml",
    ],
    "installable": True,
    "application": True,
}
