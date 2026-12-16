#!/bin/bash
cd "$(dirname "$0")/.."
sed -i "s/\r$//" deploy/ips.env; set -a; . deploy/ips.env; set +a
sed -i "s/M1_IP/$M1_IP/g; s/M2_IP/$M2_IP/g" infra/consul/services/*.json
docker network create findopp-network 2>/dev/null
(cd infra && docker compose up -d)
sleep 5
for d in backend/auth-service backend/admin-service backend/web-frontend; do (cd $d && docker compose up -d --build); done
docker ps
