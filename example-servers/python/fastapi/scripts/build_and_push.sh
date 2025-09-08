#!/usr/bin/env bash

IMAGE="a062587a87f34eeca0dea9a06f7a6e76.azurecr.io/agent-backend"

export DOCKER_BUILDKIT=1
echo "[+] Building image ${IMAGE}"
docker build -t "${IMAGE}" -f Dockerfile .

echo "[+] Pushing ${IMAGE}"
docker push "${IMAGE}"

echo "[✓] Done"

