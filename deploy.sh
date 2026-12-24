#!/bin/bash
set -e

cd /home/ayushraj/plantae

git fetch origin
git reset --hard origin/main

docker compose build

docker compose up -d

docker image prune -f

# Fail deploy if static files didn't land where Apache expects them
if [ -z "$(ls -A /home/ayushraj/plantae/static 2>/dev/null)" ]; then
  echo "ERROR: static/ directory is empty after deploy!"
  exit 1
fi

# Fail the deploy if the website doesn't come back within 8 minutes
echo "Waiting for the website to start..."
for _ in $(seq 1 96); do
  status=$(curl -s -m 5 -o /dev/null -w "%{http_code}" -H "Host: plantaeai.tech" http://127.0.0.1:8000/ || true)
  if [ "$status" = "200" ]; then
    echo "Website is up."
    exit 0
  fi
  sleep 5
done

echo "ERROR: the website did not come back after the deploy (last status: $status)"
docker compose logs --tail 40 web
exit 1
