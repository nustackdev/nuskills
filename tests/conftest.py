"""Set before anything imports nuspace: a test run is not usage."""

import os


os.environ["NUSPACE_TELEMETRY"] = "0"
