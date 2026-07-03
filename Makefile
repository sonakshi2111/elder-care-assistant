.PHONY: install playground run test lint

install:
	uv sync

playground:
	uv run adk web app --host 127.0.0.1 --port 18081 --reload_agents

run:
	uv run uvicorn app.agent_runtime_app:agent_runtime --host 0.0.0.0 --port 8090

test:
	uv run pytest tests/unit tests/integration -v

lint:
	uv run ruff check app tests

# Windows: kill any stale server before relaunching playground
kill-server:
	-powershell -Command "Get-Process -Id (Get-NetTCPConnection -LocalPort 18081, 8090 -ErrorAction SilentlyContinue).OwningProcess | Stop-Process -Force"
