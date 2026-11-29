"""Polling watcher for ARK DinoExports folders."""
from pathlib import Path
from PySide6.QtCore import QObject, QTimer, Signal

class ExportWatcher(QObject):
    discovered = Signal(str)
    def __init__(self, folder, parent=None, interval_ms=1800, stable_scans=2):
        super().__init__(parent)
        self.folder = Path(folder) if folder else Path()
        self.seen = {}
        self.pending = {}
        self.stable_scans = max(2, int(stable_scans))
        self.timer = QTimer(self)
        self.timer.setInterval(interval_ms)
        self.timer.timeout.connect(self.scan)
    def start(self):
        if not self.timer.isActive():
            self.timer.start()
        self.scan()
    def stop(self):
        self.timer.stop()
    def set_folder(self, folder):
        self.folder = Path(folder) if folder else Path()
        self.seen.clear()
        self.pending.clear()
    def scan(self):
        if not self.folder.is_dir():
            return
        current = set()
        try:
            for path in self.folder.rglob("*.ini"):
                try:
                    stat = path.stat()
                    if not path.is_file() or stat.st_size <= 0:
                        continue
                    key = str(path.resolve())
                    stamp = (stat.st_mtime_ns, stat.st_size)
                    current.add(key)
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
                except OSError:
                    continue
        except OSError:
            return
        for key in list(self.pending):
            if key not in current:
                self.pending.pop(key, None)
        for key in list(self.seen):
            if key not in current:
                self.seen.pop(key, None)
