#!/usr/bin/env bash
# Lance les tests automatiques des modules sur une base jetable.
#   ODOO=/chemin/vers/odoo-bin scripts/test.sh [modules]
# Par défaut, tous les modules arp_caps_* du dépôt sont testés.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ODOO="${ODOO:-odoo-bin}"
ODOO_ADDONS="${ODOO_ADDONS:-$(dirname "$(command -v "$ODOO" || echo "$ODOO")")/addons}"
MODULES="${1:-$(cd "$ROOT/addons" && ls -d arp_caps_* | paste -sd, -)}"
TAGS="$(echo "$MODULES" | sed 's/\([^,]*\)/\/\1/g')"
DB="arp_caps_test_$$"
"$ODOO" -d "$DB" --addons-path="$ODOO_ADDONS,$ROOT/addons" --without-demo=1 --http-port="${TEST_PORT:-8079}" \
  -i "$MODULES" --test-tags "$TAGS" --stop-after-init --log-level=test
dropdb --if-exists "$DB" || true
