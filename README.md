# Redis Cluster Lifecycle Tool

A highly robust, agent-optimized CLI to orchestrate a 6-node Redis Cluster (3 masters, 3 replicas) using Ansible without downtime. 

## 🚀 How to Start the Infrastructure

The infrastructure simulates a real 6-node bare-metal/VM environment by running 6 Ubuntu 22.04 containers reachable **only** via SSH.

1. **Bootstrap SSH Keys:**
   ```bash
   cd infra/
   ./bootstrap-ssh.sh
   ```
   *This generates a local RSA keypair that will be mounted into the containers as `authorized_keys`.*

2. **Bring up the Nodes:**
   If you have Docker:
   ```bash
   docker compose up -d
   ```
   If you have Podman:
   ```bash
   podman-compose up -d
   ```

## 🛠️ How to Use `redis-tool`

The `redis-tool` wrapper must be run from the root of the submission. It automatically performs pre-flight checks (verifying Podman/Docker and Ansible versions) before executing any command.

### 1. Provision the Cluster
Installs Redis from source on all 6 nodes and forms the cluster with 3 masters and 3 replicas.
```bash
./redis-tool provision --version 7.0.15 --masters 3 --replicas-per-master 1
```

### 2. Seed Data
Deterministically inserts N keys (`key:0001` → `SHA256(key:0001)`) and displays the distribution across masters.
```bash
./redis-tool data seed --keys 1000
```

### 3. Verify Data
Recalculates the expected SHA256 hashes and verifies every key in the cluster, handling cross-slot redirects seamlessly.
```bash
./redis-tool data verify
```

### 4. Check Cluster Status
Displays a complete topology summary, version consistency, memory usage, and key distribution.
```bash
./redis-tool status
```

### 5. Rolling Upgrade (Zero Downtime)
Safely upgrades the cluster to a target version without dropping any connections.
```bash
./redis-tool upgrade --target-version 7.2.6 --strategy rolling
```

### 6. Full Verification
Runs all 5 critical health assertions (Data Integrity, Version Consistency, Topology Health, Cluster State, and Replication Health).
```bash
./redis-tool verify --full
```

## 🔄 Rolling Upgrade Strategy

**Goal:** Zero client-visible downtime.
**Algorithm Implemented:**
1. **Pre-flight Integrity Check:** We automatically invoke `data verify` to ensure we don't start an upgrade on a corrupted cluster.
2. **Replica Upgrades First:** We loop over all replicas (`serial: 1`). For each, we stop Redis, compile the new version, restart, and crucially wait until `master_link_status:up` is confirmed and `cluster_state:ok` before moving to the next replica.
3. **Master Demotion & Upgrade:** We loop over all masters (`serial: 1`). Upgrading an active master drops connections. Instead, we dynamically identify the master's replica and issue a `CLUSTER FAILOVER` command. The master gracefully demotes itself to a replica role. Once demoted, we safely upgrade it using the exact same logic as step 2.
4. **Post-flight Checks:** We run `verify --full` to guarantee zero data loss and version consistency.

**Why?** This strategy prevents split-brain scenarios, ensures quorum is never lost, and strictly avoids dropping active client connections by only ever restarting replica processes.

## ⚖️ Assumptions & Trade-Offs

- **Source Builds:** The tool compiles Redis from source rather than relying on `apt` packages. *Trade-off:* Compilation takes longer (roughly ~20s per node), but it guarantees we can install *any* exact version the user requests (e.g., `7.0.15`) which package managers often lack.
- **Root SSH:** Containers are accessed via `root`. In a strict production environment, we would use a non-root user with `sudo` privileges. This was done to minimize container image complexity while strictly satisfying the "only SSH" requirement.
- **Bash over Native Ansible Modules:** For highly complex dynamic queries (like parsing `cluster nodes` or building the deterministic seed keys pipeline), we use Ansible's `shell` module to execute robust bash scripts on `redis[0]`. This drastically improves performance compared to native Ansible loops with `redis-cli`, reducing data seeding time from minutes to milliseconds.

## ⚠️ Known Limitations

- **Container Restarts:** If a container completely restarts, the Redis process will not auto-start because these containers run `sshd` as PID 1 (no `systemd`). A reprovision run is required to ensure Redis restarts.
- **Missing S3 Auto-Rollback:** If an upgrade fails halfway, the cluster safely halts in a mixed-version state. S3 auto-rollback is not implemented; manual intervention would be required to downgrade the upgraded nodes.
