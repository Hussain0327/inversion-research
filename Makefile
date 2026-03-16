.PHONY: up down migrate test lint format logs shell dbshell

up:
	docker compose up -d

down:
	docker compose down

build:
	docker compose build

migrate:
	docker compose exec api alembic upgrade head

migration:
	docker compose exec api alembic revision --autogenerate -m "$(msg)"

test:
	pytest tests/ -v

test-cov:
	pytest tests/ -v --cov=src --cov-report=term-missing

lint:
	ruff check src/ tests/

format:
	ruff format src/ tests/
	ruff check --fix src/ tests/

logs:
	docker compose logs -f

shell:
	docker compose exec api /bin/bash

dbshell:
	docker compose exec postgres psql -U inversion -d inversion_engine
