#!/usr/bin/env bash
# WSL2 Ubuntu (x86_64) 에서 저장소 루트 기준: bash npu/run_wsl.sh
set -euo pipefail
cd "$(dirname "$0")/.."

[ "$(uname -m)" = "x86_64" ] || { echo "[FAIL] DX-COM 은 x86_64 만 지원합니다 (현재 $(uname -m))."; exit 1; }
ram_gb=$(awk '/MemTotal/ {printf "%d", $2/1024/1024}' /proc/meminfo)
if [ "$ram_gb" -lt 15 ]; then
  echo "[WARN] WSL 메모리가 ${ram_gb}GB 입니다. DX-COM 요구치는 16GB 이상입니다."
  echo "[WARN] 윈도우의 %UserProfile%\\.wslconfig 에 [wsl2] / memory=20GB 를 넣고 'wsl --shutdown' 하세요."
fi

sudo apt-get update
sudo apt-get install -y --no-install-recommends python3-venv python3-pip libgl1 libglib2.0-0 make

# 내보내기와 컴파일은 의존성이 섞이지 않게 가상환경을 나눈다.
python3 -m venv .venv-npu-export
.venv-npu-export/bin/pip install -q --upgrade pip
.venv-npu-export/bin/pip install -q torch==2.10.0 --index-url https://download.pytorch.org/whl/cpu
.venv-npu-export/bin/pip install -q transformers==5.2.0 onnx onnxruntime numpy
.venv-npu-export/bin/python npu/export_onnx.py

python3 -m venv .venv-dxcom
.venv-dxcom/bin/pip install -q --upgrade pip
.venv-dxcom/bin/pip install -q dx-com
mkdir -p npu/build
.venv-dxcom/bin/pip freeze > npu/build/dxcom_freeze.txt
.venv-dxcom/bin/python npu/compile_dxnn.py 2>&1 | tee npu/build/compile_output.txt
