#!/usr/bin/env bash
# Start the zone display and keep it running for the day.
#
# Two failure modes end the day's display:
#   * the CSI reader exits ("device reports readiness to read but returned no
#     data") after a USB hiccup, and
#   * the reader dies while the HTTP server keeps serving, so the screen keeps
#     showing the last value as if nothing happened.
# This wrapper restarts the server in the first case and watches the packet
# counter to catch the second.
#
#   ./run_booth.sh                 # :8000, /dev/ttyACM0, 3.0 sigma
#   PORT=8080 THRESHOLD=4 ./run_booth.sh
#   LINK_THRESHOLD="00:03=5" ./run_booth.sh
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
PORT=${PORT:-8000}
SERIAL=${SERIAL:-/dev/ttyACM0}
THRESHOLD=${THRESHOLD:-3.0}
# 例: LINK_THRESHOLD="00:01=6" ./run_booth.sh  （ざわつくリンクだけ厳しくする）
LINK_THRESHOLD=${LINK_THRESHOLD:-}
# 受信が何秒止まったら再起動するか
STALL_SECONDS=${STALL_SECONDS:-20}

echo "[booth] 画面: http://<この PC の IP>:$PORT/zone.html?labels=左,中央,右"
echo "[booth] シリアル: $SERIAL  しきい値: ${THRESHOLD}σ  ${LINK_THRESHOLD:+(${LINK_THRESHOLD})}"

packet_count() {
    curl -s --max-time 3 "http://127.0.0.1:$PORT/api/state" 2>/dev/null |
        python3 -c 'import sys, json
try:
    print(json.load(sys.stdin)["counters"]["packets"])
except Exception:
    pass' 2>/dev/null
}

watch_stall() {
    local last="" stale=0 cur
    while sleep 5; do
        cur=$(packet_count)
        [ -z "$cur" ] && continue
        if [ "$cur" = "$last" ]; then stale=$((stale + 5)); else stale=0; fi
        last=$cur
        if [ "$stale" -ge "$STALL_SECONDS" ]; then
            echo "[booth] 受信が ${stale} 秒止まっています — 再起動します"
            fuser -k -TERM "$PORT/tcp" >/dev/null 2>&1
            return
        fi
    done
}

while true; do
    uv run --with numpy --with pyserial python "$HERE/csi_web_server.py" \
        -p "$SERIAL" --http-port "$PORT" --host 0.0.0.0 \
        --zone-threshold "$THRESHOLD" \
        ${LINK_THRESHOLD:+--zone-threshold-link "$LINK_THRESHOLD"} &
    server=$!
    watch_stall &
    watcher=$!
    wait "$server"
    status=$?
    kill "$watcher" 2>/dev/null
    wait "$watcher" 2>/dev/null
    echo "[booth] 終了コード $status — 3 秒後に再起動します"
    sleep 3
done
