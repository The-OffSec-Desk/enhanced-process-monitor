"""UI-independent bpftrace sensor worker core."""

import json
import subprocess
import threading
from typing import Callable, Optional

from sensors.detector import PermissionChannelDetector

try:
    from agent.agent_client import classify_cluster
except ImportError:
    classify_cluster = None


AGENT_AVAILABLE = classify_cluster is not None


class SensorCore:
    def __init__(
        self,
        bpftrace_script="sensors/sensor.bt",
        raw_event_callback: Optional[Callable[[dict], None]] = None,
        cluster_flagged_callback: Optional[Callable[[dict], None]] = None,
        classifier=classify_cluster,
    ):
        self.script = bpftrace_script
        self.detector = PermissionChannelDetector()
        self.stop_event = threading.Event()
        self.raw_event_callback = raw_event_callback or (lambda event: None)
        self.cluster_flagged_callback = cluster_flagged_callback or (lambda cluster: None)
        self.classifier = classifier

    def run(self):
        proc = subprocess.Popen(
            ["sudo", "bpftrace", self.script],
            stdout=subprocess.PIPE,
            text=True,
        )
        for line in proc.stdout:
            if self.stop_event.is_set():
                break
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue

            self.raw_event_callback(event)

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
                    if self.classifier is not None:
                        tier = self.classifier(result)
                        print(f"[DEBUG] tier: {tier}")
                        result["tier"] = tier
                    self.cluster_flagged_callback(result)

    def stop(self):
        self.stop_event.set()
