PYTHON ?= python3

install:
	$(PYTHON) -m pip install -r requirements.txt

run:
	PYTHONPATH=src $(PYTHON) -m weather_pipeline run --days 365

test:
	$(PYTHON) -m pytest -q

.PHONY: install run test
