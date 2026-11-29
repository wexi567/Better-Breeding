"""Separate updater launcher. User database lives outside this directory."""
from __future__ import annotations
import json, shutil, subprocess, sys, tempfile, urllib.request, zipfile
from pathlib import Path
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel, QPushButton, QProgressBar, QMessageBox

OWNER, REPO = "wexi567", "Better-Breeding"
RELEASE_URL = f"https://api.github.com/repos/{OWNER}/{REPO}/releases/tags/continuous"
ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "app"
APP_EXE = APP_DIR / "BetterBreeding.exe"
BUILD_FILE = APP_DIR / "BUILD_ID"

def get_json(url):
    request = urllib.request.Request(url, headers={"User-Agent":"BetterBreedingLauncher/0.1","Accept":"application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))

class UpdateWorker(QThread):
    status = Signal(str)
    finished_update = Signal(bool, str)
    def run(self):
        temp = None
        try:
            self.status.emit("Checking for updates…")
            release = get_json(RELEASE_URL)
            asset = next((item for item in release.get("assets", []) if item["name"] == "BetterBreeding-windows-x64.zip"), None)
            if not asset:
                raise RuntimeError("The Windows x64 package is not published yet.")
            latest_build = ""
            for line in (release.get("body") or "").splitlines():
                if line.startswith("Build:"):
                    latest_build = line.split(":", 1)[1].strip()
            current_build = BUILD_FILE.read_text(encoding="utf-8").strip() if BUILD_FILE.exists() else ""
            if APP_EXE.exists() and latest_build and current_build == latest_build:
                self.finished_update.emit(False, "Better Breeding is up to date.")
                return
            self.status.emit("Downloading the latest build…")
            request = urllib.request.Request(asset["browser_download_url"], headers={"User-Agent":"BetterBreedingLauncher/0.1"})
            with urllib.request.urlopen(request, timeout=180) as response:
                archive_bytes = response.read()
            temp = Path(tempfile.mkdtemp(prefix="better_breeding_update_"))
            archive = temp / "release.zip"
            archive.write_bytes(archive_bytes)
            extracted = temp / "package"
            extracted.mkdir()
            with zipfile.ZipFile(archive) as zf:
                for item in zf.infolist():
                    target = (extracted / item.filename).resolve()
                    if extracted.resolve() not in target.parents and target != extracted.resolve():
                        raise RuntimeError("Unsafe path in update archive.")
                zf.extractall(extracted)
            package_app = extracted / "app"
            if not (package_app / "BetterBreeding.exe").exists():
                raise RuntimeError("The downloaded package is missing BetterBreeding.exe.")
            backup = ROOT / "app.previous"
            if backup.exists():
                shutil.rmtree(backup, ignore_errors=True)
            if APP_DIR.exists():
                APP_DIR.rename(backup)
            try:
                shutil.copytree(package_app, APP_DIR)
            except Exception:
                if APP_DIR.exists():
                    shutil.rmtree(APP_DIR, ignore_errors=True)
                if backup.exists():
                    backup.rename(APP_DIR)
                raise
            shutil.rmtree(backup, ignore_errors=True)
            self.finished_update.emit(True, f"Installed build {latest_build[:8] or 'latest'}.")
        except Exception as exc:
            self.finished_update.emit(False, f"Update check failed: {exc}")
        finally:
            if temp:
                shutil.rmtree(temp, ignore_errors=True)

class Launcher(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Better Breeding Launcher")
        self.setFixedSize(450, 245)
        self.setStyleSheet("QWidget{background:#101319;color:#E8EDF4;font-family:'Segoe UI';} QLabel#title{font-size:22px;font-weight:700;} QLabel{color:#AEB8C8;} QPushButton{background:#2878D0;color:white;border:0;border-radius:7px;padding:11px;font-weight:600;} QPushButton:disabled{background:#394452;color:#9AA4B2;}")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28,24,28,24)
        layout.setSpacing(14)
        title = QLabel("BETTER BREEDING")
        title.setObjectName("title")
        layout.addWidget(title)
        layout.addWidget(QLabel("ARK: Survival Ascended creature & breeding library"))
        self.status = QLabel("Checking the latest public build…")
        layout.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.setRange(0,0)
        layout.addWidget(self.bar)
        self.play = QPushButton("OPEN BETTER BREEDING")
        self.play.setEnabled(False)
        self.play.clicked.connect(self.launch_app)
        layout.addWidget(self.play)
        self.worker = UpdateWorker()
        self.worker.status.connect(self.status.setText)
        self.worker.finished_update.connect(self.update_finished)
        self.worker.start()
    def update_finished(self, updated, message):
        self.bar.setRange(0,1)
        self.bar.setValue(1)
        self.status.setText(message)
        self.play.setEnabled(APP_EXE.exists())
        if updated:
            QMessageBox.information(self, "Better Breeding", message)
    def launch_app(self):
        if not APP_EXE.exists():
            QMessageBox.warning(self, "Missing app", "The application is not installed yet. Run update check again.")
            return
        subprocess.Popen([str(APP_EXE)], cwd=str(APP_DIR))
        self.close()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = Launcher()
    window.show()
    sys.exit(app.exec())
