#!/bin/sh
set -eu
[ -n "${REMINDER_CRON_SECRET:-}" ] || exit 0
curl --fail --silent --show-error --max-time 240 \
  --header "X-Cron-Secret: $REMINDER_CRON_SECRET" \
  --request POST http://api:8000/api/v1/cron/send-reminders
