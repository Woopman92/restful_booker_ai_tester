.DEFAULT_GOAL := help

DOCKER ?= docker
POETRY ?= poetry
IMAGE ?= restful-booker-tests:local
PYTEST_ARGS ?=
BOOKER_BASE_URL ?= https://restful-booker.herokuapp.com
BOOKER_TIMEOUT ?= 10

PYTHON_SOURCES := constants.py tests checkers helpers
CONTAINER := $(DOCKER) run --rm --init
LOCAL_RUN := VIRTUAL_ENV="$(CURDIR)/.venv" $(POETRY) run

ALLURE_MOUNT := --user "$(shell id -u):$(shell id -g)" \
	--mount 'type=bind,source=$(CURDIR)/allure_reports,target=/app/allure_reports'
ALLURE_PYTEST = sh -c 'status=0; \
	pytest "$$@" --alluredir=allure_reports/results --clean-alluredir || status=$$?; \
	cd allure_reports/results && python -m zipfile -c ../results.zip . && exit $$status' sh
DOCKER_TEST_RUN := $(CONTAINER) --env BOOKER_BASE_URL="$(BOOKER_BASE_URL)" --env BOOKER_TIMEOUT="$(BOOKER_TIMEOUT)"
LOCAL_TEST_RUN = BOOKER_BASE_URL="$(BOOKER_BASE_URL)" BOOKER_TIMEOUT="$(BOOKER_TIMEOUT)" $(LOCAL_RUN)

.PHONY: help build test test-local report-dir test-allure test-allure-local \
	lint lint-local vulture vulture-local deadfixtures deadfixtures-local format format-local

# Show available development commands.
help:
	@printf '%s\n' \
		'make build   Build the test image' \
		'make test    Build the image and run pytest (PYTEST_ARGS="..." for options)' \
		'make test-allure        Run container tests and archive Allure results' \
		'make test-allure-local  Run local tests and archive Allure results' \
		'make lint    Build the image and check imports, formatting and flake8' \
		'make vulture       Scan project sources for unused code in Docker' \
		'make vulture-local Scan project sources for unused code in the local .venv' \
		'make deadfixtures       Check for unused pytest fixtures in Docker' \
		'make deadfixtures-local Check for unused pytest fixtures in the local .venv' \
		'make format  Build the image and format the source files on the host' \
		'make test-local    Run pytest in the local .venv using Poetry' \
		'make lint-local    Check imports, formatting and flake8 in the local .venv' \
		'make format-local  Format the source files in the local .venv'

# Build the Docker image used by container commands.
build:
	$(DOCKER) build --tag "$(IMAGE)" .

# Run the API test suite.
test: build
	$(DOCKER_TEST_RUN) "$(IMAGE)" pytest $(PYTEST_ARGS)

test-local:
	$(LOCAL_TEST_RUN) pytest $(PYTEST_ARGS)

report-dir:
	mkdir -p allure_reports/results

test-allure: build report-dir
	$(DOCKER_TEST_RUN) $(ALLURE_MOUNT) "$(IMAGE)" $(ALLURE_PYTEST) -o cache_dir=/tmp/pytest-cache $(PYTEST_ARGS)

test-allure-local: report-dir
	$(LOCAL_TEST_RUN) $(ALLURE_PYTEST) $(PYTEST_ARGS)

# Check import order, formatting, and lint rules.
lint: build
	$(CONTAINER) "$(IMAGE)" sh -c \
		'isort --check-only $(PYTHON_SOURCES) && yapf --diff --recursive $(PYTHON_SOURCES) && flake8 $(PYTHON_SOURCES)'

lint-local:
	$(LOCAL_RUN) isort --check-only $(PYTHON_SOURCES)
	$(LOCAL_RUN) yapf --diff --recursive $(PYTHON_SOURCES)
	$(LOCAL_RUN) flake8 $(PYTHON_SOURCES)

# Find potentially unused Python code and pytest fixtures.
vulture: build
	$(CONTAINER) "$(IMAGE)" vulture $(PYTHON_SOURCES)

vulture-local:
	$(LOCAL_RUN) vulture $(PYTHON_SOURCES)

deadfixtures: build
	$(CONTAINER) "$(IMAGE)" pytest --dead-fixtures

deadfixtures-local:
	$(LOCAL_RUN) pytest --dead-fixtures

# Apply import sorting and formatting to project files.
format: build
	$(CONTAINER) --user "$(shell id -u):$(shell id -g)" \
		--mount 'type=bind,source=$(CURDIR),target=/app' \
		"$(IMAGE)" sh -c 'isort $(PYTHON_SOURCES) && yapf --in-place --recursive $(PYTHON_SOURCES)'

format-local:
	$(LOCAL_RUN) isort $(PYTHON_SOURCES)
	$(LOCAL_RUN) yapf --in-place --recursive $(PYTHON_SOURCES)
