import sys

from PySide6.QtWidgets import QApplication

from app.ai.factory import build_pipeline
from app.ui.main_window import MainWindow
from app.ui.state import AppState
from config.logging_config import setup_logging
from config.settings import get_settings


def main() -> int:
    settings = get_settings()
    setup_logging(settings.storage_dir / "logs")
    pipeline, warnings = build_pipeline(settings)
    app = QApplication(sys.argv)
    app.setApplicationName("RailVision AI")
    app.aboutToQuit.connect(pipeline.detection.release_resources)
    window = MainWindow(AppState(pipeline, settings, warnings))
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
