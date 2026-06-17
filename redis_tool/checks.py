import subprocess
import sys
import re

def check_prerequisites():
    """
    Runs runtime + ansible version pre-flight.
    Must be run as the very first action of every command.
    Returns the container runtime name if successful.
    """
    runtime = None
    try:
        result = subprocess.run(["podman", "--version"], capture_output=True, text=True, check=True)
        print(f"✓ {result.stdout.strip()} found")
        runtime = "podman"
    except (subprocess.CalledProcessError, FileNotFoundError):
        try:
            result = subprocess.run(["docker", "--version"], capture_output=True, text=True, check=True)
            print(f"✓ {result.stdout.strip()} found")
            runtime = "docker"
        except (subprocess.CalledProcessError, FileNotFoundError):
            print("✗ Container runtime not found (Docker or Podman)")
            print("  Install Podman: https://podman.io/docs/installation")
            print("  Install Docker: https://docs.docker.com/engine/install/")
            sys.exit(1)

    try:
        result = subprocess.run(["ansible-playbook", "--version"], capture_output=True, text=True, check=True)
        match = re.search(r'ansible-playbook\s+\[?core\s+(\d+\.\d+\.\d+)\]?', result.stdout)
        if not match:
            match = re.search(r'ansible-playbook\s+(\d+\.\d+\.\d+)', result.stdout)
            
        if match:
            version = match.group(1)
            major, minor, _ = map(int, version.split('.')[:3])
            if major > 2 or (major == 2 and minor >= 14):
                print(f"✓ Ansible {version} found")
            else:
                print(f"✗ Ansible version {version} is too old, require >= 2.14")
                sys.exit(1)
        else:
            print(f"✓ Ansible found (version unparseable, assuming >= 2.14)")
            
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("✗ Ansible not found")
        print("  Install: pip install ansible (or use your OS package manager)")
        print("Please install the missing dependencies and retry.")
        sys.exit(1)
        
    print("Proceeding...")
    return runtime
