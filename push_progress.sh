#!/bin/bash
# push_progress.sh — 每 8 秒把 /tmp/drive_log.txt 推到仓库 progress.txt
API="https://api.github.com/repos/earthcamel/redroid-arm-probe/contents/progress.txt"
while true; do
  if [ -f /tmp/drive_log.txt ]; then
    B64=$(base64 -w0 /tmp/drive_log.txt)
    SHA=$(curl -s -H "Authorization: token $GH_TOKEN" "$API" 2>/dev/null | python3 -c "import sys,json;print(json.load(sys.stdin).get('sha',''))" 2>/dev/null)
    if [ -n "$SHA" ]; then
      printf '{"message":"progress","content":"%s","sha":"%s"}' "$B64" "$SHA" > /tmp/pb.json
      curl -s -X PUT -H "Authorization: token $GH_TOKEN" -H "Content-Type: application/json" --data @/tmp/pb.json "$API" >/dev/null
    fi
  fi
  sleep 8
done
