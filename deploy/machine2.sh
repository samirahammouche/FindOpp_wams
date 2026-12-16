#!/bin/bash
cd "$(dirname "$0")/.."
sed -i "s/\r$//" deploy/ips.env; set -a; . deploy/ips.env; set +a
docker network create findopp-network 2>/dev/null
for d in backend/event-service backend/organizer-service-2; do (cd $d && docker compose up -d --build); done
docker ps
