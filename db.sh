#!/usr/bin/env bash
set -e

DB_PATH="data/trading.db"

if [ ! -f "$DB_PATH" ]; then
  echo "DB not found at $DB_PATH"
  exit 1
fi

echo "=== DB: $DB_PATH ==="

echo
echo "== Tables =="
sqlite3 "$DB_PATH" ".tables"

echo
echo "== Row counts per market table =="
for t in crypto_data forex_data stocks_data; do
  echo -n "$t: "
  sqlite3 "$DB_PATH" "SELECT COUNT(*) FROM $t;" 2>/dev/null || echo "N/A"
done

echo
echo "== Latest 5 crypto candles per symbol =="
sqlite3 "$DB_PATH" "
SELECT symbol, timestamp, open, high, low, close, volume
FROM crypto_data
ORDER BY timestamp DESC, symbol
LIMIT 20;
"

echo
echo "== Latest 5 forex candles per pair =="
sqlite3 "$DB_PATH" "
SELECT symbol, timestamp, open, high, low, close, volume
FROM forex_data
ORDER BY timestamp DESC, symbol
LIMIT 20;
"

echo
echo "== Latest 5 stocks candles per ticker =="
sqlite3 "$DB_PATH" "
SELECT symbol, timestamp, open, high, low, close, volume
FROM stocks_data
ORDER BY timestamp DESC, symbol
LIMIT 20;
"