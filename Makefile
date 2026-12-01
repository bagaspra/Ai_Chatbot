.PHONY: setup dev check test vcr verify-feature e2e check-arch session-start session-end clean-check

setup:
	python -m pip install -r requirements.txt
	@if [ -f frontend/package.json ]; then cd frontend && npm install; fi

dev:
	@echo "Start backend: python -m uvicorn backend.app.main:app --reload --port 8000"
	@echo "Start frontend: cd frontend && npm run dev"

check:
	bash ./init.sh

test:
	@if [ -d backend/tests ]; then python -m pytest backend/tests; else echo "No backend/tests yet (scheduled for F01)."; fi
	@if [ -f frontend/package.json ]; then cd frontend && npm test; fi

vcr:
	@python -c "import json; fl=json.load(open('feature_list.json',encoding='utf-8'))['features']; p=sum(1 for f in fl if f.get('state')=='passing'); a=sum(1 for f in fl if f.get('state') in ('active','passing')); print(f'VCR: {p}/{a} ({(p/a if a else 1.0):.2f}) — passing={p}, active={a-p}, total={len(fl)}')"

verify-feature:
	bash scripts/verify-feature.sh $(F)

e2e:
	@if [ -d backend/tests/e2e ]; then python -m pytest backend/tests/e2e; else echo "No backend/tests/e2e suite yet."; fi
	bash scripts/check-arch.sh

check-arch:
	bash scripts/check-arch.sh

session-start:
	bash scripts/session-trace.sh start

session-end:
	bash scripts/session-trace.sh end

clean-check:
	bash scripts/clean-state-check.sh .
