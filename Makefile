.PHONY: install run test lint migrate seed docker-up docker-down

install:
	python -m pip install -r requirements.txt

run:
	uvicorn app.main:app --reload

test:
	pytest --cov=app --cov-report=term-missing

lint:
	ruff check .

migrate:
	alembic upgrade head

seed:
	python -m scripts.seed

docker-up:
	docker compose up --build

docker-down:
	docker compose down
