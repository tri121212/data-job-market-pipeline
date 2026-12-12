#!/bin/bash
# Read a clock difference only when the container returns a valid timestamp.
clock_skew() {
    local host_before host_after vm_ts delta_before delta_after
    host_before=$(date +%s) || return 1
    vm_ts=$(docker compose exec -T minio date +%s 2>/dev/null | tr -d '\r') || return 1
    host_after=$(date +%s) || return 1
    case "$host_before:$vm_ts:$host_after" in
        *[!0-9:]*|:*|*:) return 1 ;;
    esac
    case "$host_before:$vm_ts:$host_after" in *::* ) return 1 ;; esac
    # A paused or slow docker exec can make a stale host timestamp look current.
    [ "$host_after" -ge "$host_before" ] && [ $((host_after-host_before)) -le 5 ] || return 1
    delta_before=$((host_before - vm_ts))
    delta_after=$((host_after - vm_ts))
    [ "$delta_before" -ge 0 ] || delta_before=$((-delta_before))
    [ "$delta_after" -ge 0 ] || delta_after=$((-delta_after))
    if [ "$delta_before" -gt "$delta_after" ]; then echo "$delta_before"; else echo "$delta_after"; fi
}
