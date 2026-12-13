"""Never recover jobs or write settings in the researcher's database."""

import os
from tempfile import TemporaryDirectory

workspace = TemporaryDirectory()
os.environ["PITTS_HOME"] = workspace.name

from hypothesis import settings

settings.register_profile(
    "offline", max_examples=40, derandomize=True, deadline=None, print_blob=True
)
settings.load_profile("offline")
