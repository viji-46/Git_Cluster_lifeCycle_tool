#!/usr/bin/env bash
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KEY_PATH="${DIR}/id_rsa"

if [ ! -f "$KEY_PATH" ]; then
    echo "Generating SSH key pair at $KEY_PATH..."
    ssh-keygen -t rsa -b 4096 -N "" -f "$KEY_PATH"
else
    echo "SSH key pair already exists at $KEY_PATH."
fi

# Ensure correct permissions
chmod 600 "$KEY_PATH"
chmod 644 "${KEY_PATH}.pub"

echo "SSH bootstrap complete. You can now start the containers with 'docker compose up -d' or 'podman-compose up -d' from the infra directory."
