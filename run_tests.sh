#!/usr/bin/env bash
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

mkdir -p output

echo "Bringing up infrastructure..."
cd infra
docker compose up -d || docker-compose up -d || podman-compose up -d
cd ..

echo "Waiting for SSH to be ready..."
sleep 10

echo "1. Provisioning..."
./redis-tool provision --version 7.0.15 --masters 3 --replicas-per-master 1 > output/provision_output.txt 2>&1
echo "Provisioning complete."

echo "2. Seeding Data..."
./redis-tool data seed --keys 1000 > output/data_seed_output.txt 2>&1
echo "Seeding complete."

echo "3. Verifying Data Baseline..."
./redis-tool data verify > output/verify_output.txt 2>&1
echo "Verification complete."

echo "4. Checking Status..."
./redis-tool status > output/status_output.txt 2>&1
echo "Status check complete."

echo "5. Performing Rolling Upgrade..."
./redis-tool upgrade --target-version 7.2.6 --strategy rolling > output/upgrade_output.txt 2>&1
echo "Upgrade complete."

echo "6. Performing Full Verification..."
./redis-tool verify --full > output/full_verify_output.txt 2>&1
echo "Full verification complete."

echo "All tests executed and outputs captured in output/ directory."
