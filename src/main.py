import sys

from PyQt5.QtWidgets import QApplication

from database import init_db
from gui import LauncherWindow


def main():
    init_db()
    app = QApplication(sys.argv)
    window = LauncherWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()