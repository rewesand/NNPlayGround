import sys

from PySide6.QtWidgets import QApplication

from gui.MainWindow import MainWindow


def main() -> int:
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
        app.setStyle('Fusion')

    current_exit_code = MainWindow.EXIT_CODE_REBOOT

    while current_exit_code == MainWindow.EXIT_CODE_REBOOT:
        window = MainWindow()
        window.show()
        current_exit_code = app.exec()
        window.deleteLater()
        app.processEvents()

    return current_exit_code


if __name__ == '__main__':
    sys.exit(main())
