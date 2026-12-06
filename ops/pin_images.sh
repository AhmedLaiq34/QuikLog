#!/usr/bin/env bash
# Print the current registry digest of each base image tag the stack pins, for the next update of
# ops/Dockerfile.api, ops/Dockerfile.web and compose.yaml. Reads public registries anonymously; changes nothing.
set -euo pipefail

digest() {  # registry token-url repository tag
  local registry="$1" auth="$2" repo="$3" tag="$4" token
  token=$(curl -fsS "$auth" | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])')
  curl -fsSI -H "Authorization: Bearer $token" \
    -H "Accept: application/vnd.oci.image.index.v1+json" \
    -H "Accept: application/vnd.docker.distribution.manifest.list.v2+json" \
    "https://$registry/v2/$repo/manifests/$tag" | tr -d '\r' | awk -v name="$repo:$tag" \
    'tolower($1) == "docker-content-digest:" { print name "@" $2 }'
}

hub() { digest registry-1.docker.io \
  "https://auth.docker.io/token?service=registry.docker.io&scope=repository:library/$1:pull" "library/$1" "$2"; }

hub python 3.12-slim-bookworm
hub node 22-bookworm-slim
hub postgres 16-bookworm
hub caddy 2.11-alpine
digest ghcr.io "https://ghcr.io/token?scope=repository:astral-sh/uv:pull" astral-sh/uv "${UV_VERSION:-0.13.13}"
