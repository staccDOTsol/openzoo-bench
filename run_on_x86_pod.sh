#!/usr/bin/env bash
# SWE-bench Verified docker harness on an x86 host (Apple Silicon cannot: the
# prebuilt images are amd64-only, "no matching manifest for linux/arm64/v8").
# Usage on a fresh ubuntu-dind pod:
#   curl -sL https://raw.githubusercontent.com/staccDOTsol/openzoo-bench/master/run_on_x86_pod.sh | bash
set -x
mkdir -p /workspace && exec > /workspace/report.txt 2>&1
uname -m
(dockerd > /var/log/dockerd.log 2>&1 &) ; sleep 25
if docker info > /tmp/di 2>&1; then echo "DOCKER: OK"; head -6 /tmp/di; else echo "DOCKER: UNAVAILABLE"; head -8 /tmp/di; fi
# NO PIPES, NO BACKGROUNDING on installs: piping to tail inside a backgrounded
# script makes pip touch the terminal and take SIGTSTP — it shows as
# "[2]+ Stopped pip install" and every later step then fails with
# "No module named 'swebench'", which reads like a missing dependency and is
# actually a stopped job. Redirect stdin from /dev/null and let it run.
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq < /dev/null > /dev/null 2>&1
apt-get install -y -qq python3-pip git < /dev/null > /dev/null 2>&1
pip install --break-system-packages -q swebench datasets < /dev/null
python3 -c "import swebench, sys; print('swebench', swebench.__version__ if hasattr(swebench,\'__version__\') else 'ok')" || { echo "SWEBENCH INSTALL FAILED"; exit 1; }
cd /workspace && rm -rf b && git clone -q https://github.com/staccDOTsol/openzoo-bench.git b && cd b
for p in swebench_predictions_bound_x-ai_grok-4.6.jsonl swebench_predictions_x-ai_grok-4.6.jsonl \
         swebench_predictions_bound_auto.jsonl swebench_predictions_auto.jsonl; do
  [ -f "$p" ] || continue
  echo "--- $p ---"
  python3 -m swebench.harness.run_evaluation --dataset_name SWE-bench/SWE-bench_Verified \
    --predictions_path "$p" --max_workers 4 --run_id "rp_$(basename "$p" .jsonl | tr . _)" 2>&1 | tail -18
done
echo ALL_DONE
