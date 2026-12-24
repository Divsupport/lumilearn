#!/usr/bin/env bash
# backup.sh - save a copy of the whole memory (database). Keeps the last 7 days.
set -e
cd "$(dirname "$0")"
mkdir -p backups
chmod 700 backups
FILE="backups/$(date +%F-%H%M).dump"
docker compose exec -T db pg_dump -U postgres -Fc app > "$FILE.part"
mv "$FILE.part" "$FILE"
find backups -name "*.dump" -mtime +7 -delete
echo "Saved $FILE"
