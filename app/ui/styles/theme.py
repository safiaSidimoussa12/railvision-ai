LIGHT = dict(bg="#F4F6F8", surface="#FFFFFF", text="#1B2430", muted="#5F6B7A", primary="#1F6FEB",
             border="#D8DEE6", warn_bg="#FFF4D6", warn_text="#7A5A00")
DARK = dict(bg="#121820", surface="#1A222D", text="#E6EBF1", muted="#8FA0B3", primary="#4C9AFF",
            border="#2A3544", warn_bg="#3A3015", warn_text="#F2D27A")


def build_qss(dark: bool) -> str:
    c = DARK if dark else LIGHT
    return f"""
* {{ font-family: "Segoe UI", "Inter", sans-serif; font-size: 13px; }}
QMainWindow, QWidget#page {{ background: {c['bg']}; }}
QWidget {{ color: {c['text']}; }}
QFrame#sidebar {{ background: #0F1B2D; }}
QFrame#sidebar QLabel {{ color: #E8EEF6; }}
QLabel#brand {{ font-size: 16px; font-weight: 700; padding: 18px 16px 12px 16px; }}
QPushButton#nav {{ background: transparent; color: #B7C4D6; text-align: left; padding: 10px 16px; border: none;
                   border-left: 3px solid transparent; border-radius: 0; }}
QPushButton#nav:hover {{ background: #172742; }}
QPushButton#nav:checked {{ background: #172742; color: #FFFFFF; border-left: 3px solid {c['primary']}; }}
QFrame#topbar {{ background: {c['surface']}; border-bottom: 1px solid {c['border']}; }}
QLabel#title {{ font-size: 16px; font-weight: 600; }}
QLabel#chip {{ background: {c['bg']}; border: 1px solid {c['border']}; border-radius: 10px; padding: 3px 10px;
               color: {c['muted']}; }}
QLabel#banner {{ background: {c['warn_bg']}; color: {c['warn_text']}; border-radius: 6px; padding: 8px 10px; }}
QLabel#muted {{ color: {c['muted']}; }}
QFrame#card, QGroupBox {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 8px; }}
QGroupBox {{ margin-top: 14px; padding: 10px; font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; }}
QPushButton {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 6px; padding: 6px 14px; }}
QPushButton:hover {{ border-color: {c['primary']}; }}
QPushButton:disabled {{ color: {c['muted']}; }}
QPushButton#primary {{ background: {c['primary']}; color: white; border: none; font-weight: 600; }}
QPushButton#primary:disabled {{ background: {c['border']}; color: {c['muted']}; }}
QListWidget, QTableWidget, QPlainTextEdit {{ background: {c['surface']}; border: 1px solid {c['border']};
                                            border-radius: 6px; }}
QListWidget::item:selected, QTableWidget::item:selected {{ background: {c['primary']}; color: white; }}
QHeaderView::section {{ background: {c['bg']}; border: none; border-bottom: 1px solid {c['border']}; padding: 6px; }}
QProgressBar {{ border: 1px solid {c['border']}; border-radius: 6px; text-align: center; background: {c['surface']}; }}
QProgressBar::chunk {{ background: {c['primary']}; border-radius: 5px; }}
QGraphicsView {{ background: #0B0F14; border: 1px solid {c['border']}; border-radius: 6px; }}
QComboBox, QDoubleSpinBox {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 6px;
                             padding: 4px 8px; }}
"""
