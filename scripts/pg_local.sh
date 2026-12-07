#!/usr/bin/env bash
# Start a throwaway PostgreSQL 17 cluster on port 5433 (no Docker needed) and create the two databases.
# Usage: scripts/pg_local.sh start | stop     PGDATA defaults to a temp dir outside the repo.
set -euo pipefail
export PATH="/opt/homebrew/opt/postgresql@17/bin:$PATH"
PGDATA="${PGDATA:-${TMPDIR:-/tmp}/storefront-switch-pg}"
PORT="${PGPORT_LOCAL:-5433}"
case "${1:-start}" in
  start)
    [ -d "$PGDATA" ] || initdb -D "$PGDATA" -U postgres --auth=trust -E UTF8 >/dev/null
    pg_ctl -D "$PGDATA" -o "-p $PORT -k /tmp -c listen_addresses=127.0.0.1" -l "$PGDATA/server.log" start
    for db in storefront_switch storefront_switch_test; do
      psql -h 127.0.0.1 -p "$PORT" -U postgres -tc "SELECT 1 FROM pg_database WHERE datname='$db'" | grep -q 1 \
        || psql -h 127.0.0.1 -p "$PORT" -U postgres -c "CREATE DATABASE $db"
    done
    echo "PostgreSQL ready on 127.0.0.1:$PORT (data: $PGDATA)";;
  stop) pg_ctl -D "$PGDATA" stop;;
  *) echo "usage: $0 start|stop"; exit 1;;
esac
