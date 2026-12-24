#!/usr/bin/env bash
# update.sh - run this on the server after you pushed new code to GitHub
set -e                       # stop if something goes wrong
cd "$(dirname "$0")"
git pull --ff-only           # get the new code
bash backup.sh               # a copy first, just in case
docker compose build
docker compose up -d --remove-orphans
docker image prune -f > /dev/null
PORT=$(grep '^PORT=' .env | cut -d = -f2)
for i in $(seq 30); do
  curl -fsS "http://127.0.0.1:${PORT:-8000}/health" && echo " The app is awake!" && exit 0
  sleep 2
done
echo "The app did not wake up. Look here: docker compose logs --tail 50 web"
exit 1
