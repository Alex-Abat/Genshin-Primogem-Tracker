import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon
from primogem_tracker.ui import MainWindow
app=QApplication(sys.argv)
base=Path(__file__).resolve().parent
app.setWindowIcon(QIcon(str(base / "assets" / "primogem.svg")))
w=MainWindow(Path(__file__).resolve().parent); w.show()
sys.exit(app.exec())
