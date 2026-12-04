

.PHONY: lint test docs migration

lint:
	isort dbased tests
	black dbased tests
	flake8 dbased tests

test:
	poetry run pytest tests --cov=dbased --cov-report=term-missing

docs:
	poetry run mkdocs serve

migration:
	poetry run alembic revision --autogenerate -m "$(m)"
