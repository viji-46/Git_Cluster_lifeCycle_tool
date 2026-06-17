# Redis Cluster Lifecycle Tool — Build Spec (Agent-Optimized, Final)

## 1. Objective
Build a CLI `redis-tool` that orchestrates Ansible playbooks to manage a 6-node Redis Cluster (3 masters + 3 replicas) lifecycle: provision → seed → verify → status → zero-downtime rolling upgrade → full re-verify. The CLI never touches infrastructure directly — it only shells out to `ansible-playbook`. All business logic lives in Ansible roles/playbooks, not in CLI code. Containers simulate real servers reachable only via SSH, mirroring production Ansible usage (host = control node, containers = managed nodes).

## 2. Hard Constraints

**MUST**
- CLI only calls `ansible-playbook` via subprocess; no other infra logic in CLI code.
- Support both Docker and Podman as container runtime; if both present, prefer Podman (rootless, Apache-2.0, no licensing concerns). Detect at runtime and use the matching command set (`docker`/`docker compose` vs `podman`/`podman-compose`).
- Run a prerequisite check as the very first action of every command, before any other logic (see §6).
- Write your own Ansible playbooks and roles from scratch.
- Write a structured log per run to `logs/` (timestamps, node, action, outcome).
- Never upgrade two masters simultaneously during rolling upgrade.
- On any upgrade step failure: stop immediately, report which node and step failed, leave the cluster in its current state. Do NOT auto-rollback unless stretch goal S3 is implemented.
- Submission must run on macOS or Linux with no assumption of pre-installed tools beyond what the prerequisite check covers.

**MUST NOT**
- No manual SSH, manual `redis-cli`, or manual Docker/Podman commands during normal operation (provision/seed/verify/status/upgrade).
- No Redis baked into the container image — containers run only an SSH server; Redis is installed solely by Ansible.
- No managed Redis services of any kind: no ElastiCache, no Redis Cloud, no Kubernetes operators.
- No Ansible Galaxy roles or pre-built collections for Redis.
- No auto-installing missing prerequisites without explicit user consent (`--auto-install` flag + confirmation prompt, if implemented).

**Allowed Ansible modules:** command, shell, template, copy, apt, service, wait_for, etc.
**Data ops (seed/verify) may use:** redis-cli via Ansible, or direct TCP — implementer's choice.

## 3. Architecture
`User → redis-tool (CLI) → ansible-playbook (subprocess) → SSH → 6× Ubuntu 22.04 containers → Redis Cluster`
Host = Ansible control node. Containers = managed nodes, SSH key-based auth only (no passwords).

## 4. Infrastructure

| Node | IP |
|---|---|
| redis-node-1 | 10.10.0.11 |
| redis-node-2 | 10.10.0.12 |
| redis-node-3 | 10.10.0.13 |
| redis-node-4 | 10.10.0.14 |
| redis-node-5 | 10.10.0.15 |
| redis-node-6 | 10.10.0.16 |

- Static subnet defined in the compose file so the Ansible inventory has fixed IPs.
- Each container: Ubuntu 22.04 (or similar), SSH server, all on the same container network, SSH pubkey installed from host. No Redis in the image.

## 5. Project Structure
```
submission/
├── redis-tool
├── ansible/
│   ├── ansible.cfg
│   ├── inventory/hosts.ini
│   ├── playbooks/
│   │   ├── provision.yml
│   │   ├── seed.yml
│   │   ├── verify.yml
│   │   ├── status.yml
│   │   ├── upgrade.yml
│   │   └── full_verify.yml
│   └── roles/redis/{defaults,handlers,templates,tasks}/
├── infra/
│   ├── Containerfile      # Ubuntu + SSH (Dockerfile also accepted)
│   └── compose.yml        # docker-compose.yml or podman-compose.yml
├── logs/
├── output/
│   ├── provision_output.txt   # REQUIRED: paste of real terminal output
│   ├── data_seed_output.txt   # REQUIRED
│   ├── status_output.txt      # REQUIRED
│   ├── upgrade_output.txt     # REQUIRED
│   └── verify_output.txt      # REQUIRED
└── README.md
```

CLI package (any language; Python shown as default):
```
redis_tool/
├── cli.py       # arg parsing, dispatch
├── runner.py    # subprocess wrapper around ansible-playbook
├── logger.py    # writes structured logs to logs/
├── checks.py    # runtime + ansible version pre-flight (see §6)
└── utils.py
```

## 6. Prerequisite Check (runs first, every command, no exceptions)

Checks, in order:
1. Container runtime: Docker Engine or Podman. If both present, prefer Podman.
2. `ansible-playbook` present and version ≥ 2.14.

**Success output:**
```
✓ Podman 4.9.3 found
✓ Ansible 2.16.4 found
Proceeding...
```

**Failure output (example), exit non-zero, do not auto-install:**
```
✗ Container runtime not found (Docker or Podman)
  Install Podman: https://podman.io/docs/installation
  Install Docker: https://docs.docker.com/engine/install/
✗ Ansible not found
  Install: pip install ansible (or use your OS package manager)
Please install the missing dependencies and retry.
```

Stretch (optional): `--auto-install` flag may offer to install missing deps automatically, but only after an explicit user confirmation prompt.

## 7. CLI Commands

### 7.1 Provision
```
redis-tool provision --version 7.0.15 --masters 3 --replicas-per-master 1
```
Must, via `provision.yml`:
1. Install Redis **7.0.15** (exact version) on all 6 nodes — source build or package, implementer's choice.
2. Configure cluster mode: `cluster-enabled yes`, `cluster-config-file`, `cluster-node-timeout`, appropriate `bind`/`port`.
3. Start Redis on all nodes.
4. Form the cluster: 3 masters with hash slot ranges, 3 replicas attached.
5. Print final topology: master/replica role per node, slot ranges, connectivity status.

Idempotency (stretch S4): re-running on an already-provisioned cluster should be a no-op or config-only update with no data loss.

### 7.2 Seed
```
redis-tool data seed --keys 1000
```
Must:
1. Generate N deterministic key-value pairs (e.g. `key:0001` → SHA256(`key:0001`), or any independently-recomputable scheme).
2. Insert into the cluster (keys distribute across masters via hash slots).
3. Print: total keys inserted, distribution across masters, any failures.

### 7.3 Verify
```
redis-tool data verify
```
Must:
1. Read back all keys, recompute expected values, compare.
2. Print exactly one of:
```
PASS — 1000/1000 keys verified
```
```
FAIL — X keys missing, Y values mismatched
```
Run both before and after upgrade to prove integrity.

### 7.4 Status
```
redis-tool status
```
Must print, per node: IP, port, role, Redis version; masters show slot range + key count; replicas show which master they replicate; overall cluster state (`ok`/`fail`); memory usage per node.

Target output format:
```
Cluster State: ok

MASTERS
 10.10.0.11:6379 [master] v7.0.15 slots: 0-5460 keys: 332 mem: 2.1M
 10.10.0.12:6379 [master] v7.0.15 slots: 5461-10922 keys: 341 mem: 2.0M
 10.10.0.13:6379 [master] v7.0.15 slots: 10923-16383 keys: 327 mem: 1.9M

REPLICAS
 10.10.0.14:6379 [replica] v7.0.15 replicating: 10.10.0.11:6379 mem: 2.1M
 10.10.0.15:6379 [replica] v7.0.15 replicating: 10.10.0.12:6379 mem: 2.0M
 10.10.0.16:6379 [replica] v7.0.15 replicating: 10.10.0.13:6379 mem: 1.9M
```

### 7.5 Upgrade (core challenge — single canonical spec)
```
redis-tool upgrade --target-version 7.2.6 --strategy rolling
```
Goal: zero client-visible downtime; cluster stays `cluster_state:ok` throughout.

1. **Pre-flight**: `cluster_state:ok`, all nodes reachable, current version ≠ target version, run `data verify` for a pre-upgrade integrity baseline. Abort entirely on any failure.
2. **Upgrade replicas, one at a time**: stop Redis → install target version → start with same config → wait for rejoin + full sync → confirm `cluster_state:ok` before moving on. After each node print:
```
[2/6] Upgraded replica 10.10.0.15 — cluster: ok
```
3. **Upgrade masters, one at a time, never two concurrently**: `CLUSTER FAILOVER` on its replica (replica → new master) → wait for failover to complete → old master is now a replica → stop it → install target version → start, wait to rejoin as replica → confirm `cluster_state:ok` before next node. Print progress per node (same format as step 2).
4. **Post-upgrade**: run `data verify` (all keys still correct) and `status` (all nodes on new version). Print:
```
UPGRADE COMPLETE — all nodes on v7.2.6, data integrity verified
```

**On failure at any step:** stop immediately, print which node and which step failed, leave the cluster as-is (no auto-rollback unless S3 is implemented).

Idempotency (stretch S4): if all nodes already at target version, print a message and exit cleanly — no-op.

### 7.6 Full Verify
```
redis-tool verify --full
```
Checks, each with its own pass/fail line in the summary:
1. Data integrity (same as `data verify`)
2. Version consistency — all nodes report the same Redis version
3. Topology health — all 16384 slots covered, every master has ≥1 replica
4. Cluster state — `cluster_state:ok`
5. Replication health — every replica reports `master_link_status:up`

## 8. Redis Config Template — `roles/redis/templates/redis.conf.j2`
```
cluster-enabled yes
cluster-config-file nodes.conf
cluster-node-timeout 5000
appendonly yes
protected-mode no
bind 0.0.0.0
port 6379
```

## 9. Logging
Every CLI invocation writes a structured (JSON or structured text) entry to `logs/` including timestamps, node names, actions taken, and outcomes. Example:
```json
{
  "command": "upgrade",
  "node": "redis-node-2",
  "timestamps": {"start": "...", "end": "..."},
  "actions": ["stop", "install", "restart", "sync_wait"],
  "status": "success",
  "duration": 18
}
```

## 10. Implementation Phases
1. Infra: compose file, Containerfile, SSH bootstrap, static subnet
2. Ansible inventory
3. Redis role: install / configure / start
4. Cluster creation (provision.yml)
5. CLI skeleton: cli.py, runner.py, checks.py (prerequisite check first)
6. Seed playbook + command
7. Verify playbook + command
8. Status playbook + command
9. Upgrade playbook + command (replica loop → master failover loop → post-checks)
10. Full verify playbook + command
11. Logging
12. Capture real terminal output into `output/*.txt`
13. README

## 11. Stretch Goals (optional, priority order)
1. **S1 — Scale out**: `redis-tool scale --add-nodes 2` — add a master+replica pair, rebalance slots across all masters.
2. **S2 — Scale in**: `redis-tool scale --remove-node <node-id>` — migrate slots off a master, remove it and its replica.
3. **S3 — Rollback**: `redis-tool rollback --target-version 7.0.15` — roll back upgraded nodes after a failed upgrade.
4. **S4 — Idempotency**: `provision` on an already-provisioned cluster = no-op/config-update, no data loss; `upgrade` when already at target version = clean exit with message.
5. **S5 — Structured logging**: detailed JSON/structured log per command in `logs/` (timestamps, nodes, actions, outcomes) — formalizes §9.

## 12. README.md Must Cover
- How to bring up the container infrastructure (Docker or Podman)
- How to run each `redis-tool` command
- The rolling upgrade strategy implemented, and why
- Assumptions and trade-offs made
- Known limitations

## 13. Definition of Done
This sequence must succeed end-to-end with zero manual intervention and zero client-visible downtime during upgrade:
```
redis-tool provision --version 7.0.15 --masters 3 --replicas-per-master 1
redis-tool data seed --keys 1000
redis-tool data verify
redis-tool status
redis-tool upgrade --target-version 7.2.6 --strategy rolling
redis-tool verify --full
```
Acceptance criteria: cluster healthy (`cluster_state:ok`) throughout; all 1000 keys verify after upgrade; every node on v7.2.6; topology and replication intact (16384 slots assigned, every master has a replica, `master_link_status:up`); real terminal output captured in `output/*.txt`; README complete per §12.