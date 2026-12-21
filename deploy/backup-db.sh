#!/usr/bin/env bash
# Nightly Postgres backup: dump, check it restores, copy it to private R2.
#
# Runs from dockeruser's crontab on the host:
#   0 1 * * * /home/dockeruser/jdiobestem-platform/backup-db.sh >> /home/dockeruser/jdiobestem-platform/backup-db.log 2>&1
#
# Touches only this compose project: it reads from the `db` container and starts
# one short-lived container from the jdiobestem-web image to talk to R2.
# Credentials for the backup bucket live in .env.backup (mode 600, host only).
set -euo pipefail
cd "$(dirname "$0")"

DC="docker compose -f docker-compose.prod.yml --env-file .env.prod"
LOCAL_DAYS=7
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUT="backups/daily-$STAMP.dump"

log() { echo "[$(date -u +%FT%TZ)] $*"; }

[ -f .env.backup ] || { log "FAILED: .env.backup is missing"; exit 1; }
mkdir -p backups
umask 077
trap 'rm -f "$OUT.part"' EXIT

log "dumping database"
# -Fc: compressed custom format, restored with pg_restore.
$DC exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$OUT.part"

# A dump pg_restore can't read is worse than none, because it looks like one.
if ! $DC exec -T db pg_restore --list < "$OUT.part" > /dev/null; then
  log "FAILED: dump is not readable by pg_restore"; exit 1
fi
mv "$OUT.part" "$OUT"
log "wrote $OUT ($(stat -c %s "$OUT") bytes)"

docker run --rm --env-file .env.backup \
  -v "$PWD/backups:/backups:ro" -v "$PWD/r2_backup.py:/r2_backup.py:ro" \
  jdiobestem-web:latest python /r2_backup.py upload "/$OUT"

# Local copies are only a convenience; R2 holds the history. Leaves the
# pre-deploy-*.dump files alone.
find backups -name 'daily-*.dump' -mtime +"$LOCAL_DAYS" -delete
log "done"
