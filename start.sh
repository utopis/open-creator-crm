#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "🚀 Starting Open Creator CRM (Free Self-Hosted Creator Discovery & Seeding CRM)..."

if [ ! -f .env ] && [ -f .env.example ]; then
  echo "⚙️  First-time setup detected — copying .env.example to .env..."
  cp .env.example .env
fi

PORT=$(grep -E '^PORT=' .env 2>/dev/null | tail -n 1 | cut -d'=' -f2 | tr -d '[:space:]' || true)
PORT=${PORT:-8106}

check_port_available() {
  local target_port="$1"
  local py_cmd=""
  if command -v python3 >/dev/null 2>&1; then
    py_cmd="python3"
  elif command -v python >/dev/null 2>&1; then
    py_cmd="python"
  fi

  if [ -n "$py_cmd" ]; then
    if ! "$py_cmd" - "$target_port" <<'PY'
import socket, sys

port = int(sys.argv[1])
# Check if anything is actively accepting connections on localhost
for family, addr in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
    try:
        s = socket.socket(family, socket.SOCK_STREAM)
        s.settimeout(0.5)
        if s.connect_ex((addr, port)) == 0:
            s.close()
            sys.exit(1)
        s.close()
    except OSError:
        pass

# Also attempt a bind on 0.0.0.0 to catch listeners on all interfaces
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
try:
    s.bind(("0.0.0.0", port))
except OSError:
    sys.exit(1)
finally:
    s.close()
PY
    then
      echo "❌ Port ${target_port} is already in use."
      echo "   Stop the process using port ${target_port}, or change PORT=<other> in .env and re-run ./start.sh."
      exit 1
    fi
  elif command -v lsof >/dev/null 2>&1; then
    if lsof -iTCP:"${target_port}" -sTCP:LISTEN >/dev/null 2>&1; then
      echo "❌ Port ${target_port} is already in use."
      echo "   Stop the process using port ${target_port}, or change PORT=<other> in .env and re-run ./start.sh."
      exit 1
    fi
  fi
}

check_port_available "${PORT}"

if [ "${USE_DOCKER:-0}" = "1" ]; then
  if ! command -v docker >/dev/null 2>&1; then
    echo "❌ Docker is not installed. Grab Docker Desktop free at https://www.docker.com/products/docker-desktop/"
    exit 1
  fi
  echo "🐳 Booting Open Creator CRM via Docker Compose..."
  docker compose up -d --build
  echo ""
  echo "✅ Open Creator CRM is starting up in Docker!"
  echo "👉 Open http://localhost:${PORT} in your browser"
  echo "💡 View logs with: docker compose logs -f web"
  exit 0
fi

if ! command -v uv >/dev/null 2>&1; then
  echo "❌ uv is not installed. Install it in 5 seconds: curl -LsSf https://astral.sh/uv/install.sh | sh"
  exit 1
fi

echo "📦 Syncing Python backend dependencies with uv..."
uv sync

if [ ! -d "web/dist" ] || [ ! -f "web/dist/index.html" ]; then
  if ! command -v npm >/dev/null 2>&1; then
    echo "❌ npm is not installed. Install Node.js 20+ from https://nodejs.org/ to build the frontend."
    exit 1
  fi
  echo "🎨 Building React frontend (./web/dist)..."
  (cd web && npm install --no-audit --no-fund && npm run build)
fi

mkdir -p data

echo ""
echo "✅ Open Creator CRM is ready!"
echo "👉 Open http://localhost:${PORT} in your browser"
echo "💡 Press Ctrl+C to stop. Reset demo data anytime with: uv run python -m app.seed"
echo ""

exec uv run uvicorn app.main:app --host 0.0.0.0 --port "${PORT}"
