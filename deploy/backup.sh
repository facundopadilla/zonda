#!/usr/bin/env bash
# Zonda — daily backup of the SQLite database and uploaded photos.
#
# Usage:
#   ./deploy/backup.sh
#
# Run this ON THE VPS (it reads local paths under /opt/zonda). Intended to
# be invoked from cron once a day; see the crontab example at the bottom.

set -euo pipefail

APP_DIR="${APP_DIR:-/opt/zonda}"
DB_PATH="${DB_PATH:-$APP_DIR/backend/data/zonda.db}"
UPLOADS_DIR="${UPLOADS_DIR:-$APP_DIR/backend/data/uploads}"
BACKUP_DIR="${BACKUP_DIR:-$APP_DIR/backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"

DATE_STAMP="$(date +%Y%m%d)"
DB_BACKUP="$BACKUP_DIR/zonda-$DATE_STAMP.db"
UPLOADS_BACKUP_DIR="$BACKUP_DIR/uploads"

echo "==> Ensuring backup directories exist"
mkdir -p "$BACKUP_DIR" "$UPLOADS_BACKUP_DIR"

echo "==> Backing up SQLite database (online, WAL-safe .backup)"
sqlite3 "$DB_PATH" ".backup '$DB_BACKUP'"

echo "==> Compressing database backup"
gzip -f "$DB_BACKUP"

echo "==> Syncing uploaded photos"
rsync -a --delete "$UPLOADS_DIR/" "$UPLOADS_BACKUP_DIR/"

echo "==> Pruning database backups older than $RETENTION_DAYS days"
find "$BACKUP_DIR" -maxdepth 1 -name 'zonda-*.db.gz' -mtime "+$RETENTION_DAYS" -print -delete

echo "==> Backup complete: $DB_BACKUP.gz"

# ---------------------------------------------------------------------------
# Crontab example (run daily at 03:15, as the zonda user):
#
#   15 3 * * * /opt/zonda/deploy/backup.sh >> /opt/zonda/backups/backup.log 2>&1
#
# Install with: sudo -u zonda crontab -e
# ---------------------------------------------------------------------------
