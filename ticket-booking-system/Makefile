.PHONY: up down logs test

up:
	docker compose up --build

down:
	docker compose down -v

logs:
	docker compose logs -f

test:
	docker compose exec auth-service pytest -v
	docker compose exec booking-service pytest -v
	docker compose exec payment-service pytest -v
	docker compose exec ticket-service pytest -v
