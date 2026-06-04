#!/usr/bin/env bash

# Environment / Ollama connection
# Use this before running FastAPI from WSL when Ollama runs on Windows.

set -e

# Option 1: auto-detect Windows host IP from WSL
WINDOWS_HOST_IP="${WINDOWS_HOST_IP:-$(ip route | awk '/default/ {print $3; exit}')}"

# Option 2: hard-code manually if auto-detect is wrong
# WINDOWS_HOST_IP="172.24.192.1"

export OLLAMA_BASE_URL="http://${WINDOWS_HOST_IP}:11434/v1"

# Remove proxy variables so local Ollama/vLLM traffic is not routed through proxy
unset HTTP_PROXY
unset HTTPS_PROXY
unset http_proxy
unset https_proxy
unset ALL_PROXY
unset all_proxy

export NO_PROXY="localhost,127.0.0.1,::1,${WINDOWS_HOST_IP}"
export no_proxy="localhost,127.0.0.1,::1,${WINDOWS_HOST_IP}"

echo "Windows host IP: ${WINDOWS_HOST_IP}"
echo "Using OpenAI-compatible endpoint: ${OLLAMA_BASE_URL}"
echo "NO_PROXY=${NO_PROXY}"

echo "Testing Ollama connection..."
curl -s "http://${WINDOWS_HOST_IP}:11434/api/tags" > /dev/null

echo "Ollama connection OK."

