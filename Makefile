.PHONY: install test lint up down run logs

install:
	pip install -r requirements-dev.txt

test:
	pytest -q

lint:
	ruff check . && ruff format --check .

up:
	docker compose up -d --build

down:
	docker compose down

run:
	python -m pipeline.main

logs:
	docker compose logs -f pipeline
