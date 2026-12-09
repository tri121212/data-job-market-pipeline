#!/bin/bash
# Read a clock difference only when the container returns a valid timestamp.
clock_skew() {
    local host_ts vm_ts delta
    host_ts=$(date +%s) || return 1
    vm_ts=$(docker compose exec -T minio date +%s 2>/dev/null | tr -d '\r') || return 1
    case "$host_ts:$vm_ts" in
        *[!0-9:]*|:*|*:) return 1 ;;
    esac
    delta=$((host_ts - vm_ts))
    echo $((delta < 0 ? -delta : delta))
}
