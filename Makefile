.PHONY: run test lint demo evidence mutation reset
PY ?= python3
export PYTHONPATH := src
run:      ; $(PY) -m stagegate serve
test:     ; $(PY) -m pytest -q
lint:     ; $(PY) -m ruff check src tests scripts
demo:     ; $(PY) scripts/demo.py
evidence: ; $(PY) scripts/gen_traceability.py
mutation: ; $(PY) scripts/mutation_check.py
reset:    ; $(PY) -m stagegate reset
