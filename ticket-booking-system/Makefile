.PHONY: up down logs migrate seed test-backend test-e2e

up:
	docker compose up --build

down:
	docker compose down -v

logs:
	docker compose logs -f

migrate:
	docker compose exec backend alembic upgrade head

seed:
	docker compose exec backend python -m app.db.seed

test-backend:
	docker compose exec backend pytest -v

test-e2e:
	docker compose exec frontend npx playwright test
