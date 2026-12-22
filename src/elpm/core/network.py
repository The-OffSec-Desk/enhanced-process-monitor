"""UI-independent network data collection and formatting."""

import psutil


def format_network_bytes(num):
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if num < 1024:
            return f"{num:.1f} {unit}"
        num /= 1024
    return f"{num:.1f} PB"


def get_network_interfaces():
    stats = psutil.net_io_counters(pernic=True)
    rows = []

    for iface, info in stats.items():
        bytes_sent = format_network_bytes(info.bytes_sent)
        bytes_recv = format_network_bytes(info.bytes_recv)
        packets = f"{info.packets_sent}/{info.packets_recv}"
        rows.append((iface, bytes_sent, bytes_recv, packets))

    return rows


def get_network_connections():
    rows = []

    try:
        connections = psutil.net_connections(kind="inet")

        for conn in connections:
            try:
                proc_name = "N/A"
                if conn.pid:
                    try:
                        proc = psutil.Process(conn.pid)
                        proc_name = proc.name()[:20]
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass

                local_addr = (
                    f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else "N/A"
                )
                remote_addr = (
                    f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else "N/A"
                )
                rows.append(
                    (
                        str(conn.pid or 0),
                        proc_name,
                        "TCP" if conn.type == 1 else "UDP",
                        local_addr,
                        remote_addr,
                        conn.status or "N/A",
                    )
                )
            except Exception:
                continue
    except (psutil.AccessDenied, Exception):
        return []

    return rows
