"""UI-independent process tree collection and parent/child construction."""

import psutil


def collect_process_tree(search_text=""):
    processes = {}

    for proc in psutil.process_iter(
        [
            "pid",
            "ppid",
            "name",
            "cpu_percent",
            "memory_percent",
            "status",
            "username",
        ]
    ):
        try:
            info = proc.info
            pid = info["pid"]

            if (
                search_text
                and search_text not in str(pid)
                and search_text not in info["name"].lower()
            ):
                continue

            processes[pid] = {
                "pid": pid,
                "ppid": info["ppid"],
                "name": info["name"],
                "cpu": info.get("cpu_percent", 0.0),
                "mem": info.get("memory_percent", 0.0),
                "status": info.get("status", "unknown"),
                "user": info.get("username", "N/A")[:15],
                "children": [],
            }
        except (psutil.NoSuchProcess, psutil.AccessDenied, KeyError):
            continue

    roots = []
    for pid, data in processes.items():
        ppid = data["ppid"]
        if ppid in processes:
            processes[ppid]["children"].append(data)
        else:
            roots.append(data)

    return roots
