"""Background polling watcher for ARK DinoExports folders."""
from pathlib import Path
from PySide6.QtCore import QThread, Signal


class ExportWatcher(QThread):
    discovered = Signal(str)

    def __init__(self, folder, parent=None, interval_ms=1800, stable_scans=2):
        super().__init__(parent)
        self.folder = Path(folder) if folder else Path()
        self.interval_ms = max(250, int(interval_ms))
        self.stable_scans = max(2, int(stable_scans))
        self.seen = {}
        self.pending = {}
        self._running = False
        self._baseline_pending = True

    def start(self, priority=QThread.InheritPriority):
        self._running = True
        super().start(priority)

    def stop(self):
        self._running = False
        if self.isRunning():
            self.wait()

    def set_folder(self, folder):
        self.folder = Path(folder) if folder else Path()
        self.seen.clear()
        self.pending.clear()
        self._baseline_pending = True

    def run(self):
        while self._running:
            # The recursive scan runs here, never on the GUI thread. The initial
            # scan still discovers existing exports so auto-import behavior is preserved.
            self.scan()
            self.msleep(self.interval_ms)

    def scan(self):
        """Establish a baseline on first scan; only later changes are auto-imported."""
        snapshot = self._snapshot()
        if self._baseline_pending:
            self.seen = snapshot
            self.pending.clear()
            self._baseline_pending = False
            return
        for key, stamp in snapshot.items():
            if self.seen.get(key) == stamp:
                self.pending.pop(key, None)
                continue
            previous_stamp, count = self.pending.get(key, (None, 0))
            count = count + 1 if previous_stamp == stamp else 1
            self.pending[key] = (stamp, count)
            if count >= self.stable_scans:
                self.seen[key] = stamp
                self.pending.pop(key, None)
                self.discovered.emit(key)
        for key in list(self.pending):
            if key not in snapshot:
                self.pending.pop(key, None)
        for key in list(self.seen):
            if key not in snapshot:
                self.seen.pop(key, None)

    def _snapshot(self):
        if not self.folder.is_dir():
            return {}
        current = {}
        try:
            for path in self.folder.rglob("*.ini"):
                try:
                    stat = path.stat()
                    if path.is_file() and stat.st_size > 0:
                        current[str(path.resolve())] = (stat.st_mtime_ns, stat.st_size)
                except OSError:
                    continue
        except OSError:
            pass
        return current
