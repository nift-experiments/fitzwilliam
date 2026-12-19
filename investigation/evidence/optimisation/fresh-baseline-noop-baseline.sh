#!/bin/bash
set -u
run() { local label="$1"; local bin="$2"; local dir="$3"; local cmd="$4"; cd "$dir"; /usr/bin/time -f "$label %e %M" $bin $cmd >/tmp/noop.out 2>/tmp/noop.err; tail -1 /tmp/noop.out; tail -1 /tmp/noop.err; }
for proj in "artic /root/repos/artic" "fitzwilliam /root/repos/fitzwilliam" "fitzwilliam-agent /root/repos/fitzwilliam-agent"; do set -- $proj; name=$1; dir=$2;
  export ARTIC_DATA_DIR=/root/repos/artic/.data
  run "${name}_v416_noop_warm" /opt/campaign/tools/nift "$dir" "build"
  run "${name}_v416_noop" /opt/campaign/tools/nift "$dir" "build"
  run "${name}_v416_status" /opt/campaign/tools/nift "$dir" "status"
  run "${name}_dirfd_noop_warm" /tmp/nift-dirfd "$dir" "build"
  run "${name}_dirfd_noop" /tmp/nift-dirfd "$dir" "build"
  run "${name}_dirfd_status" /tmp/nift-dirfd "$dir" "status"
done
