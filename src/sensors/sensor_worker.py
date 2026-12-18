"""
Background worker that runs the eBPF sensor, feeds the detector,
and requests agent tiering for flagged clusters.
"""

import json
import subprocess

from PyQt6.QtCore import QThread, pyqtSignal

from sensors.detector import PermissionChannelDetector
from agent.agent_client import classify_cluster


class SensorWorker(QThread):
    """Runs bpftrace + detector in the background, emits Qt signals to the UI"""

    raw_event = pyqtSignal(dict)        # every chmod/exec event, for a live feed
    cluster_flagged = pyqtSignal(dict)  # only clusters that passed the pre-filter + agent tier

    def __init__(self, bpftrace_script="sensors/sensor.bt"):
        super().__init__()
        self.script = bpftrace_script
        self.detector = PermissionChannelDetector()
        self._running = True

    def run(self):
        proc = subprocess.Popen(
            ["sudo", "bpftrace", self.script],
            stdout=subprocess.PIPE,
            text=True,
        )
        for line in proc.stdout:
            if not self._running:
                break
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue

            self.raw_event.emit(event)

            if event.get("event") == "chmod":
                print(f"[DEBUG] chmod event: {event}")
                result = self.detector.ingest(
                    path=event["comm"],
                    mode=event["mode"],
                    pid=event["pid"],
                    ts=event["ts"],
                )
                print(f"[DEBUG] detector result: {result}")
                if result:
                    tier = classify_cluster(result)
                    print(f"[DEBUG] tier: {tier}")
                    result["tier"] = tier
                    self.cluster_flagged.emit(result)

    def stop(self):
        self._running = False
        self.quit()
        self.wait()
