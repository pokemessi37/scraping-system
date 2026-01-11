#!/bin/bash

echo "Running test suite..."

# Unit tests
pytest tests/ -v --cov=core --cov=scrapers --cov=workers --cov-report=html

# Coverage report
echo "
Coverage report generated in htmlcov/index.html"

# Integration tests
echo "
Running integration tests..."
pytest tests/integration/ -v

echo "
✅ All tests completed"