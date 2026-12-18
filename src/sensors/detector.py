"""
Permission-bit covert channel detector
"""

from collections import defaultdict


class PermissionChannelDetector:
    def __init__(self, window_seconds=10, freq_threshold=5):
        self.window = window_seconds
        self.threshold = freq_threshold
        self.history = defaultdict(list)  # path -> [(ts, mode, pid), ...]

    def ingest(self, path, mode, pid, ts):
        self.history[path].append((ts, mode, pid))
        cutoff = ts - self.window
        self.history[path] = [e for e in self.history[path] if e[0] >= cutoff]

        events = self.history[path]
        if len(events) < self.threshold:
            return None

        freq_flag = len(events) >= self.threshold

        exec_bit_changes = sum(
            1 for i in range(1, len(events))
            if (int(events[i][1], 8) & 0o111) != (int(events[i - 1][1], 8) & 0o111)
        )
        distinct_pids = len({e[2] for e in events})

        if freq_flag and exec_bit_changes >= self.threshold // 2:
            return {
                "path": path,
                "event_count": len(events),
                "exec_bit_oscillations": exec_bit_changes,
                "distinct_pids": distinct_pids,
                "window": self.window,
                "raw_events": events,
            }
        return None
