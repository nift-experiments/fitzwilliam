#!/bin/bash
set -e
export NIFT_BIN=/opt/campaign/tools/nift
cd /root/repos/fitzwilliam
echo "=== faithful prepare $(date -u +%FT%TZ) ==="
/usr/bin/time -f 'FAITHFUL_PREPARE %e RSS %M' python3 scripts/prepare.py --force > /root/out/base-faithful-prepare.log 2>&1
tail -5 /root/out/base-faithful-prepare.log
echo "=== faithful build $(date -u +%FT%TZ) ==="
/usr/bin/time -f 'FAITHFUL_BUILD %e RSS %M' python3 scripts/build.py --cold --skip-prepare > /root/out/base-faithful-build.log 2>&1
tail -12 /root/out/base-faithful-build.log
cd /root/repos/fitzwilliam-agent
echo "=== agent prepare $(date -u +%FT%TZ) ==="
/usr/bin/time -f 'AGENT_PREPARE %e RSS %M' python3 scripts/prepare.py --force > /root/out/base-agent-prepare.log 2>&1
tail -5 /root/out/base-agent-prepare.log
echo "=== agent build $(date -u +%FT%TZ) ==="
/usr/bin/time -f 'AGENT_BUILD %e RSS %M' python3 scripts/build.py --cold --skip-prepare > /root/out/base-agent-build.log 2>&1
tail -12 /root/out/base-agent-build.log
echo ALL_BASELINES_DONE
