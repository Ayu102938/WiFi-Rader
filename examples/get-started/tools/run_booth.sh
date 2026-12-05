#!/usr/bin/env bash
# Start the zone display and keep it running for the day.
#
# The CSI reader exits when the receiver's serial link hiccups ("device
# reports readiness to read but returned no data"), which would leave the
# booth showing a frozen last value.  This wrapper restarts it instead, so
# the operator only has to look at the screen.
#
#   ./run_booth.sh                 # :8000, /dev/ttyACM0, 3.0 sigma
#   PORT=8080 THRESHOLD=4 ../run_booth.sh
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
PORT=${PORT:-8000}
SERIAL=${SERIAL:-/dev/ttyACM0}
THRESHOLD=${THRESHOLD:-3.0}
# 例: LINK_THRESHOLD="00:01=6" ./run_booth.sh  （ざわつくリンクだけ厳しくする）
LINK_THRESHOLD=${LINK_THRESHOLD:-}

echo "[booth] 画面: http://<この PC の IP>:$PORT/zone.html?labels=左,中央,右"
echo "[booth] シリアル: $SERIAL  しきい値: ${THRESHOLD}σ"

while true; do
    uv run --with numpy --with pyserial python "$HERE/csi_web_server.py" \
        -p "$SERIAL" --http-port "$PORT" --host 0.0.0.0 \
        --zone-threshold "$THRESHOLD" \
        ${LINK_THRESHOLD:+--zone-threshold-link "$LINK_THRESHOLD"}
    status=$?
    echo "[booth] 終了コード $status — 3 秒後に再起動します"
    sleep 3
done
