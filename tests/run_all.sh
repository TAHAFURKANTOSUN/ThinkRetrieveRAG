#!/usr/bin/env bash
#
# Tum Python test takimlarini calistirir (dis servis gerekmez).
#
# test_verifier sahte GLM servisini istiyor; ayakta degilse bu
# betik :9100'de baslatir ve sonunda kapatir.
#
# Calistir (repo kokunden):
#   bash tests/run_all.sh

set -u

cd "$(dirname "$0")/.."

PY="${PYTHON:-python3}"
MOCK_PORT="${MOCK_GLM_PORT:-9100}"
MOCK_PID=""

if ! curl -s "http://127.0.0.1:${MOCK_PORT}/health" >/dev/null 2>&1; then
    "$PY" -m uvicorn tests.mock_glm:app --port "$MOCK_PORT" \
        --timeout-graceful-shutdown 1 \
        >/dev/null 2>&1 &
    MOCK_PID=$!
    trap '[ -n "$MOCK_PID" ] && kill "$MOCK_PID" 2>/dev/null' EXIT

    for _ in $(seq 1 30); do
        curl -s "http://127.0.0.1:${MOCK_PORT}/health" >/dev/null 2>&1 && break
        sleep 0.5
    done
fi

TAKIMLAR=(
    test_chunking
    test_hybrid
    test_bench_metrics
    test_clients
    test_documents
    test_qa_memory
    test_qa_bank
    test_verifier
    test_thinkretrieve
)

KALAN=0

for t in "${TAKIMLAR[@]}"; do
    cikti=$("$PY" -m "tests.$t" 2>&1)
    kod=$?
    ozet=$(printf '%s\n' "$cikti" | grep -E "^GECEN:" | tail -1)

    if [ "$kod" -eq 0 ]; then
        printf '  [OK]   %-22s %s\n' "$t" "$ozet"
    else
        KALAN=$((KALAN + 1))
        printf '  [FAIL] %-22s %s\n' "$t" "${ozet:-cikis kodu $kod}"
        printf '%s\n' "$cikti" | grep -E "\[FAIL\]|Traceback|Error" | head -20
    fi
done

echo
if [ "$KALAN" -eq 0 ]; then
    echo "Tum takimlar gecti."
else
    echo "$KALAN takim basarisiz."
fi

exit "$KALAN"
