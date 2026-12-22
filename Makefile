up:
	docker compose up --build -d
down:
	docker compose down
logs:
	docker compose logs -f api
test:
	docker compose exec api pytest -v
migrate:
	docker compose exec api alembic upgrade head
rollback:
	docker compose exec api alembic downgrade -1
psql:
	docker compose exec db psql -U seatsync -d seatsync
logs-worker:
	docker compose logs -f worker beat
loadtest-up:
	docker compose -f docker-compose.yml -f docker-compose.loadtest.yml up -d --force-recreate api
loadtest-down:
	docker compose up -d --force-recreate api
logs-worker-once:
	docker compose logs --tail=50 worker beat

frontend-test:
	docker compose exec frontend npm test
frontend-check:
	docker compose exec frontend npm run typecheck

-include prod.mk
