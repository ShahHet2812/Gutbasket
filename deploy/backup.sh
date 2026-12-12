#!/bin/sh
# Uses libpq's PGHOST, PGDATABASE, PGUSER and PGPASSFILE. Use an encrypted off-host mount.
set -eu
umask 077
: "${BACKUP_DIR:?Set an existing dedicated backup directory}"
: "${PGDATABASE:?Set the source database name}"
test -d "$BACKUP_DIR"
tmp=$(mktemp "$BACKUP_DIR/.brew.XXXXXXXX")
trap 'rm -f "$tmp"' EXIT
pg_dump --format=custom --no-owner --no-acl --file="$tmp"
pg_restore --list "$tmp" > /dev/null
final="$BACKUP_DIR/$(date -u +%Y%m%dT%H%M%SZ)-${tmp##*.}.dump"
mv "$tmp" "$final"
printf 'Verified archive directory: %s\n' "$final"
