PROD = docker compose --env-file .env.prod -f docker-compose.prod.yml

prod-up:
	$(PROD) up -d --build
prod-down:
	$(PROD) down
prod-logs:
	$(PROD) logs --tail=100 api worker beat web
prod-ps:
	$(PROD) ps
prod-seed:
	$(PROD) run --rm api python -m app.seed
prod-admin:
	$(PROD) run --rm api python -m app.cli --email admin@example.com --password 'ChangeMe-12345'
