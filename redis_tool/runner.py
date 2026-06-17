import subprocess
import os

def run_playbook(playbook_name, extra_vars=None):
    """
    Runs an ansible playbook via subprocess.
    playbook_name should be like 'provision.yml'.
    Returns True if successful, False otherwise.
    """
    ansible_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "ansible"))
    playbook_path = os.path.join(ansible_dir, "playbooks", playbook_name)
    
    cmd = ["ansible-playbook", playbook_path]
    if extra_vars:
        for k, v in extra_vars.items():
            cmd.extend(["-e", f"{k}={v}"])
            
    try:
        subprocess.run(cmd, cwd=ansible_dir, check=True)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error: Playbook {playbook_name} failed with exit code {e.returncode}")
        return False
