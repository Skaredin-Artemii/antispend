#!/bin/sh
set -eu
umask 077

backup_dir=${1:-/backups}
mkdir -p "$backup_dir"
timestamp=$(date -u +%Y%m%dT%H%M%SZ)
temporary=$(mktemp "$backup_dir/.antispend-$timestamp.XXXXXX")
trap 'rm -f "$temporary"' EXIT HUP INT TERM
pg_dump --format=custom --no-owner --no-acl --file="$temporary" --dbname="${PGDATABASE:-antispend}"
pg_restore --list "$temporary" >/dev/null
final="$backup_dir/antispend-$timestamp.dump"
ln "$temporary" "$final"
printf '%s\n' "$final"
