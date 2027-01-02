"""Network map drawing and layout, taken from LiveboxMonitor (MIT, see LICENSE-LiveboxMonitor)."""
import math

from PyQt6 import QtCore, QtGui, QtWidgets

from freeboxmonitor.app.LmTheme import LmTheme

MIN_ZOOM = 0.15
MAX_ZOOM = 3.0
GRID_STEP = 36              # Distance between the dots of the background
LABEL_WIDTH = 176           # Max width of node texts

KIND_BOX = "box"
KIND_GROUP = "group"
KIND_INTERFACE = "interface"
KIND_SWITCH = "switch"
KIND_REPEATER = "repeater"
KIND_DEVICE = "device"

# Node radius & distance to parent node per kind
RADIUS = {KIND_BOX: 50, KIND_GROUP: 25, KIND_INTERFACE: 18, KIND_SWITCH: 25, KIND_REPEATER: 30, KIND_DEVICE: 22}
DISTANCE = {KIND_GROUP: 140, KIND_INTERFACE: 88, KIND_SWITCH: 112, KIND_REPEATER: 125, KIND_DEVICE: 118}

# Link types, named by their theme color
LINK_BOX = "map_livebox"
LINK_ETHERNET = "map_eth"
LINK_WIFI = "map_wifi"
LINK_BANDS = {"2.4": "map_wifi2", "5": "map_wifi5", "6": "map_wifi6"}
WIFI_LINKS = [LINK_WIFI, *LINK_BANDS.values()]


class MapNode:
    def __init__(self, node_id, kind, name, details="", link=LINK_ETHERNET, icon=None):
        self._id = node_id
        self._place_id = node_id        # Identifier to remember the position
        self._kind = kind
        self._name = name
        self._details = details
        self._link = link               # Type of the link with the parent
        self._icon = icon               # SVG icon name, or device type key for devices
        self._rating = None             # Wifi signal quality from 0 to 5
        self._device_key = None
        self._tooltip = ""
        self._parent = None
        self._children = []

    def add(self, node):
        node._parent = self
        self._children.append(node)
        return node

    def move_to(self, parent):
        self._parent._children.remove(self)
        parent.add(self)

    def walk(self):
        yield self
        for child in self._children:
            yield from child.walk()

    def leaves(self):
        return sum(child.leaves() for child in self._children) or 1

    def look(self):
        """All what is displayed, to detect changes."""
        return (self._kind, self._name, self._details, self._link, self._icon, self._rating, self._tooltip)


# Positions are stored by "node|parent" place ids as [parent place id, x, y], x & y being relative to the parent.
# One per parent: a node coming back under an earlier parent finds its place again.
class MapLayout:
    @staticmethod
    def extent(node):
        """Space taken by a node around its center, including its texts: half width, above, below."""
        radius = RADIUS[node._kind]
        if node._kind == KIND_BOX:
            return 84, 84, 125
        width = {KIND_DEVICE: 58, KIND_REPEATER: 58, KIND_SWITCH: 48}.get(node._kind, 34)
        return width + 7, radius + 8, radius + (45 if node._details else 27)

    @staticmethod
    def overlap(node_a, pos_a, node_b, pos_b):
        width_a, up_a, down_a = MapLayout.extent(node_a)
        width_b, up_b, down_b = MapLayout.extent(node_b)
        x = width_a + width_b - abs(pos_a[0] - pos_b[0])
        if x <= 0:
            return None
        y = (down_a + up_b if pos_b[1] > pos_a[1] else down_b + up_a) - abs(pos_b[1] - pos_a[1])
        return (x, y) if y > 0 else None

    @staticmethod
    def compute(root):
        """Full layout, each branch opening away from the box: absolute positions by node id."""
        positions = {root._id: [0.0, 0.0]}
        if root._children:
            # Share the space between the box children, first one on the left and second one on the right
            angles = [math.pi, 0.0]
            weights = [child.leaves() for child in root._children]
            for i, child in enumerate(root._children):
                angle = angles[i] if i < 2 else math.pi / 2
                share = 2 * math.pi * weights[i] / sum(weights)
                fan = max(2.2, min(share, 3.4 if i < 2 else 1.5))
                distance = DISTANCE[child._kind] if i < 2 else DISTANCE[child._kind] * (1 + (0.4 * i))
                positions[child._id] = [distance * math.cos(angle), distance * math.sin(angle)]
                MapLayout.place_children(child, angle - (fan / 2), angle + (fan / 2), positions)
        MapLayout.separate(root, positions)
        return positions

    @staticmethod
    def place_children(node, start, end, positions):
        children = node._children
        if not children:
            return
        x, y = positions[node._id]
        weights = [child.leaves() + 0.35 for child in children]
        total = sum(weights)

        # Use several rings if there are too many nodes for a single one
        needed = 95 * len(children) / (end - start)
        angle = start
        for i, child in enumerate(children):
            width = (end - start) * weights[i] / total
            middle = angle + (width / 2)
            distance = DISTANCE[child._kind]
            rings = max(1, min(4, math.ceil(needed / (distance * 1.4))))
            distance = max(distance, needed / rings) * (1 + (0.65 * (i % rings)))
            positions[child._id] = [x + (distance * math.cos(middle) * 1.25), y + (distance * math.sin(middle))]
            if child._children:
                fan = max(min(max(width, 0.8 * len(child._children)), 4.2), 0.4)
                MapLayout.place_children(child, middle - (fan / 2), middle + (fan / 2), positions)
            angle += width

    @staticmethod
    def separate(root, positions):
        """Push the nodes until they don't overlap."""
        nodes = list(root.walk())
        home = {i: tuple(p) for i, p in positions.items()}
        for step in range(800):
            nodes.sort(key=lambda n: positions[n._id][0])
            moved = False
            for i, a in enumerate(nodes):
                pos_a = positions[a._id]
                for b in nodes[i + 1:]:
                    pos_b = positions[b._id]
                    if (pos_b[0] - pos_a[0]) > 180:     # Sorted, all next ones are further
                        break
                    overlap = MapLayout.overlap(a, pos_a, b, pos_b)
                    if overlap is None:
                        continue
                    moved = True
                    axis = 0 if overlap[0] < overlap[1] else 1
                    delta = (overlap[axis] * 0.3) + 0.5
                    if pos_b[axis] < pos_a[axis]:
                        delta = -delta
                    if a is not root:
                        pos_a[axis] -= delta
                    if b is not root:
                        pos_b[axis] += delta
            if not moved:
                break
            if step < 120:      # Stay as close as possible to the ideal position
                for n in nodes:
                    if n is not root:
                        p = positions[n._id]
                        p[0] += (home[n._id][0] - p[0]) * 0.02
                        p[1] += (home[n._id][1] - p[1]) * 0.02

    @staticmethod
    def find_position(node, branch, positions, nodes):
        """Free position for a node close to its parent, others don't move.

        Branch is the list of (node, x, y) to place with it, itself included, x & y relative to the node."""
        parent = node._parent
        x, y = positions[parent._id]
        if parent._parent is None:
            direction = 0.0
        else:
            grand_x, grand_y = positions[parent._parent._id]
            direction = math.atan2(y - grand_y, x - grand_x)

        best = None
        best_overlap = None
        for ring in range(8):
            distance = DISTANCE[node._kind] * (1 + (ring * 0.45))
            for i in range(25):
                angle = direction + (((i + 1) // 2) * (1 if i % 2 else -1) * math.pi / 12)
                pos = [x + (distance * math.cos(angle) * 1.25), y + (distance * math.sin(angle))]
                total = 0
                for n, dx, dy in branch:
                    node_pos = (pos[0] + dx, pos[1] + dy)
                    for other in nodes:
                        overlap = MapLayout.overlap(n, node_pos, other, positions[other._id])
                        if overlap is not None:
                            total += overlap[0] * overlap[1]
                if not total:
                    return pos
                if (best_overlap is None) or (total < best_overlap):
                    best = pos
                    best_overlap = total
        return best


class MapLinkItem(QtWidgets.QGraphicsItem):
    def __init__(self, parent_item, child_item):
        super().__init__()
        self._parent_item = parent_item
        self._child_item = child_item
        self.setZValue(-1)
        self.setAcceptedMouseButtons(QtCore.Qt.MouseButton.NoButton)

    def line(self):
        """Line between the borders of both nodes."""
        line = QtCore.QLineF(self._parent_item.pos(), self._child_item.pos())
        length = line.length()
        start = RADIUS[self._parent_item._node._kind]
        end = RADIUS[self._child_item._node._kind]
        if length <= (start + end):
            return QtCore.QLineF(line.p1(), line.p1())
        return QtCore.QLineF(line.pointAt(start / length), line.pointAt(1 - (end / length)))

    def boundingRect(self):
        line = self.line()
        return QtCore.QRectF(line.p1(), line.p2()).normalized().adjusted(-8, -8, 8, 8)

    def paint(self, painter, option, widget=None):
        line = self.line()
        if line.isNull():
            return
        node = self._child_item._node
        parent = self._parent_item._node
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        end = LmTheme.color(node._link)
        # No fade out of the box or its ports: Ethernet is plain from the port on
        start = end if parent._link == LINK_BOX else LmTheme.color(parent._link)
        dashed = (node._link in WIFI_LINKS) and (node._kind in (KIND_DEVICE, KIND_REPEATER, KIND_SWITCH))
        for width, alpha in ((9, 22), (5, 45), (1.8, 255)):    # Glow then line
            gradient = QtGui.QLinearGradient(line.p1(), line.p2())
            start.setAlpha(alpha)
            end.setAlpha(alpha)
            gradient.setColorAt(0, start)
            gradient.setColorAt(1, end)
            pen = QtGui.QPen(QtGui.QBrush(gradient), width)
            pen.setCapStyle(QtCore.Qt.PenCapStyle.RoundCap)
            if dashed and (width < 3):
                pen.setWidthF(width * 1.3)
                pen.setDashPattern([1, 3.2])
            painter.setPen(pen)
            painter.drawLine(line)


class MapNodeItem(QtWidgets.QGraphicsItem):
    def __init__(self, view, node):
        super().__init__()
        self._view = view
        self._node = None
        self._links = []
        self._hover = False
        self._name_font = QtGui.QFont(view.font())
        self._name_font.setWeight(QtGui.QFont.Weight.DemiBold)
        self._details_font = QtGui.QFont(view.font())
        self._details_font.setPixelSize(12)
        self.setFlags(self.GraphicsItemFlag.ItemIsMovable | self.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setCacheMode(self.CacheMode.DeviceCoordinateCache)     # Texts & glows are slow to draw
        self.setAcceptHoverEvents(True)
        self.setAcceptedMouseButtons(QtCore.Qt.MouseButton.LeftButton)
        self.set_node(node)

    def set_node(self, node):
        """Redraw only if something changed."""
        if (self._node is None) or (node.look() != self._node.look()):
            self.prepareGeometryChange()
            self._name_font.setPixelSize({KIND_BOX: 19, KIND_INTERFACE: 13, KIND_DEVICE: 13}.get(node._kind, 14))
            metrics = QtGui.QFontMetricsF(self._name_font)
            self._name = metrics.elidedText(node._name, QtCore.Qt.TextElideMode.ElideRight, LABEL_WIDTH)
            self._name_width = metrics.horizontalAdvance(self._name)
            metrics = QtGui.QFontMetricsF(self._details_font)
            self._details = metrics.elidedText(node._details, QtCore.Qt.TextElideMode.ElideMiddle, LABEL_WIDTH)
            self.setToolTip(node._tooltip)
            self.update()
        self._node = node

    def label_top(self):
        radius = RADIUS[self._node._kind]
        return (radius * 1.34) + 4 if self._node._kind == KIND_BOX else radius + 5

    def boundingRect(self):
        radius = RADIUS[self._node._kind] * 1.75
        width = max(radius, (LABEL_WIDTH / 2) + 4)
        return QtCore.QRectF(-width, -radius, 2 * width, radius + self.label_top() + 40)

    def shape(self):
        """Clickable area: only the node and its name."""
        radius = RADIUS[self._node._kind] + 2
        path = QtGui.QPainterPath()
        path.setFillRule(QtCore.Qt.FillRule.WindingFill)
        path.addEllipse(QtCore.QPointF(0, 0), radius, radius)
        path.addRect(QtCore.QRectF(-self._name_width / 2, self.label_top(), self._name_width, 34 if self._details else 18))
        return path

    def itemChange(self, change, value):
        if change == self.GraphicsItemChange.ItemPositionHasChanged:
            for link in self._links:
                link.prepareGeometryChange()
        return super().itemChange(change, value)

    def hoverEnterEvent(self, event):
        self._hover = True
        self.update()

    def hoverLeaveEvent(self, event):
        self._hover = False
        self.update()

    # All what is behind the node moves with it
    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        self._view.start_drag(self)

    def mouseMoveEvent(self, event):
        before = self.pos()
        super().mouseMoveEvent(event)
        self._view.drag_branch(self, self.pos() - before)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self._view.end_drag()

    def mouseDoubleClickEvent(self, event):
        if self._node._device_key:
            self._view._device_double_clicked.emit(self._node._device_key)

    def draw_text(self, painter, y, font, text, color):
        """Centered text, with an outline to remain readable over the links."""
        metrics = QtGui.QFontMetricsF(font)
        path = QtGui.QPainterPath()
        path.addText(QtCore.QPointF(-metrics.horizontalAdvance(text) / 2, y + metrics.ascent()), font, text)
        outline = LmTheme.color("map_edge")
        outline.setAlpha(225)
        painter.setPen(QtGui.QPen(outline, 4, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap,
                                  QtCore.Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
        painter.fillPath(path, LmTheme.color(color))

    def paint(self, painter, option, widget=None):
        node = self._node
        radius = RADIUS[node._kind]
        center = QtCore.QPointF(0, 0)
        circle = QtCore.QRectF(-radius, -radius, 2 * radius, 2 * radius)
        no_pen = QtCore.Qt.PenStyle.NoPen
        no_brush = QtCore.Qt.BrushStyle.NoBrush
        color = LmTheme.color(node._link)
        painter.setRenderHints(QtGui.QPainter.RenderHint.Antialiasing | QtGui.QPainter.RenderHint.SmoothPixmapTransform)

        # Halo
        glow = QtGui.QRadialGradient(center, radius * 1.7)
        glow_color = QtGui.QColor(color)
        glow_color.setAlpha(130 if self._hover else 65)
        glow.setColorAt(0.5, glow_color)
        glow_color.setAlpha(0)
        glow.setColorAt(1, glow_color)
        painter.setPen(no_pen)
        painter.setBrush(glow)
        painter.drawEllipse(center, radius * 1.7, radius * 1.7)

        # Shape
        gradient = QtGui.QLinearGradient(QtCore.QPointF(0, -radius), QtCore.QPointF(0, radius))
        gradient.setColorAt(0, LmTheme.color("map_node_top"))
        gradient.setColorAt(1, LmTheme.color("map_node_bottom"))
        painter.setBrush(gradient)
        painter.setPen(QtGui.QPen(color, 2.4 if node._kind == KIND_BOX else 1.8))
        if node._kind == KIND_INTERFACE:
            angles = [math.radians(60 * i) for i in range(6)]
            painter.drawPolygon(QtGui.QPolygonF([QtCore.QPointF(radius * math.cos(a), radius * math.sin(a)) for a in angles]))
        elif node._kind == KIND_SWITCH:
            painter.drawRoundedRect(circle.adjusted(0, radius * 0.2, 0, -radius * 0.2), 9, 9)
        elif node._rating is None:
            painter.drawEllipse(center, radius, radius)
        else:       # The ring is the signal quality, in five segments
            painter.setPen(no_pen)
            painter.drawEllipse(center, radius - 1, radius - 1)
            painter.setBrush(no_brush)
            quality = LmTheme.color("error" if node._rating <= 1 else "warn" if node._rating <= 2 else "good")
            for i in range(5):
                pen = QtGui.QPen(quality if i < node._rating else LmTheme.color("map_off"), 3 if i < node._rating else 1.5)
                pen.setCapStyle(QtCore.Qt.PenCapStyle.FlatCap)
                painter.setPen(pen)
                painter.drawArc(circle, (85 - (i * 72)) * 16, -62 * 16)

        # Broken rings around the box
        if node._kind == KIND_BOX:
            painter.setBrush(no_brush)
            for factor, alpha, span in ((1.18, 200, 70), (1.34, 90, 40)):
                color.setAlpha(alpha)
                painter.setPen(QtGui.QPen(color, 1.6))
                size = radius * factor
                for start in (20, 140, 260):
                    painter.drawArc(QtCore.QRectF(-size, -size, 2 * size, 2 * size), start * 16, span * 16)

        # Icon
        if node._kind in (KIND_DEVICE, KIND_REPEATER):
            pixmap = LmTheme.device_pixmap(node._icon)
        else:
            pixmap = LmTheme.svg_pixmap(node._icon, node._link, radius, 4)
        size = radius * 1.08
        painter.drawPixmap(QtCore.QRectF(-size / 2, -size / 2, size, size), pixmap, QtCore.QRectF(pixmap.rect()))

        # Texts
        top = self.label_top()
        self.draw_text(painter, top, self._name_font, self._name, "map_text")
        if self._details:
            top += 24 if node._kind == KIND_BOX else 17
            self.draw_text(painter, top, self._details_font, self._details, "map_muted")


class MapView(QtWidgets.QGraphicsView):
    _device_double_clicked = QtCore.pyqtSignal(str)     # Device key
    _positions_changed = QtCore.pyqtSignal()            # Nodes moved by the user
    _drag_ended = QtCore.pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._root = None
        self._items = {}
        self._link_items = {}
        self._offsets = {}          # Known positions by node id, kept also for absent devices
        self._auto_fit = True       # Until the user changes the zoom or the displayed part
        self._panels = []
        self._dragged = None
        self._drag_moved = False

        self.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        self.setDragMode(self.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(self.ViewportAnchor.AnchorUnderMouse)
        self.setViewportUpdateMode(self.ViewportUpdateMode.FullViewportUpdate)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMinimumSize(300, 200)
        self.setScene(QtWidgets.QGraphicsScene(-20000, -20000, 40000, 40000, self))

    def add_panel(self, widgets, corner):
        """Floating panel in a corner."""
        panel = QtWidgets.QFrame(self, objectName="mapPanel")
        panel.setAutoFillBackground(True)
        panel.setCursor(QtCore.Qt.CursorShape.ArrowCursor)
        box = QtWidgets.QHBoxLayout(panel)
        box.setContentsMargins(10, 6, 10, 6)
        box.setSpacing(8)
        for widget in widgets:
            box.addWidget(widget)
        self._panels.append((panel, corner))

    def place_panels(self):
        margin = 12
        for panel, corner in self._panels:
            panel.adjustSize()
            left = corner == QtCore.Qt.Corner.BottomLeftCorner
            panel.move(margin if left else self.width() - panel.width() - margin, self.height() - panel.height() - margin)

    def set_offsets(self, offsets):
        self._offsets = offsets

    def set_tree(self, root):
        """Nodes already displayed don't move."""
        structure_changed = (self._root is None) or ({n._id for n in root.walk()} != set(self._items))
        self._root = root
        nodes = list(root.walk())

        # Remove obsolete nodes & links
        parents = {n._id: n._parent._id for n in nodes if n._parent}
        for node_id, link in list(self._link_items.items()):
            if link._parent_item._node._id != parents.get(node_id):
                structure_changed = True
                link._parent_item._links.remove(link)
                link._child_item._links.remove(link)
                self.scene().removeItem(link)
                del self._link_items[node_id]
        ids = {n._id for n in nodes}
        for node_id in [i for i in self._items if i not in ids]:
            self.scene().removeItem(self._items.pop(node_id))

        # Create or update nodes, then create links
        for node in nodes:
            item = self._items.get(node._id)
            if item is None:
                item = MapNodeItem(self, node)
                self._items[node._id] = item
                self.scene().addItem(item)
            else:
                item.set_node(node)
        for node in nodes:
            if node._parent and (node._id not in self._link_items):
                link = MapLinkItem(self._items[node._parent._id], self._items[node._id])
                link._parent_item._links.append(link)
                link._child_item._links.append(link)
                self._link_items[node._id] = link
                self.scene().addItem(link)

        if structure_changed:
            self.place_nodes()
            if self._auto_fit:
                self.fit()
        self.viewport().update()

    def known_offset(self, node):
        """Known position relative to the parent, None if unknown or if the parent has changed."""
        if not node._parent:
            return None
        parent = node._parent._place_id
        # The bare node id is how positions were saved up to 1.03
        offset = self._offsets.get(f"{node._place_id}|{parent}") or self._offsets.get(node._place_id)
        return offset[1:] if offset and offset[0] == parent else None

    def known_branch(self, node, x=0, y=0):
        branch = [(node, x, y)]
        for child in node._children:
            offset = self.known_offset(child)
            if offset:
                branch += self.known_branch(child, x + offset[0], y + offset[1])
        return branch

    def place_nodes(self):
        """Place all nodes from known positions, computing the missing ones."""
        nodes = list(self._root.walk())
        if not any(self.known_offset(n) for n in nodes):
            positions = MapLayout.compute(self._root)
        else:
            base = self._items[self._root._id].pos()
            branch = self.known_branch(self._root, base.x(), base.y())
            positions = {n._id: [x, y] for n, x, y in branch}
            placed = [n for n, _, _ in branch]
            for node in nodes:      # Parents always come first
                if node._id not in positions:
                    branch = self.known_branch(node)
                    x, y = MapLayout.find_position(node, branch, positions, placed)
                    for n, dx, dy in branch:
                        positions[n._id] = [x + dx, y + dy]
                        placed.append(n)
        for node in nodes:
            self._items[node._id].setPos(*positions[node._id])
        self.save_offsets()

    def save_offsets(self):
        for node in self._root.walk():
            if node._parent:
                offset = self._items[node._id].pos() - self._items[node._parent._id].pos()
                parent = node._parent._place_id
                self._offsets[f"{node._place_id}|{parent}"] = [parent, offset.x(), offset.y()]

    def reset_layout(self):
        self._offsets = {}
        if self._root:
            self.place_nodes()
        self.fit()

    def start_drag(self, item):
        self._dragged = item
        self._drag_moved = False

    def drag_branch(self, item, delta):
        if delta.isNull():
            return
        self._drag_moved = True
        for node in item._node.walk():
            if node is not item._node:
                child = self._items[node._id]
                child.setPos(child.pos() + delta)

    def end_drag(self):
        moved = self._drag_moved
        self._dragged = None
        self._drag_moved = False
        if moved:
            self.save_offsets()
            self._positions_changed.emit()
        self._drag_ended.emit()

    def is_dragging(self):
        return self._dragged is not None

    def fit(self):
        """Zoom to see everything, not behind the panels."""
        self._auto_fit = True
        if not self._items:
            return
        rect = QtCore.QRectF()
        for item in self._items.values():
            rect = rect.united(item.sceneBoundingRect())
        width = max(self.viewport().width() - 16, 50)
        height = max(self.viewport().height() - (2 * 54), 50)
        zoom = max(min(width / rect.width(), height / rect.height(), 1.4), MIN_ZOOM)
        self.setTransform(QtGui.QTransform.fromScale(zoom, zoom))
        self.centerOn(rect.center())

    def zoom(self, factor, center=False):
        current = self.transform().m11()
        factor = max(min(current * factor, MAX_ZOOM), MIN_ZOOM) / current
        if center:
            self.setTransformationAnchor(self.ViewportAnchor.AnchorViewCenter)
        self.scale(factor, factor)
        self.setTransformationAnchor(self.ViewportAnchor.AnchorUnderMouse)
        self._auto_fit = False

    def wheelEvent(self, event):
        self.zoom(1.0015 ** event.angleDelta().y())
        event.accept()

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        if (event.buttons() & QtCore.Qt.MouseButton.LeftButton) and not self.is_dragging():
            self._auto_fit = False

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.place_panels()
        if self._auto_fit:
            self.fit()

    def drawBackground(self, painter, rect):
        view_rect = QtCore.QRectF(self.viewport().rect())
        painter.save()
        painter.resetTransform()
        gradient = QtGui.QRadialGradient(view_rect.center(), max(view_rect.width() * 0.62, 1))
        gradient.setColorAt(0, LmTheme.color("map_center"))
        gradient.setColorAt(1, LmTheme.color("map_edge"))
        painter.fillRect(view_rect, gradient)
        painter.restore()

        if self.transform().m11() >= 0.4:      # Dots, useless if too close
            pen = QtGui.QPen(LmTheme.color("map_grid"), 2)
            pen.setCapStyle(QtCore.Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            columns = range(math.floor(rect.left() / GRID_STEP), math.ceil(rect.right() / GRID_STEP) + 1)
            rows = range(math.floor(rect.top() / GRID_STEP), math.ceil(rect.bottom() / GRID_STEP) + 1)
            painter.drawPoints(QtGui.QPolygonF([QtCore.QPointF(x * GRID_STEP, y * GRID_STEP) for x in columns for y in rows]))
