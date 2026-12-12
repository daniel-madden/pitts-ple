"""Never recover jobs or write settings in the researcher's database."""

import os
from tempfile import TemporaryDirectory

workspace = TemporaryDirectory()
os.environ["PITTS_HOME"] = workspace.name
