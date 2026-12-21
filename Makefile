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
