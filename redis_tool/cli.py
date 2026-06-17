import argparse
import sys
from datetime import datetime
from redis_tool.checks import check_prerequisites
from redis_tool.runner import run_playbook
from redis_tool.logger import log_action

def main():
    parser = argparse.ArgumentParser(description="Redis Cluster Lifecycle Tool")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # provision
    prov_parser = subparsers.add_parser("provision", help="Provision Redis cluster")
    prov_parser.add_argument("--version", required=True, help="Redis version (e.g. 7.0.15)")
    prov_parser.add_argument("--masters", type=int, required=True, help="Number of masters")
    prov_parser.add_argument("--replicas-per-master", type=int, required=True, help="Replicas per master")

    # data
    data_parser = subparsers.add_parser("data", help="Data operations")
    data_sub = data_parser.add_subparsers(dest="subcommand", required=True)
    
    seed_parser = data_sub.add_parser("seed", help="Seed data")
    seed_parser.add_argument("--keys", type=int, required=True, help="Number of keys")
    
    verify_data_parser = data_sub.add_parser("verify", help="Verify data")

    # status
    subparsers.add_parser("status", help="Show cluster status")

    # upgrade
    upg_parser = subparsers.add_parser("upgrade", help="Upgrade Redis cluster")
    upg_parser.add_argument("--target-version", required=True, help="Target Redis version")
    upg_parser.add_argument("--strategy", required=True, choices=["rolling"], help="Upgrade strategy")

    # verify
    ver_parser = subparsers.add_parser("verify", help="Verify cluster health")
    ver_parser.add_argument("--full", action="store_true", required=True, help="Full verification")

    args = parser.parse_args()

    # Pre-flight check (runs first, every command)
    runtime = check_prerequisites()
    
    start_time = datetime.now()
    success = False

    # Dispatch logic
    if args.command == "provision":
        success = run_playbook("provision.yml", extra_vars={"redis_version": args.version})
    elif args.command == "data" and args.subcommand == "seed":
        success = run_playbook("seed.yml", extra_vars={"num_keys": args.keys})
    elif args.command == "data" and args.subcommand == "verify":
        success = run_playbook("verify.yml")
    elif args.command == "status":
        success = run_playbook("status.yml")
    elif args.command == "verify" and args.full:
        success = run_playbook("full_verify.yml")
    elif args.command == "upgrade":
        # 1. Pre-flight verify
        if not run_playbook("verify.yml"):
            print("Pre-flight data verify failed. Aborting upgrade.")
            sys.exit(1)
        
        # 2. Run upgrade playbook
        success = run_playbook("upgrade.yml", extra_vars={"target_version": args.target_version})
        if not success:
            sys.exit(1)
            
        # 3. Post-flight verify & status
        if run_playbook("verify.yml") and run_playbook("status.yml"):
            print(f"UPGRADE COMPLETE — all nodes on v{args.target_version}, data integrity verified")
        else:
            success = False
    else:
        print(f"Command '{args.command}' is parsed correctly, but not fully implemented yet.")
        success = True

    # Log action
    end_time = datetime.now()
    if args.command == "provision":
        log_action(
            command="provision",
            node="cluster",
            start_time=start_time,
            end_time=end_time,
            actions=["install", "configure", "start", "form_cluster"],
            status="success" if success else "failed",
            duration=(end_time - start_time).total_seconds()
        )
    elif args.command == "data" and args.subcommand == "seed":
        log_action(
            command="data_seed",
            node="cluster",
            start_time=start_time,
            end_time=end_time,
            actions=["generate_keys", "insert_keys"],
            status="success" if success else "failed",
            duration=(end_time - start_time).total_seconds()
        )
    elif args.command == "data" and args.subcommand == "verify":
        log_action(
            command="data_verify",
            node="cluster",
            start_time=start_time,
            end_time=end_time,
            actions=["read_keys", "compare_values"],
            status="success" if success else "failed",
            duration=(end_time - start_time).total_seconds()
        )
    elif args.command == "status":
        log_action(
            command="status",
            node="cluster",
            start_time=start_time,
            end_time=end_time,
            actions=["fetch_nodes", "fetch_info"],
            status="success" if success else "failed",
            duration=(end_time - start_time).total_seconds()
        )
    elif args.command == "upgrade":
        log_action(
            command="upgrade",
            node="cluster",
            start_time=start_time,
            end_time=end_time,
            actions=["pre_verify", "upgrade_replicas", "upgrade_masters", "post_verify"],
            status="success" if success else "failed",
            duration=(end_time - start_time).total_seconds()
        )
    elif args.command == "verify" and args.full:
        log_action(
            command="verify_full",
            node="cluster",
            start_time=start_time,
            end_time=end_time,
            actions=["data", "version", "topology", "cluster_state", "replication"],
            status="success" if success else "failed",
            duration=(end_time - start_time).total_seconds()
        )

    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
