#!/bin/bash
# Daily pipeline runner for macOS launchd (free alternative to a server).
#
# What it does, in order:
#   1. makes sure Docker Desktop and the Postgres/MinIO stack are up
#   2. crawls today's TopDev pages into MinIO
#   3. loads the new partition into Postgres
#   4. rebuilds and tests the dbt models
#
# Every run appends to logs/pipeline-YYYY-MM-DD.log, so a failed morning can be
# diagnosed later without a monitoring stack.
set -uo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR" || exit 1

mkdir -p "$PROJECT_DIR/logs"
LOG_FILE="$PROJECT_DIR/logs/pipeline-$(date +%Y-%m-%d).log"
exec >>"$LOG_FILE" 2>&1

PAGES="${PAGES:-40}"

echo "=============================================================="
echo "start: $(date '+%Y-%m-%d %H:%M:%S') | pages=$PAGES"
echo "=============================================================="

# --- 1. Docker -------------------------------------------------------------
if ! docker info >/dev/null 2>&1; then
    echo "docker daemon is down, starting Docker Desktop..."
    open -a Docker || true
    for _ in $(seq 1 60); do
        docker info >/dev/null 2>&1 && break
        sleep 2
    done
fi

if ! docker info >/dev/null 2>&1; then
    echo "ERROR: Docker did not start; aborting run"
    exit 1
fi

make up || { echo "ERROR: docker compose up failed"; exit 1; }

for _ in $(seq 1 30); do
    docker compose exec -T postgres pg_isready -U djm -d jobmarket >/dev/null 2>&1 && break
    sleep 2
done

# --- 2. crawl --------------------------------------------------------------
make scrape PAGES="$PAGES" || echo "WARN: scrape exited non-zero, continuing with what was written"

# --- 3. load ---------------------------------------------------------------
make load || { echo "ERROR: load failed"; exit 1; }

# --- 4. transform + tests --------------------------------------------------
make dbt-build || { echo "ERROR: dbt build failed"; exit 1; }

echo "done: $(date '+%Y-%m-%d %H:%M:%S')"
