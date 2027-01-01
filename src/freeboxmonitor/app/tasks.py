"""Run Freebox calls outside the UI thread, one at a time, and come back on the UI thread."""
from concurrent.futures import ThreadPoolExecutor

from PyQt6 import QtCore

from freeboxmonitor.app import LmTools


class Tasks(QtCore.QObject):
    _done = QtCore.pyqtSignal(object, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pool = ThreadPoolExecutor(max_workers=1)
        self._reads = set()
        self._done.connect(lambda callback, value: callback(value))

    def run(self, work, on_success, on_error, write=False):
        """write: the user confirmed a change, closing the application must not drop it."""
        def job():
            try:
                callback, value = on_success, work()
            except Exception as e:      # Reported on the UI thread, the worker must survive
                LmTools.error(e)
                callback, value = on_error, e
            try:
                self._done.emit(callback, value)
            except RuntimeError:
                pass                    # The window is gone: nobody left to tell
        future = self._pool.submit(job)
        if not write:
            self._reads.add(future)
            future.add_done_callback(self._reads.discard)

    def stop(self):
        for future in list(self._reads):
            future.cancel()
        self._pool.shutdown(wait=False)     # Python waits for the remaining writes before exiting
