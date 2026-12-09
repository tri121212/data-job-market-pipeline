#!/bin/bash
# Daily pipeline runner for macOS launchd (free alternative to a server).
#
# What it does, in order:
#   1. makes sure Docker Desktop and the Postgres/MinIO stack are up
#   2. crawls today's TopDev pages into MinIO
#   3. loads the new partition into Postgres
#   4. checks source freshness and rebuilds/tests the dbt models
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

# One id for the whole run: every stage's JSON log line carries it, so a
# morning post-mortem is a single jq filter instead of grepping timestamps.
export RUN_ID="${RUN_ID:-$(date -u +%Y%m%dT%H%M%SZ)-$$}"

echo "=============================================================="
echo "start: $(date '+%Y-%m-%d %H:%M:%S') | pages=$PAGES | run_id=$RUN_ID"
echo "=============================================================="

STAGE="startup"
SCRAPE_FAILED=0
on_exit() {
    local status=$?
    if [ "$status" -ne 0 ]; then
        echo "ERROR: pipeline failed at stage=$STAGE exit=$status"
        "$PROJECT_DIR/.venv/bin/python" "$PROJECT_DIR/scripts/daily_alert.py" \
            --stage "$STAGE" --run-id "$RUN_ID" --log "$LOG_FILE" || \
            echo "ERROR: failed to send email alert"
    fi
}
trap on_exit EXIT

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

STAGE="docker"
make up || { echo "ERROR: docker compose up failed"; exit 1; }

for _ in $(seq 1 30); do
    docker compose exec -T postgres pg_isready -U djm -d jobmarket >/dev/null 2>&1 && break
    sleep 2
done

# --- 1b. clock guard -------------------------------------------------------
# Docker's Linux VM clock can lag behind macOS right after a wake-up, and MinIO
# rejects signed requests whose timestamp is >15 min away (RequestTimeTooSkewed).
# A 07:00 run that resumes from Deep Idle hits this; wait for the VM clock to
# resync, and restart Docker Desktop only if waiting is not enough.
MAX_SKEW=600

source "$PROJECT_DIR/scripts/clock_check.sh"

read_clock_skew() {
    skew=$(clock_skew) || { echo "ERROR: could not measure Docker clock skew"; exit 1; }
}

STAGE="clock_sync"
read_clock_skew
if [ "$skew" -gt "$MAX_SKEW" ]; then
    echo "WARN: docker VM clock is ${skew}s off (typical after wake); waiting for resync"
    for _ in $(seq 1 30); do
        sleep 20
        read_clock_skew
        [ "$skew" -le "$MAX_SKEW" ] && break
        echo "  still ${skew}s off"
    done
fi

if [ "$skew" -gt "$MAX_SKEW" ]; then
    echo "WARN: still ${skew}s off; restarting Docker Desktop"
    osascript -e 'quit app "Docker"' >/dev/null 2>&1 || true
    sleep 8
    open -a Docker || true
    for _ in $(seq 1 60); do
        docker info >/dev/null 2>&1 && break
        sleep 2
    done
    make up || { echo "ERROR: docker compose up failed after restart"; exit 1; }
    read_clock_skew
fi

if [ "$skew" -gt "$MAX_SKEW" ]; then
    echo "ERROR: clock skew ${skew}s persists; MinIO would reject every request"
    exit 1
fi

echo "clock skew ok: ${skew}s"

# Verify a signed read before making network requests to the source site.
"$PROJECT_DIR/.venv/bin/python" -m scripts.check_storage || {
    echo "ERROR: signed MinIO preflight failed"; exit 1;
}

# --- 2. crawl --------------------------------------------------------------
STAGE="scrape"
make scrape PAGES="$PAGES" || { SCRAPE_FAILED=1; echo "WARN: scrape exited non-zero, continuing with what was written"; }

# --- 3. load ---------------------------------------------------------------
STAGE="load"
make load || { echo "ERROR: load failed"; exit 1; }

# --- 4. freshness + transform + tests --------------------------------------
STAGE="dbt_freshness"
make dbt-freshness || { echo "ERROR: dbt source freshness failed"; exit 1; }
STAGE="dbt_build"
make dbt-build || { echo "ERROR: dbt build failed"; exit 1; }

STAGE="data_quality"
"$PROJECT_DIR/.venv/bin/python" "$PROJECT_DIR/scripts/daily_quality.py" \
    --log "$LOG_FILE" --date "$(date +%F)" --run-id "$RUN_ID" || exit 1
if [ "$SCRAPE_FAILED" -ne 0 ]; then
    STAGE="scrape"
    exit 1
fi

echo "done: $(date '+%Y-%m-%d %H:%M:%S')"
