#!/bin/sh
# Encrypted backup of the database and uploaded files.
#
# The archive is encrypted to an age public key (BACKUP_AGE_RECIPIENT). The server can
# write backups but cannot read them: the private key is kept offline by the owner.
# Keeps BACKUP_KEEP_DAILY daily and BACKUP_KEEP_WEEKLY weekly copies (Fridays), copies
# them to an S3-compatible bucket when BACKUP_RCLONE_REMOTE is set, and records the time
# of the last success in $BACKUP_DIR/last-success for the health check.
#
# Needs: pg_dump, tar, age (and rclone for off-site copies). Database from PG* variables.
set -eu

: "${BACKUP_AGE_RECIPIENT:?set BACKUP_AGE_RECIPIENT to the age public key (age1...)}"
BACKUP_DIR="${BACKUP_DIR:-/backups}"
MEDIA_DIR="${MEDIA_DIR:-/data/media}"
KEEP_DAILY="${BACKUP_KEEP_DAILY:-14}"
KEEP_WEEKLY="${BACKUP_KEEP_WEEKLY:-8}"

stamp="$(date -u +%Y%m%d-%H%M%S)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$BACKUP_DIR/daily" "$BACKUP_DIR/weekly"

pg_dump --format=custom --no-owner --no-privileges --file="$work/db.dump"
mkdir -p "$work/media"
if [ -d "$MEDIA_DIR" ]; then cp -a "$MEDIA_DIR/." "$work/media/"; fi
echo "$stamp" > "$work/STAMP"

out="$BACKUP_DIR/daily/sehati-$stamp.tar.gz.age"
tar -C "$work" -czf - db.dump media STAMP | age --encrypt --recipient "$BACKUP_AGE_RECIPIENT" > "$out.part"
mv "$out.part" "$out"

if [ "$(date -u +%u)" = "5" ]; then cp "$out" "$BACKUP_DIR/weekly/"; fi

prune() { # keep the newest $2 files in $1
  ls -1t "$1"/sehati-*.tar.gz.age 2>/dev/null | tail -n +"$(($2 + 1))" | while read -r old; do rm -f "$old"; done
}
prune "$BACKUP_DIR/daily" "$KEEP_DAILY"
prune "$BACKUP_DIR/weekly" "$KEEP_WEEKLY"

if [ -n "${BACKUP_RCLONE_REMOTE:-}" ]; then
  rclone sync "$BACKUP_DIR" "$BACKUP_RCLONE_REMOTE" --exclude last-success
fi

date -u +%s > "$BACKUP_DIR/last-success"
echo "backup ok: $out ($(du -h "$out" | cut -f1))"
