#!/bin/sh
set -eu

if [ "$#" -ne 2 ] || [ ! -r "$1" ] || [ -z "$2" ]; then
  printf '%s\n' 'Usage: restore.sh /path/backup.dump empty_target_database' >&2
  exit 2
fi

if [ "$2" = "${PGDATABASE:-antispend}" ]; then
  printf '%s\n' 'Use a separate empty target database to verify the restore.' >&2
  exit 2
fi

pg_restore --list "$1" >/dev/null
pg_restore --exit-on-error --single-transaction --no-owner --no-acl --dbname="$2" "$1"
