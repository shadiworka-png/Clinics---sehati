#!/bin/sh
# Restore a backup made by backup.sh into the database named by the PG* variables.
#
#   restore.sh <backup.tar.gz.age> <age identity file> [media target dir]
#
# The target database should be empty (a new database, or the old one after a drop and
# create): restoring over live data is refused unless RESTORE_FORCE=1.
set -eu

archive="${1:?usage: restore.sh <backup.tar.gz.age> <identity file> [media dir]}"
identity="${2:?usage: restore.sh <backup.tar.gz.age> <identity file> [media dir]}"
media_target="${3:-}"

tables="$(psql -At -c "select count(*) from information_schema.tables where table_schema='public'")"
if [ "$tables" != "0" ] && [ "${RESTORE_FORCE:-0}" != "1" ]; then
  echo "refusing: database $PGDATABASE is not empty (set RESTORE_FORCE=1 to restore over it)" >&2
  exit 1
fi

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
age --decrypt --identity "$identity" "$archive" | tar -C "$work" -xzf -
echo "restoring backup taken $(cat "$work/STAMP")"

clean=""
if [ "${RESTORE_FORCE:-0}" = "1" ]; then clean="--clean --if-exists"; fi
psql -q -c "create extension if not exists pg_trgm" >/dev/null
pg_restore --no-owner --no-privileges --exit-on-error --single-transaction \
  $clean --dbname="$PGDATABASE" "$work/db.dump"

if [ -n "$media_target" ]; then
  mkdir -p "$media_target"
  cp -a "$work/media/." "$media_target/"
fi
echo "restore ok"
