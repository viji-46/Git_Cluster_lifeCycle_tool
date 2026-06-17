import json
import os
from datetime import datetime

def log_action(command, node, start_time, end_time, actions, status, duration):
    """
    Writes a structured log entry to logs/ as specified in §9.
    """
    log_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "logs"))
    os.makedirs(log_dir, exist_ok=True)
    
    log_entry = {
        "command": command,
        "node": node,
        "timestamps": {"start": start_time.isoformat(), "end": end_time.isoformat()},
        "actions": actions,
        "status": status,
        "duration": duration
    }
    
    log_file = os.path.join(log_dir, f"{command}_{start_time.strftime('%Y%m%d_%H%M%S')}.json")
    with open(log_file, "a") as f:
        json.dump(log_entry, f)
        f.write("\n")
