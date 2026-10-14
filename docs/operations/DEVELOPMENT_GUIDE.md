# PROVENANCE - Development & Operation Guide

## Prerequisites (Windows)
- Python 3.10+
- Virtual environment with dependencies from pyproject.toml

## Commands
- Install: pip install -e .
- Start Local Server: python -m uvicorn provenance.api.app:app --host 127.0.0.1 --port 8000
- Run Full Test Suite: pytest
