#!/usr/bin/env bash
# SWE-bench Verified docker harness on an x86 host (Apple Silicon cannot: the
# prebuilt images are amd64-only, "no matching manifest for linux/arm64/v8").
# Usage on a fresh ubuntu-dind pod:
#   curl -sL https://raw.githubusercontent.com/staccDOTsol/openzoo-bench/master/run_on_x86_pod.sh | bash
set -x
mkdir -p /workspace && exec > /workspace/report.txt 2>&1
uname -m
(dockerd > /var/log/dockerd.log 2>&1 &) ; sleep 25
docker info 2>&1 | head -12 ; echo "docker_exit=$?"
apt-get update -qq >/dev/null 2>&1
apt-get install -y -qq python3-pip git >/dev/null 2>&1
pip install -q --break-system-packages swebench datasets 2>&1 | tail -2
cd /workspace && rm -rf b && git clone -q https://github.com/staccDOTsol/openzoo-bench.git b && cd b
for p in swebench_predictions_bound_x-ai_grok-4.6.jsonl swebench_predictions_x-ai_grok-4.6.jsonl \
         swebench_predictions_bound_auto.jsonl swebench_predictions_auto.jsonl; do
  [ -f "$p" ] || continue
  echo "--- $p ---"
  python3 -m swebench.harness.run_evaluation --dataset_name SWE-bench/SWE-bench_Verified \
    --predictions_path "$p" --max_workers 4 --run_id "rp_$(basename "$p" .jsonl | tr . _)" 2>&1 | tail -18
done
echo ALL_DONE
