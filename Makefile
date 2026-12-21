up:
	docker compose up --build -d
down:
	docker compose down
logs:
	docker compose logs -f api
test:
	docker compose exec api pytest -v
