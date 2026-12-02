"""Périodes de rapportage.

Les codes de période suivent le format des identifiants de période de DHIS2
(mensuel « 202503 », trimestriel « 2025Q1 », semestriel « 2025S1 », annuel
« 2025 »). Ce choix ne coûte rien et facilitera un futur échange avec ILIS 4.0
ou DHIS2, sans rien lier à ces systèmes aujourd'hui.
"""
import calendar
from collections import namedtuple
from datetime import date

FREQUENCIES = [
    ("mensuelle", "Mensuelle"),
    ("trimestrielle", "Trimestrielle"),
    ("semestrielle", "Semestrielle"),
    ("annuelle", "Annuelle"),
]

MONTHS = [
    "Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
    "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre",
]

# Nombre de mois couverts par une période, selon la fréquence.
_SPAN = {"mensuelle": 1, "trimestrielle": 3, "semestrielle": 6, "annuelle": 12}

Period = namedtuple("Period", "index code label date_start date_end")


def period_count(frequency):
    return 12 // _SPAN[frequency]


def get_period(frequency, year, index):
    """Période n° ``index`` (à partir de 1) de l'année ``year``."""
    span = _SPAN[frequency]
    if not 1 <= index <= 12 // span:
        raise ValueError("Période %s hors limites pour une fréquence %s" % (index, frequency))
    first_month = (index - 1) * span + 1
    last_month = first_month + span - 1
    date_start = date(year, first_month, 1)
    date_end = date(year, last_month, calendar.monthrange(year, last_month)[1])
    if frequency == "mensuelle":
        code, label = "%d%02d" % (year, index), "%s %d" % (MONTHS[index - 1], year)
    elif frequency == "trimestrielle":
        code, label = "%dQ%d" % (year, index), "T%d %d" % (index, year)
    elif frequency == "semestrielle":
        code, label = "%dS%d" % (year, index), "S%d %d" % (index, year)
    else:
        code, label = str(year), "Année %d" % year
    return Period(index, code, label, date_start, date_end)


def periods_of_year(frequency, year):
    return [get_period(frequency, year, i) for i in range(1, period_count(frequency) + 1)]
