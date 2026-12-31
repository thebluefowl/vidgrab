"""vidgrab — download streaming video from the web (no DRM circumvention)."""

from . import engine_update as _engine_update

__version__ = "0.1.2"

# Has to run here, before any submodule is imported: core.py does `import yt_dlp`
# at module scope, and once that binds there is no swapping it. Importing the
# package at all is enough to prefer an updated engine over the bundled one.
_engine_update.ensure_on_path()
