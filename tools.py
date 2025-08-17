# tools.py
import os
import subprocess
from typing import Dict, Any
from git import Repo

def read_file(path: str) -> Dict[str, Any]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return {"ok": True, "content": f.read()}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def search_codebase(term: str, root: str = ".") -> Dict[str, Any]:
    matches = []
    for dirpath, _, files in os.walk(root):
        for file in files:
            path = os.path.join(dirpath, file)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    for i, line in enumerate(f, 1):
                        if term in line:
                            matches.append(f"{path}:{i}: {line.strip()}")
            except Exception:
                continue
    return {"ok": True, "matches": matches}

def git_status() -> Dict[str, Any]:
    try:
        repo = Repo(".")
        return {"ok": True, "status": repo.git.status()}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def run_tests(cmd: str = "pytest") -> Dict[str, Any]:
    try:
        proc = subprocess.run(cmd.split(), capture_output=True, text=True)
        return {"ok": proc.returncode == 0, "stdout": proc.stdout, "stderr": proc.stderr}
    except Exception as e:
        return {"ok": False, "error": str(e)}

IMPLEMENTATIONS = {
    "read_file": read_file,
    "search_codebase": search_codebase,
    "git_status": git_status,
    "run_tests": run_tests,
}
