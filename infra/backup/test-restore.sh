#!/bin/sh
# Proves a backup restores: back up the database named by PG*, restore it into a new
# database, and compare the row count of every table. Also checks that a wrong key
# cannot read the backup. Used by CI and by the monthly restore drill (runbook).
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
source_db="$PGDATABASE"
target_db="${source_db}_restore_test"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"; PGDATABASE=postgres dropdb --if-exists "$target_db" >/dev/null 2>&1 || true' EXIT

age-keygen -o "$tmp/key.txt" 2>/dev/null
age-keygen -o "$tmp/wrong.txt" 2>/dev/null
recipient="$(age-keygen -y "$tmp/key.txt")"

mkdir -p "$tmp/media/records" && echo "encrypted-bytes" > "$tmp/media/records/sample.bin"
BACKUP_AGE_RECIPIENT="$recipient" BACKUP_DIR="$tmp/backups" MEDIA_DIR="$tmp/media" \
  "$here/backup.sh"
archive="$(ls -1 "$tmp"/backups/daily/*.age | head -n 1)"
test -s "$tmp/backups/last-success"

if age --decrypt --identity "$tmp/wrong.txt" "$archive" >/dev/null 2>&1; then
  echo "FAIL: backup readable with the wrong key" >&2
  exit 1
fi
if tar -tzf "$archive" >/dev/null 2>&1; then
  echo "FAIL: backup is not encrypted" >&2
  exit 1
fi

counts() {
  psql -At -d "$1" -c "select table_name from information_schema.tables
    where table_schema='public' and table_type='BASE TABLE' order by 1" |
    while read -r t; do echo "$t $(psql -At -d "$1" -c "select count(*) from \"$t\"")"; done
}

PGDATABASE=postgres dropdb --if-exists "$target_db"
PGDATABASE=postgres createdb "$target_db"
PGDATABASE="$target_db" "$here/restore.sh" "$archive" "$tmp/key.txt" "$tmp/restored-media"
cmp "$tmp/media/records/sample.bin" "$tmp/restored-media/records/sample.bin"

counts "$source_db" > "$tmp/before.txt"
counts "$target_db" > "$tmp/after.txt"
if ! diff -u "$tmp/before.txt" "$tmp/after.txt"; then
  echo "FAIL: row counts differ after restore" >&2
  exit 1
fi
rows="$(awk '{s+=$2} END {print s}' "$tmp/after.txt")"
echo "restore test ok: $(wc -l < "$tmp/after.txt") tables, $rows rows, media restored"
