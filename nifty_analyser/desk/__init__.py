"""The desk: intraday cards over stored data. Importing this package imports every module in it, which registers the cards."""
from importlib import import_module
from pkgutil import iter_modules

from nifty_analyser.desk.core import CARDS, Store, listing, run  # noqa: F401

for _module in sorted(m.name for m in iter_modules(__path__)):
    import_module(f"{__name__}.{_module}")
