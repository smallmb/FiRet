#!/usr/bin/env bash
set -euo pipefail

# FiReT Docker modular collector supervisor.
# Launches the selected background workers and cleanly forwards SIGTERM/SIGINT.

WORKERS_CSV="${FIRET_COLLECTORS:-stock,index,delayed,industry,news,company,technical}"
COMPANY_MIN_INTERVAL="${FIRET_COMPANY_MIN_INTERVAL:-1}"
TECHNICAL_MIN_INTERVAL="${FIRET_TECHNICAL_MIN_INTERVAL:-3}"
RESTART_DELAY="${FIRET_COLLECTOR_RESTART_DELAY:-15}"

declare -A WORKER_PIDS=()
SHUTTING_DOWN=0

start_worker() {
  local name="$1"
  local -a cmd=()
  case "$name" in
    stock)
      cmd=(python -m app.entrypoints.workers.stock --schedule)
      ;;
    index)
      cmd=(python -m app.entrypoints.workers.index --schedule)
      ;;
    delayed)
      cmd=(python -m app.entrypoints.workers.delayed --schedule)
      ;;
    industry)
      cmd=(python -m app.entrypoints.workers.industry --schedule)
      ;;
    news)
      cmd=(python -m app.entrypoints.workers.news --schedule)
      ;;
    company)
      cmd=(python -m app.entrypoints.workers.company --continuous --min-interval "$COMPANY_MIN_INTERVAL")
      ;;
    technical)
      cmd=(python -m app.entrypoints.workers.technical --continuous --min-interval "$TECHNICAL_MIN_INTERVAL")
      ;;
    *)
      echo "[collectors] Unknown worker role: $name" >&2
      return 1
      ;;
  esac

  echo "[collectors] Starting worker '$name': ${cmd[*]}"
  "${cmd[@]}" &
  WORKER_PIDS["$name"]=$!
}

shutdown() {
  if [ "$SHUTTING_DOWN" -eq 1 ]; then
    return
  fi
  SHUTTING_DOWN=1
  echo "[collectors] Received stop signal; forwarding SIGTERM to all workers..."

  mkdir -p /app/var
  touch /app/var/collector_company.stop /app/var/collector_technical.stop 2>/dev/null || true

  local name pid
  for name in "${!WORKER_PIDS[@]}"; do
    pid="${WORKER_PIDS[$name]}"
    if kill -0 "$pid" 2>/dev/null; then
      echo "[collectors] Sending SIGTERM to '$name' (pid=$pid)"
      kill -TERM "$pid" 2>/dev/null || true
    fi
  done

  local deadline=$((SECONDS + 20))
  while [ "$SECONDS" -lt "$deadline" ]; do
    local alive=0
    for name in "${!WORKER_PIDS[@]}"; do
      pid="${WORKER_PIDS[$name]}"
      if kill -0 "$pid" 2>/dev/null; then
        alive=1
        break
      fi
    done
    if [ "$alive" -eq 0 ]; then
      break
    fi
    sleep 0.5
  done

  for name in "${!WORKER_PIDS[@]}"; do
    pid="${WORKER_PIDS[$name]}"
    if kill -0 "$pid" 2>/dev/null; then
      echo "[collectors] Force-killing '$name' (pid=$pid)"
      kill -KILL "$pid" 2>/dev/null || true
    fi
  done

  wait || true
  echo "[collectors] All workers stopped cleanly."
  exit 0
}

trap shutdown TERM INT HUP

echo "[collectors] Checking PostgreSQL connectivity..."
db_ready=0
for attempt in $(seq 1 30); do
  if python -c "from sqlalchemy import text; from app.platform.database import get_engine; c = get_engine().connect(); c.execute(text('SELECT 1')); c.close()" 2>/dev/null; then
    db_ready=1
    break
  fi
  if [ "$SHUTTING_DOWN" -eq 1 ]; then
    exit 0
  fi
  echo "[collectors] Waiting for PostgreSQL (${attempt}/30)..."
  sleep 2 &
  wait $! || true
done

if [ "$db_ready" -ne 1 ]; then
  echo "[collectors] PostgreSQL is unreachable after 30 attempts; exiting." >&2
  exit 1
fi

IFS=',' read -r -a REQUESTED_WORKERS <<< "$WORKERS_CSV"
for raw in "${REQUESTED_WORKERS[@]}"; do
  worker="${raw//[[:space:]]/}"
  [ -z "$worker" ] && continue
  start_worker "$worker"
done

if [ "${#WORKER_PIDS[@]}" -eq 0 ]; then
  echo "[collectors] No workers configured in FIRET_COLLECTORS." >&2
  exit 1
fi

while [ "$SHUTTING_DOWN" -eq 0 ]; do
  exited_pid=""
  rc=0
  wait -n -p exited_pid || rc=$?
  [ "$SHUTTING_DOWN" -eq 1 ] && break

  restarted=()
  for name in "${!WORKER_PIDS[@]}"; do
    pid="${WORKER_PIDS[$name]}"
    if [ "$pid" = "$exited_pid" ]; then
      echo "[collectors] Worker '$name' (pid=$pid) exited with code $rc; restarting in ${RESTART_DELAY}s..." >&2
      restarted+=("$name")
    elif ! kill -0 "$pid" 2>/dev/null; then
      other_rc=0
      wait "$pid" || other_rc=$?
      echo "[collectors] Worker '$name' (pid=$pid) exited with code $other_rc; restarting in ${RESTART_DELAY}s..." >&2
      restarted+=("$name")
    fi
  done

  if [ "${#restarted[@]}" -gt 0 ]; then
    sleep "$RESTART_DELAY" &
    wait $! || true
    [ "$SHUTTING_DOWN" -eq 1 ] && break
    for name in "${restarted[@]}"; do
      start_worker "$name"
    done
  fi
done
