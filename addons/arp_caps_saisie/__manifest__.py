{
    "name": "Indicateurs CAPS – Saisie et validation",
    "summary": "Saisie décentralisée des indicateurs par période, justificatifs, circuit de validation "
               "et journal des modifications (ALCOA+)",
    "version": "19.0.1.0.0",
    "category": "Indicateurs CAPS",
    "author": "Africa Resource Centre (ARC)",
    "license": "LGPL-3",
    "depends": ["arp_caps_base"],
    "data": [
        "security/ir.model.access.csv",
        "security/arp_caps_saisie_security.xml",
        "data/arp_caps_saisie_data.xml",
        "wizard/arp_caps_entry_reason_views.xml",
        "views/arp_caps_entry_views.xml",
        "views/arp_caps_indicator_views.xml",
        "views/arp_caps_saisie_menus.xml",
    ],
    "installable": True,
}
