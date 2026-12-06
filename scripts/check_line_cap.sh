#!/usr/bin/env bash
# Fail if any source file exceeds the line cap.
cd "$(dirname "$0")/.." || exit 1
cap=500
bad=0
while IFS= read -r f; do
  n=$(wc -l < "$f")
  if [ "$n" -gt "$cap" ]; then echo "$f: $n lines (cap $cap)"; bad=1; fi
done < <(find src web/src -type f \( -name '*.py' -o -name '*.ts' -o -name '*.tsx' \) \
  -not -path '*/node_modules/*' -not -path '*/dist/*' -not -name '*.generated.*' -not -name '*_pb2*.py' 2>/dev/null \
  | grep -E '^(src/.*\.py|web/src/.*\.tsx?)$')
exit $bad
