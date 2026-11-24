PYTHON ?= python

.PHONY: install test lint run bench bench-live docker clean

install:  ## install the app and dev tools in the current environment
	$(PYTHON) -m pip install -e ".[dev]"

test:  ## run the test suite
	$(PYTHON) -m pytest -q

lint:  ## static checks
	$(PYTHON) -m ruff check backend benchmarks

run:  ## start the API and web UI on http://127.0.0.1:8000
	$(PYTHON) -m uvicorn provenance.api.app:app --host 127.0.0.1 --port 8000 --reload

bench:  ## reproduce benchmarks/RESULTS.md offline (cached LLM verdicts)
	$(PYTHON) -m benchmarks.run

bench-live:  ## same, calling Groq for verdicts missing from the cache (needs GROQ_API_KEY)
	$(PYTHON) -m benchmarks.run --llm live

docker:  ## build and run the container
	docker compose up --build

clean:
	rm -rf .pytest_cache .ruff_cache .hypothesis build dist *.egg-info
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
