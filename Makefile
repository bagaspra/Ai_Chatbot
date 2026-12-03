.PHONY: setup dev check test e2e check-arch

setup:
	python -m pip install -r requirements.txt
	@if [ -f frontend/package.json ]; then cd frontend && npm install; fi

dev:
	@echo "Start backend: python -m uvicorn backend.app.main:app --reload --port 8000"
	@echo "Start frontend: cd frontend && npm run dev"

check:
	bash ./init.sh

test:
	@if [ -d backend/tests ]; then python -m pytest backend/tests; else echo "No backend tests found."; fi
	@if [ -f frontend/package.json ]; then cd frontend && npm test; fi

e2e:
	@if [ -d backend/tests/e2e ]; then python -m pytest backend/tests/e2e; else echo "No end-to-end test suite found."; fi
	bash scripts/check-arch.sh

check-arch:
	bash scripts/check-arch.sh
