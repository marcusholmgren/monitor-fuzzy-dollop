"""Guards ADR-002: the command layer (core, domain, handlers) has no web
framework dependency, so it can be reused from a CLI or background worker."""

import subprocess
import sys

COMMAND_LAYER = [
    "monitor_fuzzy_dollop.core.config",
    "monitor_fuzzy_dollop.core.cursor",
    "monitor_fuzzy_dollop.core.exceptions",
    "monitor_fuzzy_dollop.core.uuid7",
    "monitor_fuzzy_dollop.domain.commands",
    "monitor_fuzzy_dollop.domain.models",
    "monitor_fuzzy_dollop.domain.queries",
    "monitor_fuzzy_dollop.handlers.get_readings",
    "monitor_fuzzy_dollop.handlers.ingest_readings",
    "monitor_fuzzy_dollop.handlers.ingest_zip_file",
    "monitor_fuzzy_dollop.handlers.process_zip_files",
    "monitor_fuzzy_dollop.zip_processor",
]


def test_command_layer_does_not_import_web_framework():
    code = (
        "import sys\n"
        + "".join(f"import {m}\n" for m in COMMAND_LAYER)
        + "bad = sorted(m for m in sys.modules if m.split('.')[0] in {'fastapi', 'starlette'})\n"
        + "print(','.join(bad))\n"
    )
    # Fresh interpreter: this test process has already imported FastAPI.
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == ""
