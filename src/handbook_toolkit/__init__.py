"""Deprecated alias of :mod:`handbookforge` (renamed in HandbookForge 0.26.0).

``import handbook_toolkit.X`` and ``python -m handbook_toolkit.X`` keep working and load
``handbookforge.X``, so a book whose workflows still name the old package can repin to a newer
HandbookForge without editing them first. The alias is removed in HandbookForge 1.0.0.
"""

from __future__ import annotations

import importlib
import importlib.abc
import importlib.util
import sys
import warnings

_OLD = "handbook_toolkit"
_NEW = "handbookforge"

warnings.warn(
    "the handbook_toolkit package is now handbookforge; the alias is removed in 1.0.0",
    DeprecationWarning,
    stacklevel=2,
)


class _AliasFinder(importlib.abc.MetaPathFinder):
    """Resolve ``handbook_toolkit.X`` to the spec of ``handbookforge.X``."""

    def find_spec(self, fullname, path=None, target=None):  # noqa: D401 - importlib API
        if not fullname.startswith(_OLD + ".") or fullname == _OLD + ".__main__":
            return None
        real = _NEW + fullname[len(_OLD):]
        spec = importlib.util.find_spec(real)
        if spec is None:
            return None
        # Load the real module once and share it, so both names are the same object.
        return importlib.util.spec_from_loader(fullname, _AliasLoader(real), origin=spec.origin)


class _AliasLoader(importlib.abc.Loader):
    def __init__(self, real: str) -> None:
        self.real = real

    def create_module(self, spec):
        return importlib.import_module(self.real)

    def exec_module(self, module) -> None:
        return None

    def get_code(self, fullname):
        # ``python -m handbook_toolkit.X`` (runpy) runs the real module's code as ``__main__``.
        spec = importlib.util.find_spec(self.real)
        return spec.loader.get_code(self.real)


if not any(isinstance(finder, _AliasFinder) for finder in sys.meta_path):
    sys.meta_path.insert(0, _AliasFinder())

_real = importlib.import_module(_NEW)
__version__ = _real.__version__
# Keep this directory on the package path for the alias's own ``__main__``; every other
# submodule is resolved by the finder above, which runs first.
