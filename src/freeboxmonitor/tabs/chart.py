"""Time charts drawn with pyqtgraph, following the theme."""
import pyqtgraph as pg

from freeboxmonitor.app import LmTools
from freeboxmonitor.app.LmTheme import LmTheme
from freeboxmonitor.app.lang import lx

COLORS = ["#2f7ed8", "#e8743b", "#2e8b57", "#c0392b", "#8e44ad", "#16a085", "#d4a017", "#7f8c8d", "#e84393", "#34495e"]


class BytesAxis(pg.AxisItem):
    def tickStrings(self, values, scale, spacing):
        return [LmTools.fmt_bytes(max(v, 0), "/s") for v in values]


def new_chart():
    chart = pg.PlotWidget(axisItems={"bottom": pg.DateAxisItem()})
    chart.setBackground(None)
    chart.showGrid(x=True, y=True, alpha=0.25)
    chart.addLegend(offset=(10, 5))
    chart.setMouseEnabled(x=True, y=False)
    chart.setMinimumHeight(180)
    return chart


def recolor(chart):
    for name in ("left", "bottom"):
        axis = chart.getAxis(name)
        axis.setPen(LmTheme.color("muted"))
        axis.setTextPen(LmTheme.color("muted"))


def draw(chart, data, bytes_rate, filled=False):
    chart.clear()
    chart.getPlotItem().legend.clear()
    chart.setAxisItems({"left": BytesAxis("left") if bytes_rate else pg.AxisItem("left")})
    chart.getPlotItem().updateGrid()                # A new axis comes without its grid
    chart.enableAutoRange()                         # Forget an earlier zoom
    recolor(chart)
    for i, (label, (times, values)) in enumerate(data.items()):
        color = pg.mkColor(COLORS[i % len(COLORS)])
        fill = pg.mkColor(color)
        fill.setAlpha(50)
        area = {"fillLevel": 0, "brush": fill} if filled else {}
        chart.plot(times, values, pen=pg.mkPen(color, width=1.5), name=lx(label), antialias=True, **area)
