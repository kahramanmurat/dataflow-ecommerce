.PHONY: setup download ingest dbt-run dbt-test dbt-build dbt-docs airflow-up airflow-down dashboard test clean help

VENV := .venv
PYTHON := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
DBT := $(VENV)/bin/dbt
STREAMLIT := $(VENV)/bin/streamlit

help: ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

setup: ## Install dependencies and setup environment
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt
	$(PIP) install -r dashboard/requirements.txt
	$(PIP) install -r requirements-dev.txt
	@echo "Environment setup complete. Activate with: source $(VENV)/bin/activate"

download: ## Download Olist dataset from Kaggle
	$(PYTHON) scripts/download_dataset.py

ingest: ## Run PySpark data ingestion
	$(PYTHON) ingestion/notebooks/01_ingest_csv.py
	$(PYTHON) ingestion/notebooks/02_ingest_json.py
	$(PYTHON) ingestion/notebooks/03_data_quality.py

snowflake-setup: ## Run Snowflake setup scripts
	@echo "Run Snowflake setup scripts in order:"
	@echo "  snowflake/setup/01_databases.sql"
	@echo "  snowflake/setup/02_schemas.sql"
	@echo "  snowflake/setup/03_warehouses.sql"
	@echo "  snowflake/setup/04_stages.sql"
	@echo "  snowflake/setup/05_file_formats.sql"
	@echo "  snowflake/setup/06_copy_into.sql"

dbt-deps: ## Install dbt packages
	cd dbt_project && $(DBT) deps

dbt-run: ## Run dbt models
	cd dbt_project && $(DBT) run

dbt-test: ## Run dbt tests
	cd dbt_project && $(DBT) test

dbt-build: ## Run dbt build (run + test)
	cd dbt_project && $(DBT) build

dbt-docs: ## Generate and serve dbt docs
	cd dbt_project && $(DBT) docs generate && $(DBT) docs serve

airflow-up: ## Start Airflow with Docker Compose
	docker-compose up -d airflow-webserver airflow-scheduler

airflow-down: ## Stop Airflow
	docker-compose down

dashboard: ## Run Streamlit dashboard
	$(STREAMLIT) run dashboard/app.py

test: ## Run all tests
	$(PYTHON) -m pytest ingestion/tests/ -v
	cd dbt_project && $(DBT) test

lint: ## Run linters
	$(PYTHON) -m flake8 ingestion/src/ dashboard/ scripts/
	$(PYTHON) -m black --check ingestion/src/ dashboard/ scripts/
	cd dbt_project && $(DBT) compile

format: ## Format code
	$(PYTHON) -m black ingestion/src/ dashboard/ scripts/
	$(PYTHON) -m isort ingestion/src/ dashboard/ scripts/

clean: ## Clean generated files
	rm -rf $(VENV)
	rm -rf dbt_project/target/
	rm -rf dbt_project/dbt_packages/
	rm -rf dbt_project/logs/
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true

docker-build: ## Build Docker images
	docker-compose build

docker-up: ## Start all services
	docker-compose up -d

docker-down: ## Stop all services
	docker-compose down

pipeline: download ingest dbt-deps dbt-build ## Run full pipeline
	@echo "Pipeline complete!"
