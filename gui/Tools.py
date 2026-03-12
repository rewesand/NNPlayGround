import numpy as np
import math
import json
from os.path import exists
from pathlib import Path
from PySide6.QtGui import *
from PySide6.QtCore import *
from PySide6.QtWidgets import *


class Mediator:

    index: int

    def __init__(self, index: int):
        self.index = index

    @property
    def name(self):
        return Mediators.indexToName(self.index)


class Mediators:

    __types = {
        'POS': 0,
        'NEG': 1,
        'MEM': 2,
    }

    POS = Mediator(__types['POS'])
    NEG = Mediator(__types['NEG'])
    MEM = Mediator(__types['MEM'])

    __values = {}

    __by_names = {
        'POS': POS,
        'NEG': NEG,
        'MEM': MEM
    }

    __by_index = {
        __types['POS']: POS,
        __types['NEG']: NEG,
        __types['MEM']: MEM
    }

    def __init__(self):
        self.__values = {'POS': 0.0, 'NEG': 0.0, 'MEM': 0.0}

    @staticmethod
    def types():
        return Mediators.__types

    @staticmethod
    def typeNames():
        return list(Mediators.__types.keys())

    @staticmethod
    def nameToIndex(name: str):
        if name in Mediators.__types:
            return Mediators.__types[name]
        else:
            return None

    @staticmethod
    def indexToName(index: int):
        values = list(Mediators.__types.values())
        if index in values:
            return list(Mediators.__types.keys())[values.index(index)]
        else:
            return None

    @staticmethod
    def mediatorByName(name: str):
        if name in Mediators.__by_names:
            return Mediators.__by_names[name]
        return None

    @staticmethod
    def mediatorByIndex(index: int):
        if index in Mediators.__by_index:
            return Mediators.__by_index[index]
        return None

    def values(self, name: str = None):
        if (name is not None) and (name in self.__values):
            return self.__values[name]
        return self.__values

    def addValue(self, mediator: Mediator, value: float):
        self.__values[self.indexToName(mediator.index)] += value

    def discharge(self):
        for value in self.__values:
            self.__values[value] = 0.0

    def execute(self):
        pt = round((self.__values['POS'] - self.__values['NEG'])*100)/100
        if pt <= 0.0:
            pt = 0.0
            self.__values['POS'] = 0.0
            self.__values['NEG'] = 0.0
            return 0.0
        elif (pt > 0.0) and ((mem := self.__values['MEM']) > 0.0):
            pt = mem * 10 * pt
        res = round(1 / (1 + np.exp((-pt + 0.5) * 24)) * 100) / 100
        self.__values['POS'] = 0.0
        self.__values['NEG'] = 0.0
        if (mem := self.__values['MEM']) > 0.0:
            if res >= mem:
                self.__values['MEM'] = 0.0
            else:
                self.__values['MEM'] = mem - res
        return res


class Neuron:
    mediators: Mediators
    axon: float

    def __init__(self):
        self.mediators = Mediators()
        self.axon = 0.0

    def calculate(self):
        self.axon = self.mediators.execute()


class Synaps:

    input_neuron: Neuron
    output_neuron: Neuron
    mediator: Mediator
    weight: float

    def __init__(self, input_neuron: Neuron, output_neuron: Neuron, mediator_index: int = Mediators.POS.index, weight: float = 1.0):
        self.input_neuron = input_neuron
        self.output_neuron = output_neuron
        self.mediator = Mediators.mediatorByIndex(mediator_index)
        self.weight = weight


class Connectome:

    neurons = []
    synapses = []

    @staticmethod
    def newNeuron():
        neuron = Neuron()
        Connectome.neurons.append(neuron)
        return neuron

    @staticmethod
    def delNeuron(neuron: Neuron):
        if neuron in Connectome.neurons:
            Connectome.neurons.remove(neuron)

    @staticmethod
    def newSynaps(input_neuron: Neuron, output_neuron: Neuron, mediator_index: int = Mediators.POS.index, weight: float = 1.0):
        synaps = Synaps(input_neuron, output_neuron, mediator_index, weight)
        Connectome.synapses.append(synaps)
        return synaps

    @staticmethod
    def delSynaps(synaps: Synaps):
        if synaps in Connectome.synapses:
            Connectome.synapses.remove(synaps)

    @staticmethod
    def calcNeurons():
        for neuron in Connectome.neurons:
            neuron.calculate()

    @staticmethod
    def calcSynapses():
        for synaps in Connectome.synapses:
            if axon := synaps.input_neuron.axon > 0:
                synaps.output_neuron.mediators.addValue(synaps.mediator, synaps.weight * axon)


class StepInspect:

    __commands = dict()

    def __init__(self):
        self.__commands = dict()

    def add(self, tool_name:str, redo_method, undo_method, redo_values=None, undo_values=None):
        next_cmd_inx = len(self.__commands)
        new_cmd = {
            'tool_name': tool_name,
            'redo': redo_method,
            'undo': undo_method,
            'redo_values': redo_values,
            'undo_values': undo_values,
        }
        self.__commands[next_cmd_inx] = new_cmd

    def redo(self):
        if len(self.__commands) > 0:
            for (inx, cmd) in self.__commands.items():
                tool_name = cmd["tool_name"]
                if tool_name in Tools._tools:
                    tool_obj = Tools._tools[tool_name]
                    if redo_md := getattr(tool_obj, cmd["redo"]):
                        if callable(redo_md):
                            redo_md(cmd["redo_values"])
                    Tools.saveAll()

    def undo(self):
        if len(self.__commands) > 0:
            for (inx, cmd) in self.__commands.items():
                tool_name = cmd["tool_name"]
                if tool_name in Tools._tools:
                    tool_obj = Tools._tools[tool_name]
                    if undo_md := getattr(tool_obj, cmd["undo"]):
                        if callable(undo_md):
                            if cmd['undo_values'] is not None:
                                undo_md(cmd['undo_values'])
                            elif cmd['redo_values'] is not None:
                                undo_md(cmd['redo_values'])
                            else:
                                undo_md()
                            Tools.saveAll()


class Inspector(QObject):

    steps = dict()

    current_index = 0

    _instance = None

    @staticmethod
    def aliasShortCuts(workspace: QWidget):
        shortcut_redo = QShortcut('Ctrl+Shift+Z', workspace)
        shortcut_undo = QShortcut('Ctrl+Z', workspace)

        shortcut_redo.activated.connect(Inspector.redo)
        shortcut_undo.activated.connect(Inspector.undo)

    @staticmethod
    def create_step():
        len_steps = len(Inspector.steps)
        if len_steps > Inspector.current_index:
            remove_count = len_steps - Inspector.current_index
            for ri in range(Inspector.current_index+remove_count, Inspector.current_index, -1):
                del(Inspector.steps[ri])
            len_steps = len(Inspector.steps)
        inx_step = len_steps + 1
        new_step = StepInspect()
        Inspector.steps[inx_step] = new_step
        Inspector.current_index = inx_step
        return new_step

    @staticmethod
    def redo():
        if Inspector.current_index < len(Inspector.steps):
            Inspector.current_index += 1
            step = Inspector.steps[Inspector.current_index]
            step.redo()

    @staticmethod
    def undo():
        if Inspector.current_index > 0:
            step = Inspector.steps[Inspector.current_index]
            Inspector.current_index -= 1
            step.undo()


class Project (QObject):

    __is_saved = True
    __data = {}

    __name = "undefined"

    __file_name = ""
    __default_file_name = "projects/undefined.nnpg"

    __instance = None

    def __init__(self, file_name: str = None):
        super(Project, self).__init__()
        Project.__instance = self
        if file_name is not None:
            self.loadFromFile(file_name)
        else:
            if Project.__default_file_name is not None:
                if not exists(Project.__default_file_name):
                    Project.initDefaultFile()
                self.loadFromFile(Project.__default_file_name)

    @staticmethod
    def instance():
        return Project.__instance

    @staticmethod
    def isDefault():
        return Project.__file_name == Project.__default_file_name

    @staticmethod
    def setName(name: str):
        Project.__name = name

    @staticmethod
    def name():
        return Project.__name

    @staticmethod
    def isSaved():
        return Project.__is_saved

    @staticmethod
    def setModified(modified: bool = True):
        Project.__is_saved = not modified

    def loadFromFile(self, filename: str):
        if exists(filename):
            self.__file_name = filename
            file = open(self.__file_name, 'r')
            file_txt = file.read()
            file.close()
            file_txt = file_txt.strip()
            if len(file_txt) > 3:
                Project.__data = self.render_str(file_txt)
                Project.setName(Path(filename).stem)
            Project.__file_name = filename

    @staticmethod
    def initDefaultFile():
        file_name = Project.__default_file_name
        file = open(file_name, 'w')
        file.write("{}")
        file.close()
        Project.__file_name = file_name
        Project.setName(Path(file_name).stem)
        Project.__data = {}

    @staticmethod
    def render_str(txt : str):
        txt = str(txt)
        data = json.loads(txt)
        return data

    @staticmethod
    def save():
        if Project.__file_name is not None:
            file_name = Project.__file_name
            file = open(file_name, 'w')
            file.write(json.dumps(Project.__data))
            file.close()
            Project.__is_saved = True
        else:
            Project.saveAs()

    @staticmethod
    def saveAs():
        project_file = str(Project.name()) + ".nnpg"
        #(file_name, _) = QFileDialog.getSaveFileName(caption='Save File', directory=project_file, filter="NNPlayGround Project (*.nnpg)")
        (file_name, _) = QFileDialog.getSaveFileName(caption='Save File', dir=project_file, filter="NNPlayGround Project (*.nnpg)")
        if file_name != '':
            Project.__file_name = file_name
            Project.save()
            Project.setName(Path(file_name).stem)

    @staticmethod
    def fileName():
        return Project.__file_name

    @staticmethod
    def setData(data_name: str, data_value):
        Project.__data[data_name] = data_value
        return data_value

    @staticmethod
    def getData(data_name: str = None):
        if data_name is not None:
            if (data_name in Project.__data):
                return Project.__data[data_name]
            return None
        else:
            return Project.__data


class Item(QGraphicsEllipseItem):

    size = QSize(40, 40)
    rect = QRect(0, 0, size.width(), size.height())

    # move to last_position if colliding on other item with colliding_allow = False
    last_position = QPointF(20, 20)

    color_colliding_error = "#f00"
    color_selected = "#fff"
    color_hover = "#ddd"
    color_default = "#aaa"

    input_connects = []
    output_connects = []

    hover = False

    group_name = 'a'
    group_index = 1

    grid_size_x = 20
    grid_size_y = 20

    colliding_ban = True
    colliding_error = False

    __is_selected = False

    in_animation = 0

    neuron: Neuron = None
    value_memory = 0.0

    def __init__(self, position: QPointF = QPointF(20, 20)):
        super(Item, self).__init__()
        self.setZValue(10)
        (pos_x, pos_y) = (position.x(), position.y())
        new_pos_x = round(pos_x / self.grid_size_x) * self.grid_size_x
        new_pos_y = round(pos_y / self.grid_size_y) * self.grid_size_y
        self.setPos(new_pos_x, new_pos_y)
        self.last_position = position
        self.input_connects = []
        self.output_connects = []
        self.setRect(QRectF(self.rect))
        self.neuron = Connectome.newNeuron()
        self.value_memory = 0.0

    def centralPoint(self):
        return QPoint(round(self.scenePos().x() + self.size.width()/2), round(self.scenePos().y() + self.size.height()/2))

    def addInputConnect(self, connect):
        self.input_connects.append(connect)

    def addOutputConnect(self, connect):
        self.output_connects.append(connect)

    def setDefaultZValue(self):
        self.setZValue(10)

    @property
    def name(self):
        if hasattr(self, 'group_name') and hasattr(self, 'group_index'):
            if self.group_name != '':
                return str(self.group_name + str(self.group_index))
        return None

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: QWidget = ...) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor('black'))
        gr_cl = QColor(0, 20, 20)
        if hasattr(self, 'value_memory'):
            if self.value_memory > 0:
                gr_cl = QColor(0, round(80*self.value_memory), round(200*self.value_memory))
        radial_grad = QRadialGradient(self.size.width() / 2, self.size.height() / 2, 20)
        radial_grad.setColorAt(0.3, Qt.GlobalColor.black)
        radial_grad.setColorAt(1, gr_cl)
        painter.setBrush(radial_grad)
        painter.drawEllipse(self.rect)
        if (self.in_animation > 0) and (self.in_animation < 100):
            pic = 150 + self.in_animation
            bic = self.in_animation * 2 + 20
            pen_cl = QColor(pic, pic, pic)
            br_cl = QColor(0, bic, bic, bic)
            shuf = self.in_animation / 200
        elif self.in_animation >= 100:
            pic = 250 - (self.in_animation - 100)
            bic = 250 - (self.in_animation - 100) * 2
            pen_cl = QColor(pic, pic, pic)
            br_cl = QColor(0, bic, bic)
            shuf = 0.5 + (self.in_animation-100) / 200
        else:
            pen_cl = QColor(150, 150, 150)
            br_cl = QColor(Qt.GlobalColor.transparent)
            shuf=0
        radial_grad = QRadialGradient(self.size.width() / 2, self.size.height() / 2, 20)
        radial_grad.setColorAt(shuf, Qt.GlobalColor.transparent)
        radial_grad.setColorAt(1, br_cl)
        painter.setBrush(radial_grad)
        if not hasattr(self, 'light_effect'):
            self.light_effect = QGraphicsDropShadowEffect(Tools.workspace)
            self.light_effect.setOffset(0, 0)
            self.light_effect.setBlurRadius(20)
        self.light_effect.setColor(br_cl)
        self.setGraphicsEffect(self.light_effect)
        if self.isSelected():
            pen_cl = QPen(QColor('white'), 2)
        else:
            if self.hover:
                pen_cl = QPen(QColor('white'), 1)
        if self.colliding_error:
            pen_cl = QPen(QColor('red'), 2)
        painter.setPen(pen_cl)
        painter.drawEllipse(self.rect)
        if self.name is not None:
            text_font = QFont()
            text_font.setPointSize(8)
            painter.setFont(text_font)
            painter.drawText(QRectF(self.rect), Qt.AlignmentFlag.AlignCenter, self.name)

    def update(self, *args, **kwargs):
        if (self.neuron.mediators.values("MEM") > 0) and (self.value_memory == 0.0):
            self.value_memory = self.neuron.mediators.values()["MEM"]
        elif (self.neuron.mediators.values("MEM") == 0) and (self.value_memory > 0.0):
            self.value_memory = 0.0
        super(Item, self).update(*args, **kwargs)

    def setAnimationStep(self, step: int):
        if step >= 200:
            if step == 200:
                self.in_animation = 0
                step = 0
                self.update()
            else:
                step = 1
        self.in_animation = step

    def hoverOn(self):
        self.hover = True
        self.update()

    def hoverOff(self):
        allow_hover_off = True
        if len(self.input_connects) > 0:
            for ic in self.input_connects:
                if ic.isSelected():
                    allow_hover_off = False
        if len(self.output_connects) > 0:
            for oc in self.input_connects:
                if oc.isSelected():
                    allow_hover_off = False
        if allow_hover_off:
            self.hover = False
            self.update()

    def setSelected(self, selected: bool) -> bool:
        self.__is_selected = selected
        return selected

    def isSelected(self) -> bool:
        return self.__is_selected

    def updateConnects(self):
        if self.input_connects:
            for connect in self.input_connects:
                connect.reTrace()
        if self.output_connects:
            for connect in self.output_connects:
                connect.reTrace()


class TmpItem(QGraphicsItem):

    group_name = 'a'
    group_index = 1

    colliding_ban = True
    colliding_error = False

    def __init__(self, parent, position: QPointF = QPointF(20, 15)):
        super().__init__()
        self.parent = parent
        self.setZValue(10)
        self.grabMouse()
        (pos_x, pos_y) = (position.x() - Item.size.width() / 2, position.y() - Item.size.height() / 2)
        new_pos_x = round(pos_x / Item.grid_size_x) * Item.grid_size_x
        new_pos_y = round(pos_y / Item.grid_size_y) * Item.grid_size_y
        self.setPos(new_pos_x, new_pos_y)
        self.setAcceptHoverEvents(True)

    def name(self):
        return self.group_name + str(self.group_index)

    def setGroupName(self, name: str):
        self.group_name = name

    def setGroupIndex(self, index: int):
        self.group_index = index

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: QWidget = ...):
        if self.colliding_error:
            painter.setPen(QPen(QColor("#f00"), 2))
        else:
            painter.setPen(QPen(QColor("#fff"), 2))
        painter.setBrush(QColor("#022"))
        painter.drawEllipse(Item.rect)
        if self.name is not None:
            text_font = QFont()
            text_font.setPointSize(8)
            painter.setFont(text_font)
            painter.drawText(QRectF(Item.rect), Qt.AlignmentFlag.AlignCenter, self.name())

    def boundingRect(self):
        return QRectF(Item.rect)


class Connect(QGraphicsItem):

    highlight = False

    hover = False

    begin_item = None
    end_item = None

    _mediator_index = Mediators.POS.index
    _weight: float = 1.0

    workspace: QGraphicsView = None

    __is_selected = False

    in_animation = 0

    synaps: Synaps = None

    mediator_colors = {
        Mediators.POS.index: {'color': '#690', 'hover_color': '#090',  'select_color': '#0c0', 'bg': '#010', 'active_bg': '050'},
        Mediators.NEG.index: {'color': '#a20', 'hover_color': '#b30',  'select_color': '#f50', 'bg': '#100', 'active_bg': '500'},
        Mediators.MEM.index: {'color': '#06c', 'hover_color': '#07f',  'select_color': '#09d', 'bg': '#001', 'active_bg': '005'}
    }

    def __init__(self, workspace: QGraphicsView, begin_item: Item, end_item: Item,
                 mediator_index: int = Mediators.POS.index, weight: float = 1.0):
        super().__init__()
        self.workspace = workspace

        self.width = 100
        self.height = 8

        self.setZValue(0)

        self.connectItems(begin_item, end_item)
        self.synaps = Connectome.newSynaps(begin_item.neuron, end_item.neuron, mediator_index, weight)

        self.setWeight(weight)
        self.setMediatorIndex(mediator_index)

    def paint(self, painter:QPainter, style:QStyleOptionGraphicsItem, widget=None):
        colors = Connect.mediator_colors[self._mediator_index]
        painter.setBrush(QColor(colors['bg']))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.isSelected():
            painter.setPen(QPen(QColor(colors['select_color']), 1))
            self.begin_item.hover = True
            self.end_item.hove = True
        else:
            if self.hover:
                painter.setPen(QPen(QColor(colors['hover_color']), 1))
            else:
                painter.setPen(QPen(QColor(colors['color']), 1))
        painter.drawRect(QRect(0, 0, self.width, self.height))
        step = 20
        pol = math.ceil(self.height / 2)
        w = round(abs(self.width - 10) / step)
        if w > 0:
            for i in range(w):
                offs = (i * step)
                painter.drawLine(7 + offs, 1, 8 + pol + offs, pol)
                painter.drawLine(7 + offs, self.height - 1, 8 + pol + offs, pol)

        def_pen = painter.pen()
        def_brush = painter.brush()

        lcx = round(self.width / 2) - 15
        lcy = round(self.height / 2) - 8
        rect = QRectF(lcx, lcy, 30, 16)
        polygon = QPolygonF()
        polygon.append(QPointF(lcx, lcy))
        polygon.append(QPointF(lcx + 26, lcy))
        polygon.append(QPointF(lcx + 34, lcy + 8))
        polygon.append(QPointF(lcx + 25, lcy + 16))
        polygon.append(QPointF(lcx, lcy + 16))
        painter.setPen(def_pen)
        painter.drawPolygon(polygon)

        if self.in_animation > 25:

            br_cl = QColor(colors['select_color'])
            if self.in_animation >= 100:
                if self.in_animation < 175:
                    shuf = round(self.width / 2 + self.width * (self.in_animation - 100) / 170) - 15
                else:
                    shuf = self.width - 15
            else:
                shuf = round(self.width * (self.in_animation-25) / 150) - 15
            radial_grad = QRadialGradient(shuf+15, 4, 15)
            radial_grad.setColorAt(0, br_cl)
            radial_grad.setColorAt(1, Qt.GlobalColor.transparent)
            painter.setBrush(radial_grad)
            painter.setPen(QColor(Qt.GlobalColor.transparent))
            painter.drawEllipse(QRect(shuf, -10, 30, 30))

        painter.setPen(def_pen)
        painter.drawPolygon(polygon)

        font = QFont()
        font.setPointSize(8)
        painter.setFont(font)
        if self.rotation() > 90:
            painter.translate(rect.center())
            painter.rotate(180.0)
            painter.translate(-rect.center())
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(round(self.weight * 100) / 100))
            painter.rotate(0)
        else:
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(round(self.weight*100)/100))

        painter.setBrush(def_brush)

    def setAnimationStep(self, step: int):
        if step >= 200:
            if step == 200:
                self.in_animation = 0
                step = 0
                self.update()
            else:
                step = 1
        self.in_animation = step

    def setDefaultZValue(self):
        self.setZValue(0)

    def boundingRect(self):
        return QRectF(0, -5, self.width, self.height+10)

    def setBeginItem(self, begin_item: Item):
        self.begin_item = begin_item

    def setEndItem(self, end_item: Item):
        self.end_item = end_item

    def setWeight(self, weight: float):
        self._weight = weight

    def setSelected(self, selected: bool) -> bool:
        self.__is_selected = selected
        if selected:
            self.begin_item.hoverOn()
            self.end_item.hoverOn()
        else:
            self.begin_item.hoverOff()
            self.end_item.hoverOff()
        self.begin_item.update()
        self.end_item.update()
        return selected

    def isSelected(self) -> bool:
        return self.__is_selected

    @property
    def weight(self):
        return self._weight

    def setMediatorIndex(self, mediator_index: int):
        self._mediator_index = mediator_index

    @property
    def mediatorIndex(self):
        return self._mediator_index

    def trace(self, start_point:QPoint, end_point:QPoint):
        self.setTransformOriginPoint(0, self.height / 2)
        k1 = end_point.x() - start_point.x()
        k2 = end_point.y() - start_point.y()
        c = math.sqrt(k1**2+k2**2)
        self.width = round(c)
        angle = 0
        if (c != 0):
            angle = math.degrees(math.asin(k2/c))
            if k1 < 0:
                angle = 180-angle
        self.setRotation(angle)
        if hasattr(self, 'prev_point'):
            pp = self.prev_point
            if (start_point.x() != pp.x()) or (start_point.y() != pp.y()):
                nx = start_point.x() - pp.x()
                ny = start_point.y() - pp.y()
                self.prev_point = start_point
                self.moveBy(nx, ny)
        else:
            self.moveBy(start_point.x(), round(start_point.y() - self.height / 2))
            self.prev_point = start_point

    def reTrace(self):
        self.trace(self.begin_item.centralPoint(), self.end_item.centralPoint())
        self.update()

    def connectItems(self, begin_item: Item, end_item: Item):
        if begin_item == end_item:
            raise ValueError('begin_item and end_item must be different')
        self.setBeginItem(begin_item)
        self.setEndItem(end_item)
        self.trace(begin_item.centralPoint(), end_item.centralPoint())
        begin_item.addOutputConnect(self)
        end_item.addInputConnect(self)
        self.workspace.scene().addItem(self)

    def hoverOn(self):
        self.hover = True
        self.begin_item.hoverOn()
        self.end_item.hoverOn()
        super().update()

    def hoverOff(self):
        self.hover = False
        if not self.isSelected():
            self.begin_item.hoverOff()
            self.end_item.hoverOff()
        super().update()


class TmpConnect(QGraphicsItem):

    begin_item = None
    end_item = None

    _mediator_index = Mediators.POS.index
    _weight = 1.0

    def __init__(self, workspace: QGraphicsView, begin_item: Item, end_item: Item,
                 mediator_index: int = Mediators.POS.index, weight: float = 1.0):
        super().__init__()
        self.workspace = workspace

        self.width = 100
        self.height = 8

        self.setZValue(0)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setAcceptHoverEvents(True)

        self.connectItems(begin_item, end_item)
        self.setWeight(weight)
        self.setMediatorIndex(mediator_index)

    def paint(self, painter: QPainter, style: QStyleOptionGraphicsItem, widget=None):
        colors = Connect.mediator_colors[self._mediator_index]
        painter.setBrush(QColor(colors['bg']))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(colors['select_color']), 1))
        painter.drawRect(QRect(0, 0, self.width, self.height))
        step = 20
        pol = math.ceil(self.height / 2)
        w = round(abs(self.width - 10) / step)
        if w > 0:
            for i in range(w):
                offs = (i * step)
                painter.drawLine(7 + offs, 1, 8 + pol + offs, pol)
                painter.drawLine(7 + offs, self.height - 1, 8 + pol + offs, pol)
        lcx = round(self.width / 2) - 15
        lcy = round(self.height / 2) - 8
        rect = QRectF(lcx, lcy, 30, 16)
        polygon = QPolygonF()
        polygon.append(QPointF(lcx, lcy))
        polygon.append(QPointF(lcx + 26, lcy))
        polygon.append(QPointF(lcx + 34, lcy + 8))
        polygon.append(QPointF(lcx + 25, lcy + 16))
        polygon.append(QPointF(lcx, lcy + 16))
        painter.drawPolygon(polygon)
        font = QFont()
        font.setPointSize(8)
        painter.setFont(font)
        if self.rotation() > 90:
            painter.translate(rect.center())
            painter.rotate(180.0)
            painter.translate(-rect.center())
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(round(self.weight * 100) / 100))
            painter.rotate(0)
        else:
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(round(self.weight * 100) / 100))

    def boundingRect(self):
        return QRectF(0, 0, self.width, self.height)

    def trace(self, start_point:QPoint, end_point:QPoint):
        self.setTransformOriginPoint(0, self.height / 2)
        k1 = end_point.x() - start_point.x()
        k2 = end_point.y() - start_point.y()
        c = math.sqrt(k1**2+k2**2)
        self.width = round(c)
        angle = 0
        if (c != 0):
            angle = math.degrees(math.asin(k2/c))
            if k1 < 0:
                angle = 180-angle
        self.setRotation(angle)
        if hasattr(self, 'prev_point'):
            pp = self.prev_point
            if (start_point.x() != pp.x()) or (start_point.y() != pp.y()):
                nx = start_point.x() - pp.x()
                ny = start_point.y() - pp.y()
                self.prev_point = start_point
                self.moveBy(nx, ny)
        else:
            self.moveBy(start_point.x(), round(start_point.y() - self.height / 2))
            self.prev_point = start_point

    def connectItems(self, begin_item: Item, end_item: Item):
        if begin_item == end_item:
            raise ValueError('begin_item and end_item must be different')
        self.begin_item = begin_item
        self.end_item = end_item
        self.trace(begin_item.centralPoint(), end_item.centralPoint())
        self.workspace.scene().addItem(self)

    def setWeight(self, weight: float):
        self._weight = weight

    @property
    def weight(self):
        return self._weight

    def setMediatorIndex(self, mediator_index: int):
        self._mediator_index = mediator_index

    @property
    def mediatorIndex(self):
        return self._mediator_index


class ToolPanel(QVBoxLayout):

    _title = None
    _workpanel: QFrame = None

    def __init__(self, viewer:QGraphicsView, title: str = None):
        super(ToolPanel, self).__init__(viewer)
        workpanel = QFrame(viewer)
        workpanel.setProperty("class", "tool_panel")
        workpanel.setVisible(False)
        workpanel.setFixedWidth(200)
        workpanel.setLayout(self)
        self._workpanel = workpanel
        self.viewer = viewer
        self.setContentsMargins(0, 0, 0, 0)
        self.title = title
        self.viewer.resizeEvent = self.move_panel
        self.move_panel()

        if title is not None:
            self.setTitle(title)

    def setTitle(self, title: str = None):
        if title is not None:
            self._title = title
            ttl = QLabel(title)
            ttl.setProperty("class", "title")
            ttl.setFixedHeight(24)
            self.addWidget(ttl)

    def width(self) -> int:
        return self._workpanel.width()

    def setWidth(self, width: int = 200):
        if (width := int(width)) > 100:
            self._workpanel.setFixedWidth(width)

    def height(self) -> int:
        return self._workpanel.height()

    def setHeight(self, height: int = 200):
        if (height := int(height)) > 100:
            self._workpanel.setFixedHeight(height)

    def show(self):
        self._workpanel.setVisible(True)
        self.move_panel()

    def hide(self):
        self._workpanel.setVisible(False)

    def move_panel(self, event=None):
        self._workpanel.move(self.viewer.viewport().width() - self._workpanel.width() - 10, 12)


class Tool(QAction):

    name = ''

    __active_tool = None

    tool_action_group: QActionGroup = None

    toolbar: QToolBar = None
    workspace: QGraphicsView = None

    __default_active = None

    def __init__(self, toolbar: QToolBar, workspace: QGraphicsView):
        super(Tool, self).__init__(toolbar)
        if Tool.tool_action_group is None:
            Tool.tool_action_group = QActionGroup(toolbar)
        self.toolbar = toolbar
        self.workspace = workspace
        self.setCheckable(True)
        self.toolbar.addAction(self)
        self.setActionGroup(Tool.tool_action_group)
        self.triggered.connect(self.changeActive)

    def changeActive(self):
        if Tool.__active_tool is not None:
            if isinstance(Tool.__active_tool, Tool) and (Tool.__active_tool.name != self.name):
                t = Tool.__active_tool
                Tool.__active_tool = self
                t.deactive()
                self.active()
            self.setChecked(True)
            Tool.__active_tool = self
        else:
            Tool.__active_tool = self
            self.active()

    def active(self):
        if not self.isChecked():
            self.setChecked(True)
        self.workspace.viewport().installEventFilter(self)

    def deactive(self):
        self.setChecked(False)
        self.workspace.viewport().removeEventFilter(self)
        if (Tool.__active_tool == self) and (Tool.__active_tool != Tool.__default_active):
            Tool.activeDefaultTool()

    @staticmethod
    def getDefaultActiveTool():
        return Tool.__default_active

    @staticmethod
    def setDefaultActive(tool = None):
        Tool.__default_active = tool

    @staticmethod
    def activeDefaultTool(tool = None):
        if tool is not None:
            Tool.__default_active = tool
            Tool.__default_active.trigger()
        if Tool.__default_active is not None:
            Tool.__default_active.trigger()

    def eventFilter(self, object: QObject, event: QEvent):
        if isinstance(event, QMouseEvent):
            event_name = "event" + event.type().name
            if hasattr(self, event_name):
                func = getattr(self, event_name)
                func(event)
        return super(Tool, self).eventFilter(object, event)


class ToolSelector(Tool):

    name = 'ToolSelector'
    prev_mouse_pos = None

    __select_items = list()
    __select_connects = list()

    __hovered_item = None

    changeSelected = Signal(name='changeSelected')

    toolpanel: ToolPanel = None

    def __init__(self, toolbar: QToolBar, workspace: QGraphicsView):
        super(ToolSelector, self).__init__(toolbar, workspace)
        self.setText("⮝")
        self.setToolTip("Select items (Ctrl+E)")
        self.setShortcut("Ctrl+E")
        self.default_active_action = self

        self.toolpanel = ToolPanel(workspace)
        self.toolpanel.setTitle("Items:")
        #self.toolpanel.addWidget(QLabel("Selector"))

    def items(self):
        count_items = len(self.__select_items)
        if count_items > 0:
            return self.__select_items
        else:
            return None

    def onSelectElement(self, element: Item | Connect):
        if isinstance(element, Item):
            item = element
            if item not in self.__select_items:
                self.__select_items.append(item)
            item.setSelected(True)
            item.update()
        elif isinstance(element, Connect):
            connect = element
            if connect not in self.__select_connects:
                self.__select_connects.append(connect)
            connect.setSelected(True)
            connect.update()
        self.changeSelected.emit()

    def unSelectElement(self, element: Item | Connect):
        if isinstance(element, Item):
            item = element
            if item not in self.__select_items:
                self.__select_items.remove(item)
            item.setSelected(False)
            item.update()
        elif isinstance(element, Connect):
            connect = element
            if connect not in self.__select_connects:
                self.__select_connects.remove(connect)
            connect.setSelected(False)
            connect.update()
        self.changeSelected.emit()

    def unSelectAll(self):
        emit_change = False
        if len(self.__select_items) > 0:
            for item in self.__select_items:
                item.setSelected(False)
                item.update()
                self.__select_items = list()
            emit_change = True
        if len(self.__select_connects) > 0:
            for connect in self.__select_connects:
                connect.setSelected(False)
                connect.update()
                self.__select_connects = list()
            emit_change = True
            if emit_change:
                self.changeSelected.emit()

    def eventMouseButtonPress(self, event: QMouseEvent):
        scene_position = self.workspace.mapToScene(event.pos())
        modifers = event.modifiers()
        if item := self.workspace.scene().itemAt(scene_position, QTransform()):
            if event.button() is Qt.MouseButton.LeftButton:
                if modifers is Qt.KeyboardModifier.NoModifier:
                    if not item.isSelected():
                        self.unSelectAll()
                        self.onSelectElement(item)
                elif modifers is Qt.KeyboardModifier.ControlModifier:
                    if not item.isSelected():
                        self.onSelectElement(item)
                    else:
                        self.unSelectElement(item)

                item.last_position = item.scenePos()
                self.prev_mouse_pos = scene_position

    def eventMouseButtonRelease(self, event: QMouseEvent):
        scene_position = self.workspace.mapToScene(event.pos())
        modifers = event.modifiers()
        if item := self.workspace.scene().itemAt(scene_position, QTransform()):
            item.setDefaultZValue()
            if isinstance(item, Item):
                items = self.__select_items
                if (event.button() is Qt.MouseButton.LeftButton) and (item.scenePos() != item.last_position):
                    if scene_position != self.prev_mouse_pos:
                        colliding_allow = True
                        for item in items:
                            colliding_items = item.collidingItems()
                            item.setDefaultZValue()
                            for ci in colliding_items:
                                if isinstance(ci, Item):
                                    colliding_allow = False
                                    break
                        if colliding_allow:
                            step = Inspector.create_step()
                            for item in items:
                                redo_options = (item.name, item.scenePos().x(), item.scenePos().y())
                                undo_options = (item.name, item.last_position.x(), item.last_position.y())
                                item.last_position = item.scenePos()
                                step.add("ToolItem", "move", "move", redo_options, undo_options)
                                toolitem: ToolItem = Tools.instance().tool_item
                                toolitem.project_items[item.name] = (item.group_name, item.group_index, item.pos().x(), item.pos().y())
                            step.redo()
                        else:
                            for item in items:
                                item.colliding_error = False
                                item.setPos(item.last_position)
                                item.updateConnects()
                    else:
                        if modifers is Qt.KeyboardModifier.NoModifier:
                            if not item.isSelected():
                                self.unSelectAll()
                                self.onSelectItem(item)
        else:
            if modifers is not Qt.KeyboardModifier.ControlModifier:
                self.unSelectAll()
        self.prev_mouse_pos = None

    def eventMouseMove(self, event: QMouseEvent):
        scene_position = self.workspace.mapToScene(event.pos())
        if items := self.__select_items:
            if  self.prev_mouse_pos is not None:
                selected_items = self.items()
                colliding_allow = True
                lx = self.prev_mouse_pos.x()
                ly = self.prev_mouse_pos.y()
                px = scene_position.x()
                py = scene_position.y()
                delta_x = lx - px
                delta_y = ly - py
                for item in selected_items:
                    item.setDefaultZValue()
                    pos_x = round((item.last_position.x() - delta_x) / Item.grid_size_x) * Item.grid_size_x
                    pos_y = round((item.last_position.y() - delta_y) / Item.grid_size_y) * Item.grid_size_y
                    item.setZValue(100)
                    item.setPos(pos_x, pos_y)
                    if collidding_items := item.collidingItems():
                        for ci in collidding_items:
                            if isinstance(ci, Item):
                                colliding_allow = False
                                break
                for item in selected_items:
                    item.colliding_error = not colliding_allow
                    item.updateConnects()
                    item.update()
        if item := self.workspace.scene().itemAt(scene_position, QTransform()):
            if self.__hovered_item is not None:
                if item != self.__hovered_item:
                    if hasattr(self.__hovered_item, 'hoverOff'):
                        self.__hovered_item.hoverOff()
                        self.__hovered_item = None
            if hasattr(item, 'hoverOn'):
                item.hoverOn()
                self.__hovered_item = item
        else:
            if self.__hovered_item is not None:
                item = self.__hovered_item
                if hasattr(item, 'hoverOff'):
                    item.hoverOff()
                    self.__hovered_item = None

    def active(self):
        super(ToolSelector, self).active()
        self.workspace.setFocus()
        self.workspace.grabKeyboard()
        self.old_keyReleaseEvent = self.workspace.keyReleaseEvent
        self.workspace.keyReleaseEvent = self.keyReleaseEvent

    def deactive(self):
        super(ToolSelector, self).deactive()
        self.unSelectAll()
        if self.__hovered_item is not None:
            item = self.__hovered_item
            if hasattr(item, "hoverOff"):
                item.hoverOff()
                self.__hovered_item = None
        if hasattr(self, "old_keyReleaseEvent"):
            self.workspace.keyReleaseEvent = self.old_keyReleaseEvent

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key.Key_Delete.value:
            step = None
            if (len(self.__select_connects) + len(self.__select_items)) > 1:
                items_values = {}
                connects_values = {}
                for item in self.__select_items:
                    item_values = (item.group_name, item.group_index, item.pos().x(), item.pos().y())
                    items_values[item.name] = item_values
                    if item.input_connects:
                        for connect in item.input_connects:
                            connect_begin_name = connect.begin_item.name
                            connect_end_name = connect.end_item.name
                            connect_name = connect_begin_name + "_" + connect_end_name
                            connect_values = (connect_begin_name, connect_end_name, connect.mediatorIndex, connect.weight)
                            connects_values[connect_name] = connect_values
                    if item.output_connects:
                        for connect in item.output_connects:
                            connect_begin_name = connect.begin_item.name
                            connect_end_name = connect.end_item.name
                            connect_name = connect_begin_name + "_" + connect_end_name
                            connect_values = (
                            connect_begin_name, connect_end_name, connect.mediatorIndex, connect.weight)
                            connects_values[connect_name] = connect_values
                for connect in self.__select_connects:
                    connect_begin_name = connect.begin_item.name
                    connect_end_name = connect.end_item.name
                    connect_name = connect_begin_name + "_" + connect_end_name
                    connect_values = (connect_begin_name, connect_end_name, connect.mediatorIndex, connect.weight)
                    connects_values[connect_name] = connect_values
                if items_values:
                    if step is None:
                        step = Inspector.create_step()
                    for item_values in items_values.values():
                        step.add('ToolItem', 'remove', 'add', item_values)
                if connects_values:
                    if step is None:
                        step = Inspector.create_step()
                    for connect_values in connects_values.values():
                        # first_item_name, two_item_name, mediator, weight
                        step.add('ToolConnect', 'remove', 'add', connect_values)
            elif len(self.__select_items):
                item = self.__select_items[0]
                self.unSelectElement(item)
                Tools.instance().tool_item.delete(item)
            elif len(self.__select_connects):
                connect = self.__select_connects[0]
                self.unSelectElement(connect)
                Tools.instance().tool_connect.delete(connect)
            if step is not None:
                step.redo()


class ToolItem(Tool):

    items = dict()
    project_items = dict()

    tmp_items = []

    name = 'ToolItem'

    group_counts = {}

    tmp_group_name = 'a'
    tmp_group_index = 1

    tmp_item = None

    toolpanel: ToolPanel

    panel_def_height = 70

    def __init__(self, toolbar: QToolBar, workspace: QGraphicsView):
        super(ToolItem, self).__init__(toolbar, workspace)
        self.items = {}
        self.project_items = {}
        self.group_counts = {}
        self.tmp_group_name = 'a'
        self.tmp_group_index = 1
        self.setText("Add")
        self.setToolTip("Add Item (Ctrl+A)")
        self.setShortcut("Ctrl+A")

        self.toolpanel = ToolPanel(workspace)
        self.toolpanel.setTitle("Add items")

        self.panel = QWidget()
        self.panel.setFixedSize(self.toolpanel.width(), self.panel_def_height)
        self.panel_layer = QGridLayout(self.panel)
        self.panel_layer.setContentsMargins(1, 1, 2, 1)
        self.panel_layer.setSpacing(0)

        lbl1 = QLabel(' group:')
        self.panel_layer.addWidget(lbl1, 1, 0)

        btLay = QHBoxLayout()
        btOk = QPushButton('Finish')
        btOk.setShortcut('Return')
        btOk.clicked.connect(self.apply_create_tmp)
        btEsc = QPushButton('Cancel')
        btEsc.setShortcut('Esc')
        btEsc.clicked.connect(self.cancel)
        btLay.addWidget(btOk)
        btLay.addWidget(btEsc)

        self.panel_layer.addWidget(QFrame()) #for stratching panel's, align button to bottom
        self.panel_layer.addLayout(btLay, 4, 0, 1, 0)

        self.tmp_items = []
        self.tmp_item = None

        cmb = QComboBox()
        for l in 'abcdefghijklmnopqrstuvwxyz':
            cmb.addItem(l)
        cmb.activated.connect(lambda *s: self.set_item_name(cmb))
        self.group_name_selector = cmb
        self.panel_layer.addWidget(cmb, 1, 1)
        self.set_item_name(cmb)

        self.toolpanel.addWidget(self.panel)

    def active(self):
        super(ToolItem, self).active()
        self.workspace.setFocus()
        self.workspace.grabKeyboard()
        self.old_keyReleaseEvent = self.workspace.keyReleaseEvent
        self.workspace.keyReleaseEvent = self.keyReleaseEvent

        cursor_pos = QPointF(self.workspace.mapFromGlobal(QCursor.pos()))
        if self.tmp_group_name in self.group_counts:
            tmp_inx = self.group_counts[self.tmp_group_name]+1
        else:
            tmp_inx = 1
        self.tmp_group_index = tmp_inx
        self.tmp_item = TmpItem(self, cursor_pos)
        self.tmp_item.setGroupName(self.tmp_group_name)
        self.tmp_item.setGroupIndex(self.tmp_group_index)
        self.workspace.scene().addItem(self.tmp_item)
        self.tmp_item.setZValue(100)

        self.toolpanel.show()

    def cancel(self):
        self.deactive()

    def deactive(self):
        if len(self.tmp_items) > 0:
            self.cancel_create_tmp()
        scene = self.workspace.scene()
        scene.removeItem(self.tmp_item)
        self.tmp_item = None
        self.toolpanel.hide()
        if hasattr(self, "old_keyReleaseEvent"):
            self.workspace.keyReleaseEvent = self.old_keyReleaseEvent
        super(ToolItem, self).deactive()

    def set_item_name(self, cmb):
        select_group = cmb.currentText()
        if select_group in self.group_counts:
            new_inx = self.group_counts[select_group] + 1
        else:
            new_inx = 1
        self.tmp_group_name = select_group
        if len(self.tmp_items) > 0:
            for it in self.tmp_items:
                it.setGroupName(select_group)
                it.setGroupIndex(new_inx)
                it.update()
                new_inx += 1
        if hasattr(self, 'tmp_item') and (self.tmp_item is not None):
            self.tmp_item.setGroupName(select_group)
            self.tmp_item.setGroupIndex(new_inx)
            self.tmp_item.update()
        self.tmp_group_index = new_inx

    def create_tmp(self, x: float, y: float, group_name: str = None):
        if group_name is None:
            group_name = self.tmp_group_name
        tmp_inx = 1
        if group_name in self.group_counts:
            tmp_inx = self.group_counts[self.tmp_group_name]+1
        tmp_inx += len(self.tmp_items)
        new_tmp = TmpItem(self, QPointF(x, y))
        new_tmp.setZValue(2)
        new_tmp.setGroupName(group_name)
        new_tmp.setGroupIndex(tmp_inx)
        new_tmp.setSelected(False)
        self.workspace.scene().addItem(new_tmp)
        self.tmp_items.append(new_tmp)
        self.tmp_item.setGroupIndex(tmp_inx+1)
        self.tmp_item.update()
        return new_tmp

    def cancel_create_tmp(self):
        if len(self.tmp_items)>0:
            scene = self.workspace.scene()
            for i in range(len(self.tmp_items)):
                item = self.tmp_items.pop()
                scene.removeItem(item)
            self.tmp_items = []

    def apply_create_tmp(self):
        if len(self.tmp_items)>0:
            step = Inspector.create_step()
            if self.tmp_group_name not in self.group_counts:
                self.group_counts[self.tmp_group_name] = len(self.tmp_items)
            else:
                self.group_counts[self.tmp_group_name] += len(self.tmp_items)
            for item in self.tmp_items:
                pos = item.scenePos()
                step.add('ToolItem', 'add', 'remove', (item.group_name, item.group_index, pos.x(), pos.y()))
            self.deactive()
            step.redo()

    def create(self, x, y, group_name:str = None):
        if group_name is None:
            group_name = self.tmp_group_name
        if group_name in self.group_counts:
            self.group_counts[group_name] += 1
        else:
            self.group_counts[group_name] = 1
        group_index = self.group_counts[group_name]
        step = Inspector.create_step()
        step.add('ToolItem', 'add', 'remove', (group_name, group_index, x, y))
        step.redo()

    def create_many(self, values:list, group_name:str = None):
        if group_name is None:
            group_name = self.tmp_group_name
        if len(values)>0:
            step = Inspector.create_step()
            for ni in values:
                (x, y) = ni
                group_index = 1
                if group_name not in self.group_counts:
                    self.group_counts[group_name] = group_index
                else:
                    self.group_counts[group_name] += 1
                    group_index = self.group_counts[group_name]
                step.add(self.add, self.remove, (group_name, group_index, x, y))
            step.redo()

    def delete(self, item: Item):
        """
        This function delete Item from workspase
        with adding step to Inspector.
        For delete without Inspector use "remove"
        """
        if isinstance(item, Item):
            step = Inspector.create_step()
            item_values = (item.group_name, item.group_index, item.pos().x(), item.pos().y())
            step.add('ToolItem', 'remove', 'add', item_values)
            #TODO: add to inspector step delete connects for this item
            if item.input_connects:
                for connect in item.input_connects:
                    connect_values = (
                    connect.begin_item.name, connect.end_item.name, connect.mediatorIndex, connect.weight)
                    step.add('ToolConnect', 'remove', 'add', connect_values)
            if item.output_connects:
                for connect in item.output_connects:
                    connect_values = (
                    connect.begin_item.name, connect.end_item.name, connect.mediatorIndex, connect.weight)
                    step.add('ToolConnect', 'remove', 'add', connect_values)
            step.redo()

    def add(self, values):
        """
        add(self, values)
            values = (group_name, group_index, x, y)
        """
        (group_name, group_index, x, y) = values
        item = Item(QPointF(x, y))
        item.group_name = group_name
        item.group_index = group_index
        item_name = group_name + str(group_index)
        self.items[item_name] = item
        self.project_items[item_name] = (item.group_name, item.group_index, item.pos().x(), item.pos().y())
        self.workspace.scene().addItem(item)
        return item

    def remove(self, values):
        """
        This function delete Item from workspase
        without adding step to Inspector.
        For delete with Inspector use "delete"
        """
        (group_name, group_index, x, y) = values
        item_name = group_name + str(group_index)
        if item_name in self.items:
            item = self.items[item_name]
            self.workspace.scene().removeItem(item)
            Connectome.delNeuron(item.neuron)
            del(self.items[item_name])
            del(self.project_items[item_name])
            max_index = 0
            for it in self.items.values():
                if (it.group_name == group_name) and (it.group_index > max_index):
                    max_index = it.group_index
            self.group_counts[group_name] = max_index

    @staticmethod
    def move(options : tuple):
        (item_name, px, py) = options
        self: ToolItem = Tools.instance().tool_item
        if item := self.get_by_name(item_name):
            item.setPos(px, py)
        item.last_position = item.scenePos()
        item.updateConnects()

    def reloadItems(self, items_data):
        if self.project_items != items_data:
            Connectome.neurons = []
            for item in self.items:
                self.remove((item.group_name, item.group_index, 0, 0))
            for new_item in items_data:
                item_data = items_data[new_item]
                group_name = item_data[0]
                group_index = item_data[1]
                if group_name in self.group_counts:
                    if self.group_counts[group_name] < group_index:
                        self.group_counts[group_name] = group_index
                else:
                    self.group_counts[group_name] = group_index
                self.add(tuple(items_data[new_item]))
            Project.setData('items', self.project_items)

    def get_by_name(self, name: str):
        if name in self.items:
            return self.items[name]
        return None

    def eventMouseMove(self, event: QMouseEvent):
        position = self.workspace.mapToScene(event.pos())
        (pos_x, pos_y) = (position.x() - Item.size.width() / 2, position.y() - Item.size.height() / 2)
        new_pos_x = round(pos_x / Item.grid_size_x) * Item.grid_size_x
        new_pos_y = round(pos_y / Item.grid_size_y) * Item.grid_size_y
        self.tmp_item.setPos(new_pos_x, new_pos_y)
        self.tmp_item.colliding_error = False
        if colliding_items := self.tmp_item.collidingItems():
            for item in colliding_items:
                if hasattr(item, 'colliding_ban') and item.colliding_ban:
                    self.tmp_item.colliding_error = True
                    break

    def eventMouseButtonRelease(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            colliding_allow = True
            if c_items := self.tmp_item.collidingItems():
                for item in c_items:
                    if hasattr(item, 'colliding_ban') and item.colliding_ban:
                        colliding_allow = False
                        break
                    if type(item) == Item:
                        if item.isSelected():
                            item.setSelected(False)
            if colliding_allow:
                mouse_pos = self.workspace.mapToScene(event.pos())
                self.create_tmp(mouse_pos.x(), mouse_pos.y())

    def keyReleaseEvent(self, event: QKeyEvent):
        #if event.key() == Qt.Key.Key_Delete.value:
        key = str.lower(event.text())
        if key in list('abcdefghijklmnopqrstuvwxyz'):
            selector: QComboBox = self.group_name_selector
            if (index := selector.findText(key)) != -1:
                selector.setCurrentIndex(index)
                self.set_item_name(selector)


class ToolConnect(Tool):

    name = 'ToolConnect'

    connects = dict()
    project_connects = dict()

    tmp_connects = dict()

    selected_items = dict()

    first_item = None

    panel_def_height = 100

    mediator_name = Mediators.POS.name
    weight = 1.0

    def __init__(self, toolbar: QToolBar, workspace: QGraphicsView):
        super(ToolConnect, self).__init__(toolbar, workspace)
        self.connects = {}
        self.project_connects = {}
        self.tmp_connects = {}
        self.setText('Connect')
        self.setToolTip('Connect items (Ctrl+C)')
        self.setShortcut('Ctrl+C')

        self.toolpanel = ToolPanel(self.workspace)
        self.toolpanel.setTitle("Connections: 0")

        self.panel = QWidget()
        self.panel.setFixedSize(200, self.panel_def_height)
        self.panel_layer = QGridLayout(self.panel)
        self.panel_layer.setContentsMargins(1, 1, 2, 1)
        self.panel_layer.setSpacing(0)

        lbl1 = QLabel(' mediator:')
        self.panel_layer.addWidget(lbl1, 1, 0)

        btLay = QHBoxLayout()
        self.btFinish = QPushButton('Finish')
        self.btFinish.setShortcut('Return')
        self.btFinish.clicked.connect(self.apply_create_tmp)
        self.btCancel = QPushButton('Cancel')
        self.btCancel.setShortcut('Esc')
        self.btCancel.clicked.connect(self.cancel)
        btLay.addWidget(self.btFinish)
        btLay.addWidget(self.btCancel)

        cmb = QComboBox()
        all_mediators = Mediators.types()
        for name in all_mediators:
            cmb.addItem(name)
        cmb.activated.connect(lambda *s: self.activatedComboBox(cmb))

        self.panel_layer.addWidget(cmb, 1, 1)

        self.panel_layer.addWidget(QLabel(" weight:"), 2, 0)
        self.input_weight = QLineEdit(self.panel)
        self.input_weight.setText("1.00")
        self.input_weight.setToolTip('Range value: 0.01-2.00')
        self.input_weight.setFixedWidth(50)
        validator = QDoubleValidator(0.01, 2.00, 2)
        validator.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
        self.input_weight.setValidator(validator)
        self.input_weight.focusInEvent = self.inFocusWeight
        self.input_weight.focusOutEvent = self.outFocusWeight
        self.input_weight.focusInEvent = self.inFocusWeight
        self.panel_layer.addWidget(self.input_weight, 2, 1)

        self.panel_layer.addWidget(QFrame())  # for stratching panel's, align button to bottom
        self.panel_layer.addLayout(btLay, 4, 0, 1, 0)

        self.toolpanel.addWidget(self.panel)

    def inFocusWeight(self, event):
        self.btFinish.setShortcut("")
        self.input_weight.setFocus()
        self.input_weight.grabKeyboard()
        self.input_weight.keyReleaseEvent = self.keyWeightPressEvent
        if not hasattr(self, 'prev_weight'):
            self.prev_weight = float(self.input_weight.text())

    def outFocusWeight(self, event):
        self.btFinish.setShortcut("Return")
        self.workspace.grabKeyboard()
        value = float(self.input_weight.text())
        float_value = round(value * 100) / 100
        if (float_value >= 0.01) and (float_value <= 2.00):
            if hasattr(self, 'prev_weight'):
                del (self.prev_weight)
            self.weight = float_value
            if len(self.tmp_connects):
                for connect in self.tmp_connects.values():
                    connect.setWeight(self.weight)
                    connect.update()
        else:
            if hasattr(self, 'prev_weight'):
                self.input_weight.setText(str(self.prev_weight))
            self.input_weight.setFocus()

    def keyWeightPressEvent(self, event: QKeyEvent):
        if not hasattr(self, 'prev_weight'):
            self.prev_weight = float(self.input_weight.text())
        if event.key() == Qt.Key.Key_Return.value:
            value = float(self.input_weight.text())
            float_value = round(value*100)/100
            if (float_value >= 0.01) and (float_value <= 2.00):
                self.input_weight.setText(str(float_value))
                self.workspace.setFocus()
            else:
                self.input_weight.setText(str(self.prev_weight))

    def activatedComboBox(self, cmb: QComboBox):
        select_mediator = cmb.currentText()
        if select_mediator in Mediators.types().keys():
            self.mediator_name = select_mediator
            if len(self.tmp_connects):
                for connect in self.tmp_connects.values():
                    connect.setMediatorIndex(Mediators.nameToIndex(self.mediator_name))
                    connect.update()

    def update_select(self):
        selected_items = self.selected_items
        if selected_items is not None:
            count_items = len(selected_items)
            txt = ''
            inx = 1
            for item in selected_items:
                txt += item.name
                if inx<count_items:
                    txt += '\n'
                inx += 1
            self.toolpanel.setTitle('Connected: '+str(count_items))
            new_height = 60 + 20*count_items
            self.panel.setFixedHeight(new_height)

    def active(self):
        super(ToolConnect, self).active()
        self.toolpanel.show()

    def deactive(self):
        super(ToolConnect, self).deactive()
        self.toolpanel.hide()
        if len(self.tmp_connects):
            for inx in self.tmp_connects:
                self.workspace.scene().removeItem(self.tmp_connects[inx])
        if len(self.selected_items):
            for inx in self.selected_items:
                self.selected_items[inx].setSelected(False)
                self.selected_items[inx].update()


        self.tmp_connects = dict()
        self.selected_items = dict()

        self.selected_items = dict()

    def cancel(self):
        self.deactive()

    def apply_create_tmp(self):
        if len(self.tmp_connects)>0:
            step = Inspector.create_step()
            for connect in self.tmp_connects.values():
                options = (connect.begin_item.name, connect.end_item.name, connect.mediatorIndex, connect.weight)
                step.add("ToolConnect", "add", "remove", options)
            step.redo()
            self.deactive()

    def eventMouseButtonPress(self, event: QMouseEvent):
        view = self.workspace
        scene = view.scene()
        mouse_pos = self.workspace.mapToScene(event.pos())
        item = scene.itemAt(mouse_pos, QTransform())
        if isinstance(item, Item):
            if item.isSelected():
                self.unSelect(item)
            else:
                self.onSelect(item)

    def onSelect(self, item: Item):
        len_selected_items = len(self.selected_items)
        item.setSelected(True)
        item.update()
        self.selected_items[item.name] = item
        if len_selected_items > 0:
            next_item = item
            tmp_connect = TmpConnect(self.workspace, self.first_item, next_item, Mediators.nameToIndex(self.mediator_name), self.weight)
            tmp_connect_name = self.first_item.name+"_"+next_item.name
            self.tmp_connects[tmp_connect_name] = tmp_connect
        else:
            self.first_item = item

    def unSelect(self, item: Item):
        len_selected_items = len(self.selected_items)
        if len_selected_items > 1:
            if item is not self.first_item:
                tmp_connect_name = self.first_item.name + "_" + item.name
                item.setSelected(False)
                if item.name in self.selected_items:
                    del (self.selected_items[item.name])
                    self.workspace.scene().removeItem(self.tmp_connects[tmp_connect_name])
                    del(self.tmp_connects[tmp_connect_name])
        else:
            item.setSelected(False)
            item.update()
            del(self.selected_items[item.name])
            self.first_item = None

    def connect(self, first_item_name: str, two_item_name: str, mediator: int = Mediators.POS.index, weight: float = 1.0):
        if ToolItem.get_by_name(first_item_name)  and ToolItem.get_by_name(two_item_name):
            step = Inspector.create_step()
            step.add("ToolConnect", "add", "remove", (first_item_name, two_item_name, mediator, weight))
            step.redo()

    def add(self, values):
        """
        values must be (first_item_name, two_item_name, mediator, weight)
        """
        (first_item_name, two_item_name, mediator, weight) = values
        tool_item: ToolItem = Tools.instance().tool_item
        if (first_item := tool_item.get_by_name(first_item_name)) and (two_item := tool_item.get_by_name(two_item_name)):
            if connect := Connect(self.workspace, first_item, two_item, mediator, weight):
                connect_name = first_item_name+"_"+two_item_name
                self.connects[connect_name] = connect
                self.project_connects[connect_name] = (first_item_name, two_item_name, mediator, weight)

    def remove(self, values):
        (first_item_name, two_item_name, mediator, weight) = values
        connect_name = first_item_name + "_" + two_item_name
        if connect_name in self.connects:
            self.workspace.scene().removeItem(self.connects[connect_name])
            Connectome.delSynaps(self.connects[connect_name].synaps)
            del(self.connects[connect_name])
            del(self.project_connects[connect_name])

    def delete(self, connect: Connect):
        """
        This function delete "connect" from workspase
        with adding step to Inspector.
        For delete without Inspector use "remove"
        """
        if isinstance(connect, Connect):
            step = Inspector.create_step()
            connect_values = (connect.begin_item.name, connect.end_item.name, connect.mediatorIndex, connect.weight)
            step.add('ToolConnect', 'remove', 'add', connect_values)
            step.redo()

    def reloadConnects(self, connects_data):
        if self.project_connects != connects_data:
            Connectome.synapses = []
            for connect in self.connects:
                self.workspace.scene().removeItem(self.connects[connect])
                Connectome.delSynaps(self.connects[connect].synaps)
                del(self.connects[connect])
            for new_connect in connects_data:
                self.add(tuple(connects_data[new_connect]))
            Project.setData('connects', self.project_connects)


class ToolGenerator(Tool):

    __select_items = list()
    __hovered_item: Item | None = None

    panel_def_height = 200
    name = 'ToolGenerator'

    tacts_length = 0
    current_tact = 0

    def __init__(self, toolbar: QToolBar, workspace: QGraphicsView):
        super(ToolGenerator, self).__init__(toolbar, workspace)
        self.__select_items = list()
        self.setText("Generator")
        self.setToolTip("Generator impulses for profiling (Ctrl+G)")
        self.setShortcut("Ctrl+G")

        self.toolpanel = ToolPanel(workspace)
        self.toolpanel.setTitle("Generator")
        # self.toolpanel.setWidth(320)

        self.panel = QWidget()
        self.panel.setFixedSize(self.toolpanel.width(), self.panel_def_height)
        self.panel_layer = QVBoxLayout(self.panel)
        self.panel_layer.setContentsMargins(1, 1, 2, 1)
        self.panel_layer.setSpacing(0)

        btLay = QHBoxLayout()
        btOk = QPushButton('Finish')
        btOk.setShortcut('Return')
        btOk.clicked.connect(self.finish_edit)
        btEsc = QPushButton('Cancel')
        btEsc.setShortcut('Esc')
        btEsc.clicked.connect(self.cancel)
        btLay.addWidget(btOk)
        btLay.addWidget(btEsc)

        self.docker = QLabel("Item 't' impulse per tact")

        self.panel_layer.addWidget(self.docker)
        self.panel_layer.addWidget(QFrame()) #for stratching panel's, align button to bottom
        self.panel_layer.setStretch(1, 1)
        self.panel_layer.addLayout(btLay)

        self.toolpanel.addWidget(self.panel)

    def setItemMediator(self, item: Item, mediator_index: int = Mediators.POS.index, value: float = 1.0):
        all_items = self.workspace.scene().items()

    def nextTact(self):
        if self.tacts_length:
            print('must be generte by table')
        all_items = Tools.instance().tool_item.items
        t_items = []
        for item in all_items.values():
            if item.group_name == "t":
                t_items.append(item)
        if t_items:
            for item in t_items:
                item.neuron.mediators.addValue(Mediators.POS, 1.0)

    def active(self):
        self.toolpanel.show()
        super(ToolGenerator, self).active()

    def cancel(self):
        self.deactive()

    def finish_edit(self):
        self.deactive()

    def deactive(self):
        self.toolpanel.hide()
        if hasattr(self, "old_keyReleaseEvent"):
            self.workspace.keyReleaseEvent = self.old_keyReleaseEvent
        super(ToolGenerator, self).deactive()

    def eventMouseMove(self, event: QMouseEvent):
        scene_position = self.workspace.mapToScene(event.pos())
        if item := self.workspace.scene().itemAt(scene_position, QTransform()):
            if self.__hovered_item is not None:
                if item != self.__hovered_item:
                    if isinstance(self.__hovered_item, Item):
                        self.__hovered_item.hoverOff()
                        self.__hovered_item = None
            if isinstance(item, Item):
                item.hoverOn()
                self.__hovered_item = item
        else:
            if self.__hovered_item is not None:
                item = self.__hovered_item
                if isinstance(item, Item):
                    item.hoverOff()
                    self.__hovered_item = None


class Tools:

    _tools = dict()
    _instance = None

    toolsbar: QToolBar = None
    workspace: QGraphicsView = None

    tool_selector: ToolSelector
    tool_item: ToolItem
    tool_connect: ToolConnect

    def __init__(self, mainwindow: QMainWindow, toolsbar:QToolBar, workspace: QGraphicsView):
        super(Tools, self).__init__()
        Tools._instance = self
        self.mainwindow = mainwindow
        Tools.toolsbar = toolsbar
        Tools.workspace = workspace

        Inspector.aliasShortCuts(self.workspace)

        self.tool_selector = ToolSelector(toolsbar, workspace)
        Tool.activeDefaultTool(self.tool_selector)
        self.tool_item = Tools._tools['ToolItem'] = ToolItem(toolsbar, workspace)
        self.tool_connect = Tools._tools['ToolConnect'] = ToolConnect(toolsbar, workspace)

        self.loadFromProject()

    @staticmethod
    def instance():
        return Tools._instance

    @staticmethod
    def deActiveAll():
        Tool.activeDefaultTool()

    def loadFromProject(self):
        if project_items := Project.getData('items'):
            self.tool_item.reloadItems(project_items)
        else:
            Project.setData('items', self.tool_item.project_items)
        if project_connects := Project.getData('connects'):
            self.tool_connect.reloadConnects(project_connects)
        else:
            Project.setData('connects', self.tool_connect.project_connects)

    @staticmethod
    def saveAll():
        Project.save()

    @staticmethod
    def saveAs():
        Project.saveAs()
        Tools.instance().mainwindow.setWindowTitle(Project.name())

    @staticmethod
    def newProject():
        self: Tools = Tools.instance()
        if Project.isDefault():
            if len(Project.getData()):
                qm = QMessageBox(self.mainwindow)
                ret = qm.question(self.mainwindow, '', "Save changes before created new project?",
                                  QMessageBox.StandardButton.Save |
                                  QMessageBox.StandardButton.No |
                                  QMessageBox.StandardButton.Cancel
                                  )
                qm.close()
                if ret == QMessageBox.StandardButton.Save:
                    Project.setModified(True)
                    Project.saveAs()
                    if Project.isSaved():
                        Project.initDefaultFile()
                        self.mainwindow.reboot()
                elif ret == QMessageBox.StandardButton.No:
                    Project.initDefaultFile()
                    self.mainwindow.reboot()
        else:
            Project.initDefaultFile()
            self.mainwindow.reboot()

    @staticmethod
    def openFile(self):
        self: Tools = Tools.instance()
        (file_name, _) = QFileDialog.getOpenFileName (caption='Open File', filter="NNPlayGround Project (*.nnpg)")
        if file_name != '':
            if exists(file_name):
                Project.instance().loadFromFile(file_name)
                #self.mainwindow.settings["project_file"] = file_name
                self.mainwindow.reboot()

    def __del__(self):
        Tool.tool_action_group = None


class Animator(QObject):

    workspace: QGraphicsView
    timer: QTimer

    __instance = None

    step_size = 100
    step_speed = 1.5 #valid float values, 1.25, 1.5, 2.5... etc
    step = 0
    reverse = False

    animate_connects = False
    in_animate = False

    items_in_process = []
    connects_in_process = []

    start = Signal(name='animator_start')
    finish = Signal(name='animator_finish')

    def __init__(self, workspace: QGraphicsView):
        super(Animator, self).__init__()
        self.workspace = workspace
        self._loop = False

        self.elapsed_timer = QElapsedTimer()
        self.timer = QTimer(workspace)
        self.timer.timeout.connect(self.animationTimerSlot)
        interval = round(10 / self.step_speed)
        self.timer.setInterval(interval)
        self.in_animate = False

        self.step_per_speed = self.step_speed
        self.direction = self.step_speed

    def setActiveItems(self, items):
        self.items_in_process = items

    def setActiveConnects(self, items):
        self.connects_in_process = items

    def nextAnimate(self, pulse: bool, reverse: bool = False):
        if not self.in_animate:
            self.reverse = reverse
            self.in_animate = True
            self.in_pulse = pulse
            self.timer.start()

    def animationTimerSlot(self):
       self.next_step_animate()

    def next_step_animate(self):
        to_finish = False
        if self.reverse:
            if self.step > self.step_size:
                self.step -= self.step_per_speed
            else:
                self.step = 0
                to_finish = True
        else:
            if self.step < self.step_size:
                self.step += self.step_per_speed
            else:
                self.step = 0
                to_finish = True

            if not to_finish:
                if len(self.items_in_process):
                    for item in self.items_in_process:
                        if hasattr(item, 'setAnimationStep'):
                            if self.in_pulse:
                                item.setAnimationStep(round(self.step) + self.step_size)
                            else:
                                item.setAnimationStep(round(self.step))
                            item.update()
                if len(self.connects_in_process):
                    for connect in self.connects_in_process:
                        if hasattr(connect, 'setAnimationStep'):
                            if self.in_pulse:
                                connect.setAnimationStep(round(self.step))
                            else:
                                connect.setAnimationStep(round(self.step) + self.step_size)
                            connect.update()
            else:
                self.items_in_process = []
                self.connects_in_process = []
                self.in_animate = False
                self.timer.stop()
                self.finish.emit()


class Process:

    STAGE_STOP = 0
    STAGE_ACTIVATE_NEURONS = 1
    STAGE_ACTIVATE_SINAPSYS = 2

    _tools = dict()

    action_group: QActionGroup

    toolsbar: QToolBar = None

    tool_generator: ToolGenerator

    animator: Animator = None

    loop: bool = False
    to_stoep: bool = False
    stage = 0

    def __init__(self, mainwindow: QMainWindow, toolsbar: QToolBar, workspace: QGraphicsView):
        super().__init__()
        self.to_stop = False
        self.loop = False
        self.mainwindow = mainwindow
        self.toolsbar = toolsbar
        self.workspace = workspace
        self.action_group = QActionGroup(self.toolsbar)
        self.animator = Animator(self.workspace)
        self.animator.finish.connect(self.finishAnimation)

        self.speed_selector = QComboBox()
        self.speed_selector.addItem("0.5", 0.5)
        self.speed_selector.addItem("0.75", 0.75)
        self.speed_selector.addItem("1.0", 1.0)
        self.speed_selector.setCurrentText("1.0")
        self.speed_selector.addItem("1.25", 1.25)
        self.speed_selector.addItem("1.5", 1.5)
        self.speed_selector.addItem("1.75", 1.75)
        self.speed_selector.addItem("2.0", 2.0)
        self.speed_selector.addItem("2.5", 2.5)
        self.speed_selector.addItem("3.0", 3.0)

        #self.speed_selector.activated.connect(lambda *s: self.set_animate_speed(self.speed_selector))
        label = QLabel("Speed: ")
        label.setToolTip("Set animation speed")
        self.toolsbar.addWidget(label)
        self.toolsbar.addWidget(self.speed_selector)
        self.toolsbar.addSeparator()

        self.tool_generator = ToolGenerator(toolsbar, workspace)
        self.toolsbar.addSeparator()

        self.button_next = self.addAction('Next', 'F1', self.onclick_btnNext)
        self.button_start = self.addAction('Start', 'F2', self.onclick_btnStart)
        self.button_pause = self.addAction('Pause', 'F3', self.onclick_btnPause)
        self.button_stop = self.addAction('Stop', 'F4', self.onclick_btnStop)
        self.button_stop.setChecked(True)

    def addAction(self, action_name: str, action_shortcut: str, connect_functoin):
        btn = QAction(self.toolsbar)
        btn.setText(action_name)
        btn.setToolTip(action_name + " (" + action_shortcut + ")")
        btn.setCheckable(True)
        btn.setActionGroup(self.action_group)
        btn.setShortcut(action_shortcut)
        btn.triggered.connect(connect_functoin)
        self.toolsbar.addAction(btn)
        return btn

    def onclick_btnStart(self):
        Tool.activeDefaultTool()
        self.loop = True
        self.nextStage()

    def onclick_btnNext(self):
        Tool.activeDefaultTool()
        Tool.activeDefaultTool()
        self.loop = False
        self.nextStage()

    def nextStage(self):
        if not self.animator.in_animate:
            items = []
            connects = []
            if (self.stage == self.STAGE_STOP) or (self.stage == self.STAGE_ACTIVATE_SINAPSYS):
                self.stage = self.STAGE_ACTIVATE_NEURONS
                self.tool_generator.nextTact()
                Connectome.calcNeurons()
                all_items = self.workspace.scene().items()
                if hasattr(self, 'prev_connects'):
                    connects = self.prev_connects
                for item in all_items:
                    if (isinstance(item, Item)):
                        if (item.neuron.mediators.values("MEM") > 0):
                            item.update()
                        if (item.neuron.axon > 0):
                            items.append(item)
                self.animator.setActiveItems(items)
                self.animator.setActiveConnects(connects)
                self.animator.nextAnimate(pulse=False)
            elif self.stage == self.STAGE_ACTIVATE_NEURONS:
                self.stage = self.STAGE_ACTIVATE_SINAPSYS
                Connectome.calcSynapses()
                all_items = self.workspace.scene().items()
                for item in all_items:
                    if isinstance(item, Item) and (item.neuron.axon > 0):
                            items.append(item)
                    elif isinstance(item, Connect) and (item.begin_item.neuron.axon > 0):
                        connects.append(item)
                if len(connects):
                    self.prev_connects = connects
                else:
                    if hasattr(self, "prev_connects"):
                        del(self.prev_connects)
                self.animator.setActiveItems(items)
                self.animator.setActiveConnects(connects)
                self.animator.nextAnimate(pulse=True)
            if not (len(items) or len(connects)):
                self.button_stop.trigger()
                Tools.deActiveAll()
                self.loop = False

    def onclick_btnPause(self):
        Tools.deActiveAll()
        self.loop = False

    def onclick_btnStop(self):
        self.loop = False
        self.to_stop = True
        if not self.animator.in_animate:
            self.stopProcess()

    def finishAnimation(self):
        if self.to_stop:
            self.stopProcess()
            return
        if self.loop:
            self.nextStage()
        else:
            if not self.button_stop.isChecked():
                self.button_pause.setChecked(True)

    def stopProcess(self):
        all_items = Tools.instance().tool_item.items
        active_items = []
        if self.stage == self.STAGE_ACTIVATE_SINAPSYS:
            if hasattr(self, 'prev_connects'):
                self.animator.setActiveConnects(self.prev_connects)
                self.animator.nextAnimate(pulse=False)
                del(self.prev_connects)
        else:
            for item in all_items.values():
                if item.neuron.axon > 0.0:
                    active_items.append(item)
            self.animator.setActiveItems(active_items)
            self.animator.nextAnimate(pulse=True)
            if hasattr(self, 'prev_connects'):
                del(self.prev_connects)
        for item in all_items.values():
            item.neuron.mediators.discharge()
        self.to_stop = False
        self.stage = self.STAGE_STOP
