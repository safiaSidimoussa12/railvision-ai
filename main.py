import sys

from PySide6.QtWidgets import QApplication

from app.ai.factory import build_pipeline
from app.services.database import connect_database
from app.services.history_service import HistoryService
from app.services.inspection_service import InspectionService
from app.services.storage_service import StorageService
from app.ui.main_window import MainWindow
from app.ui.state import AppState
from config.logging_config import setup_logging
from config.settings import get_settings


def main() -> int:
    settings = get_settings()
    setup_logging(settings.storage_dir / "logs")
    pipeline, warnings = build_pipeline(settings)
    db = connect_database(settings.database_url)
    inspection_service = history_service = None
    if db.session_factory:
        storage = StorageService(settings.storage_dir)
        inspection_service = InspectionService(db.session_factory, storage, settings.severity_map)
        history_service = HistoryService(db.session_factory, storage)
    app = QApplication(sys.argv)
    app.setApplicationName("RailVision AI")
    app.aboutToQuit.connect(pipeline.detection.release_resources)
    window = MainWindow(AppState(pipeline, settings, warnings, inspection_service, history_service, db.error))
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

