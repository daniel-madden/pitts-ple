"""Only the bundled research distribution is trusted to supply extensions."""

import logging
import os

from .studio import standalone


def create():
    if os.getenv("PITTS_DISABLE_PLE") != "1":
        try:
            from .app import app

            return app
        except Exception:  # noqa: BLE001 - isolate optional extension startup
            logging.getLogger(__name__).warning(
                "Research extension failed to load, starting engineering only"
            )
    return standalone()
