
import threading, time, importlib, sys, traceback, os
from .logger import get_logger
_logger = get_logger('supervisor')

class Supervisor:
    def __init__(self, tracked):
        self.tracked = tracked  # dict name -> {'thread': Thread, 'target': func, 'args':(), 'kwargs':{}}
        self._stop = False
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self.thread.start()

    def stop(self):
        self._stop = True
        self.thread.join(timeout=2)

    def _run(self):
        backoffs = {}
        while not self._stop:
            for name, meta in list(self.tracked.items()):
                thr = meta.get('thread')
                if thr is None or not getattr(thr, 'is_alive', lambda: False)():
                    _logger.warning('Thread %s not alive, attempting restart', name)
                    target = meta.get('target')
                    args = meta.get('args', ())
                    kwargs = meta.get('kwargs', {})
                    try:
                        t = threading.Thread(target=target, args=args, kwargs=kwargs, daemon=True)
                        meta['thread'] = t
                        t.start()
                        backoffs[name] = 1
                        _logger.info('Restarted thread %s', name)
                    except Exception as e:
                        _logger.error('Failed to restart %s: %s', name, e)
                        backoffs[name] = min(backoffs.get(name,1)*2, 60)
                else:
                    # reset backoff if alive
                    backoffs[name] = 1
            time.sleep(5)
