"""Run Freebox calls outside the UI thread, one at a time, and come back on the UI thread."""
from concurrent.futures import ThreadPoolExecutor

from PyQt6 import QtCore

from freeboxmonitor.app import LmTools


class Tasks(QtCore.QObject):
    _done = QtCore.pyqtSignal(object, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pool = ThreadPoolExecutor(max_workers=1)
        self._done.connect(lambda callback, value: callback(value))

    def run(self, work, on_success, on_error):
        def job():
            try:
                result = work()
            except Exception as e:      # Reported on the UI thread, the worker must survive
                LmTools.error(e)
                self._done.emit(on_error, e)
            else:
                self._done.emit(on_success, result)
        self._pool.submit(job)

    def stop(self):
        self._pool.shutdown(wait=False, cancel_futures=True)
