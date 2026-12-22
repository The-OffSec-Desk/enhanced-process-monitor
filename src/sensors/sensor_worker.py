"""
Background worker that runs the eBPF sensor, feeds the detector,
and requests agent tiering for flagged clusters.
"""

from PyQt6.QtCore import QThread, pyqtSignal

from elpm.core.sensor import SensorCore


class SensorWorker(QThread):
    """Qt adapter for the UI-independent sensor worker core."""

    raw_event = pyqtSignal(dict)        # every chmod/exec event, for a live feed
    cluster_flagged = pyqtSignal(dict)  # only clusters that passed the pre-filter + agent tier

    def __init__(self, bpftrace_script="sensors/sensor.bt"):
        super().__init__()
        self.script = bpftrace_script
        self.core = SensorCore(
            self.script,
            raw_event_callback=self.raw_event.emit,
            cluster_flagged_callback=self.cluster_flagged.emit,
        )
        self.detector = self.core.detector

    def run(self):
        self.core.run()

    def stop(self):
        self.core.stop()
        self.quit()
        self.wait()
