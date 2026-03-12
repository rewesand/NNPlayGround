from PySide6.QtCore import Signal
from lib.Settings import Settings
from gui.WorkSpace import *
from gui.Tools import *


class MainMenu(QMenuBar):

    def __init__(self):
        super(MainMenu, self).__init__()
        menu_file:QMenu = self.addMenu("File")

        new_action = QAction("New Project", self)
        new_action.setShortcut("Ctrl+N")
        new_action.setStatusTip("Create new empty Project")
        new_action.triggered.connect(Tools.newProject)
        menu_file.addAction(new_action)

        self.addSeparator()

        open_action = save_as_action = QAction("Open", self)
        open_action.setShortcut("Ctrl+O")
        open_action.setStatusTip("Open project from file")
        open_action.triggered.connect(Tools.openFile)
        menu_file.addAction(open_action)

        self.addSeparator()

        save_as_action = QAction("Save As...", self)
        save_as_action.setShortcut("Ctrl+Shift+S")
        save_as_action.setStatusTip("Save As...")
        save_as_action.triggered.connect(Tools.saveAs)
        menu_file.addAction(save_as_action)

        menu_file.addSeparator()

        exit_action = QAction("Exit", self)
        exit_action.triggered.connect(QApplication.instance().quit)
        menu_file.addAction(exit_action)
        self.addAction('Help')


class MainWindow(QMainWindow):
    """"
    |-main_window:MainWindow-----
    |-main_window.header: WindowHeader---
    |  main_menu:MenuBar--HeaderTitle--[_,⛶,X]
    |--------------------------------
    |  tool_bar --- process_bar --- actions_bar
    |----------------------------------
    |  workspace: WorkSpace(QGraphicsView)
    |  |-------------------------
    |  | scene: Scene(QGraphicsScene)
    |  |
    |  |-------------------------
    |_____________
    |-statusBar
    |==============================
    """

    EXIT_CODE_CLOSE = 0
    EXIT_CODE_REBOOT = -1

    window_name = "NNPlayGround"

    settings_filename = 'window_settings.ini'

    project: Project

    window_default_settings = {
        "geometry": [100, 100, 600, 400],
        "maximize": False,
        "theme": "dark",
    }

    switchMaximizeSignal = Signal()

    def __init__(self, parent=None):
        super(MainWindow, self).__init__(parent)
        self.settings = Settings(self.settings_filename)

        #load settgins for windows settings
        self.options = self.settings.overlook(self.window_default_settings)

        if self.options["project_file", None] is not None:
            if exists(self.options["project_file"]):
                self.project = Project(self.options["project_file"])
            else:
                self.project = Project()
                self.settings["project_file"] = Project.fileName()
        else:
            self.project = Project()

        project_name = Project.name()
        # setting title of window
        self.setWindowTitle(project_name)

        # hide title bar
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)

        #load and styleSheet
        style_file = open('gui/theme_'+self.settings["theme", "dark"]+'.css', 'r')
        styles = style_file.read()
        style_file.close()
        self.setStyleSheet(styles)

        self.header = WindowHeader(self)
        super().setMenuBar(self.header)

        main_menu = MainMenu()
        self.setMenuBar(main_menu)

        central_widget = QFrame()
        self.setCentralWidget(central_widget)

        central_layout = QHBoxLayout(central_widget)
        central_layout.setContentsMargins(0, 0, 0, 0)

        workspace = WorkSpace()

        central_layout.addWidget(workspace)

        tb = QToolBar()
        tb.setMovable(False)
        tb.setFixedHeight(32)
        self.addToolBar(tb)
        tf = QFrame()
        tl = QHBoxLayout(tf)
        tl.setContentsMargins(1, 1, 1, 1)
        tb.addWidget(tf)

        toolsbar = QToolBar()
        toolsbar.setMovable(False)

        processbar = QToolBar()
        processbar.setMovable(False)

        tl.addWidget(toolsbar)
        tl.addStretch()
        tl.addWidget(processbar)

        status_bar = QStatusBar(self)
        self.setStatusBar(status_bar)

        self.tools = Tools(self, toolsbar, workspace)
        self.process = Process(self, processbar, workspace)

    def show(self):
        # setting geometry
        self.setMinimumSize(600, 400)
        #self.move(x, y)
        self.setGeometry(*self.options['geometry'])
        if self.options['maximize']:
            self.showMaximized()
        super(MainWindow, self).show()

    def setMenuBar(self, menu_bar:QMenuBar):
        self.header.setMenuBar(menu_bar)

    def menuBar(self):
        return self.header.menuBar()

    def switchMaximize(self, *args):
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()
        self.settings["maximize"] = bool(self.isMaximized())
        self.switchMaximizeSignal.emit()


    def resizeEvent(self, event):
        self.settings['geometry'] = list(self.normalGeometry().getRect())

    def saveProject(self):
        self.settings["project_file"] = Project.fileName()

    def moveEvent(self, event):
        self.settings['geometry'] = list(self.normalGeometry().getRect())

    def closeEvent(self, event: QCloseEvent):

        self.settings["project_file"] = Project.fileName()
        super(MainWindow, self).closeEvent(event)

    def reboot(self):
        self.close()
        QApplication.instance().exit(MainWindow.EXIT_CODE_REBOOT)

    def setWindowTitle(self, title: str):
        title = self.window_name + ' - ' + title
        super(MainWindow, self).setWindowTitle(title)

class WindowHeaderButtons(QWidget):

    def __init__(self, parent:MainWindow):
        self.parent = parent
        super(WindowHeaderButtons, self).__init__()

        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)

        # special for maximize ⤢ and minimize ↙  ↼ ⛶ ✕ ❐

        self.button_min = QPushButton("_")
        self.button_min.clicked.connect(self.parent.showMinimized)
        self.layout.addWidget(self.button_min)

        self.button_mm = QPushButton()
        self.changeViewButtonMaximize()
        self.button_mm.clicked.connect(self.parent.switchMaximize)
        #q = Signal()
        #q.connect(self.changeViewButtonMaximize)
        self.parent.switchMaximizeSignal.connect(self.changeViewButtonMaximize)
        self.layout.addWidget(self.button_mm)

        self.button_close = QPushButton("✕")
        self.button_close.setProperty("class", "red")
        self.button_close.clicked.connect(QApplication.instance().quit)
        self.layout.addWidget(self.button_close)

    def changeViewButtonMaximize(self):
        if self.parent.isMaximized():
            self.button_mm.setText("❐")
        else:
            self.button_mm.setText("⛶")


class HeaderTitle(QLabel):

    __old_pos : QPointF = (0.0, 0.0)

    def __init__(self, parent:MainWindow):
        self.parent = parent
        super(HeaderTitle, self).__init__()

        title = parent.windowTitle()
        self.setText(title)
        self.setProperty('class', 'title')
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.parent.windowTitleChanged.connect(self.windowTitleChanger)

    def windowTitleChanger(self, *args):
        ttl = self.parent.windowTitle()
        self.setText(ttl)

    def mousePressEvent(self, event):
        self.__old_pos = event.globalPosition()

    def mouseMoveEvent(self, event):
        delta: QPoint = QPointF(event.globalPosition() - self.__old_pos).toPoint()
        self.parent.move(self.parent.x() + delta.x(), self.parent.y() + delta.y())
        self.__old_pos = event.globalPosition()

    def mouseDoubleClickEvent(self, event):
        window = self.parent
        window.switchMaximize()


class WindowHeader(QMenuBar):

    parent = None

    _menu_bar = None

    def __init__(self, parent:MainWindow):
        super(WindowHeader, self).__init__()
        self.parent = parent

        top_layout = QHBoxLayout(self)
        top_layout.setContentsMargins(1, 1, 1, 1)
        top_layout.setSpacing(0)
        self.setObjectName("WindowHeader")

        self._menu_widget = QWidget()
        top_layout.addWidget(self._menu_widget)

        header_title = HeaderTitle(self.parent)
        top_layout.addWidget(header_title)

        window_header_buttons = WindowHeaderButtons(self.parent)
        top_layout.addWidget(window_header_buttons)

        top_layout.setStretch(1, 1)

    def setMenuBar(self, menu_bar:QMenuBar):
        self._menu_bar = menu_bar
        hl = QHBoxLayout(self._menu_widget)
        hl.setSpacing(0)
        hl.setContentsMargins(0,0,0,0)
        hl.addWidget(self._menu_bar)
        self._menu_bar.setParent(self._menu_widget)

    def menuBar(self):
        return self._menu_bar
