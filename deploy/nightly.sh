#!/bin/sh
# Checks all datasets, then backs up the results and keeps the 14 newest backups.
cd "$(dirname "$0")/.." || exit 1
mkdir -p data/backups

docker compose run --rm -T check
result=$?

docker compose run --rm -T check python -c "
import sqlite3, time
source = sqlite3.connect('/data/status.db')
target = sqlite3.connect(time.strftime('/data/backups/status-%Y-%m-%d.db'))
source.backup(target)
" || result=1
ls -1 data/backups/status-*.db | sort -r | tail -n +15 | xargs -r rm --

exit $result
