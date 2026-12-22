#!/usr/bin/env bash
# Runs one chaos scenario right now, skipping the random start delay.
# Usage: chaos/run-now.sh <kill-api-pod|redis-down|postgres-down|bad-image> [duration_s]
set -euo pipefail

SCENARIO="${1:?usage: $0 <kill-api-pod|redis-down|postgres-down|bad-image> [duration_s]}"
DURATION="${2:-300}"
JOB="chaos-manual-$(date +%s)"

kubectl create job "$JOB" --from=cronjob/chaos-injector -n chaos --dry-run=client -o yaml \
  | kubectl set env --local -f - -o yaml \
      CHAOS_SCENARIO="$SCENARIO" \
      CHAOS_MAX_START_DELAY_SECONDS=0 \
      CHAOS_DURATION_SECONDS="$DURATION" \
  | kubectl apply -f -

echo "Started $JOB. Follow it with: kubectl logs -n chaos -f job/$JOB"