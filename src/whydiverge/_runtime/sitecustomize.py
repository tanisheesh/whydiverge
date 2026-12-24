"""Loaded by the target interpreter because whydiverge puts this folder on PYTHONPATH.

It starts the recorder and then runs the ``sitecustomize`` it shadows, if any.
"""

import _frozen_importlib
import _frozen_importlib_external
import os
import sys


def _start() -> None:
    config = os.environ.get("WHYDIVERGE_CONFIG")
    if not config:
        return
    if not hasattr(sys, "monitoring"):  # Python 3.11 or older
        sys.stderr.write("whydiverge: the target needs Python 3.12 or newer\n")
        sys.stderr.flush()
        os._exit(96)
    from whydiverge_rt import bootstrap  # noqa: PLC0415 - must stay behind the version check

    bootstrap.start(config)


def _run_shadowed() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path[:] = [entry for entry in sys.path if os.path.abspath(entry or ".") != here]
    spec = _frozen_importlib_external.PathFinder.find_spec("sitecustomize", sys.path)
    if spec is not None and spec.loader is not None:
        module = _frozen_importlib.module_from_spec(spec)
        sys.modules["sitecustomize"] = module
        spec.loader.exec_module(module)


_start()
_run_shadowed()
