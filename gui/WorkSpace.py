from gui.Tools import *

class WorkSpace(QGraphicsView):

    scale_index = 1

    def __init__(self):
        super().__init__()

        scene = Scene(self)
        self.grabKeyboard()
        self.setScene(scene)
        self.setSceneRect(0, 0, 4096, 2048)

        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.scale(self.scale_index, self.scale_index)

        self.context_menu = SpaceContextMenu(self)
        self.adjustSize()

    def wheelEvent(self, event: QWheelEvent):
        sc = round(event.angleDelta().y() / 120) * 0.1
        dx = self.scale_index - self.transform().m11()
        new_scale = self.scale_index + sc - dx
        if 1.7 > (new_scale) > 0.2:
            self.scale_index = new_scale
            self.scale(1 + sc, 1 + sc)
        else:
            return


class Scene(QGraphicsScene):
    """
    Scene class for drawing Elements
    """

    def __init__(self, parent): super().__init__(parent)


class SpaceContextMenu(QMenu):

    def __init__(self, parent):
        super().__init__(parent)

        action_add_neuron = self.addAction('Add Neuron')
        #action_add_neuron.triggered.connect(self.workspace.signalCreateItem)

        action_add_layer = self.addAction("Add Layer")
        