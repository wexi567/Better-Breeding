"""Polling watcher for ARK DinoExports folders."""
from pathlib import Path
from PySide6.QtCore import QObject, QTimer, Signal

class ExportWatcher(QObject):
    discovered = Signal(str)
    def __init__(self, folder, parent=None, interval_ms=1800):
        super().__init__(parent)
        self.folder = Path(folder) if folder else Path()
        self.seen = {}
        self.timer = QTimer(self)
        self.timer.setInterval(interval_ms)
        self.timer.timeout.connect(self.scan)
    def start(self):
        self.timer.start()
        self.scan()
    def stop(self):
        self.timer.stop()
    def set_folder(self, folder):
        self.folder = Path(folder) if folder else Path()
        self.seen.clear()
        self.scan()
    def scan(self):
        if not self.folder.exists():
            return
        try:
            for path in self.folder.rglob("*.ini"):
                try:
                    stat = path.stat()
                    stamp = (stat.st_mtime_ns, stat.st_size)
                    key = str(path.resolve())
                    if self.seen.get(key) != stamp:
                        self.seen[key] = stamp
                        self.discovered.emit(key)
                except OSError:
                    continue
        except OSError:
            pass
