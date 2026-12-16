#!/bin/bash
cd "$(dirname "$0")"
(cd infra && docker compose up -d)
sleep 5
for d in backend/auth-service backend/admin-service backend/event-service backend/organizer-service-2 backend/web-frontend; do
  echo "== $d"; (cd "$d" && docker compose up -d --build 2>&1 | tail -3)
done
sleep 20
docker ps --format "table {{.Names}}\t{{.Status}}"
curl -s -o /dev/null -w "frontend:  %{http_code} (200)\n" http://localhost/
curl -s -o /dev/null -w "auth:      %{http_code} (200)\n" http://localhost/api/auth/health/
curl -s -o /dev/null -w "admin:     %{http_code} (200)\n" http://localhost/api/admin/health/
curl -s -o /dev/null -w "events:    %{http_code} (200)\n" http://localhost/api/events/health/
curl -s -o /dev/null -w "organizer: %{http_code} (401)\n" http://localhost/api/organizer/dashboard/
docker logs event-service-event-consumer-1 --tail 1
