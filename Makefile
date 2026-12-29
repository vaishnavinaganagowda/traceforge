.PHONY: install-backend install-frontend dev-backend dev-frontend test eval mcp docker-up docker-down

install-backend:
	python3 -m venv backend/.venv && backend/.venv/bin/pip install -r backend/requirements.txt

install-frontend:
	cd frontend && npm install

dev-backend:
	cd backend && (test -x .venv/bin/uvicorn && .venv/bin/uvicorn app.main:app --reload --port 8000 || uvicorn app.main:app --reload --port 8000)

dev-frontend:
	cd frontend && npm run dev

test:
	cd backend && (test -x .venv/bin/pytest && .venv/bin/pytest || pytest)

eval:
	python3 evals/run_eval.py --mode all --min-overall 0.85

mcp:
	cd backend && python3 -m app.mcp_server

docker-up:
	docker compose up --build

docker-down:
	docker compose down -v
