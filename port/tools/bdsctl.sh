#!/bin/bash
# usage: bdsctl.sh restart <world>
pkill -f bedrock_server; pkill -f "sleep 100000"; sleep 1
cd /tmp/bds && sed -i "s/^level-name=.*/level-name=$1/" server.properties
rm -f /tmp/bds_in; mkfifo /tmp/bds_in
(set -m; sleep 100000 > /tmp/bds_in &)
(set -m; LD_LIBRARY_PATH=. ./bedrock_server < /tmp/bds_in > /tmp/bds.log 2>&1 &)
for i in $(seq 60); do grep -q "Server started" /tmp/bds.log 2>/dev/null && break; sleep 1; done
grep -E "WARN|ERROR|\[T\]|stephen" /tmp/bds.log | head -40
