"""Frozen-app entry point.

PyInstaller runs its entry script as ``__main__`` with no parent package, which
breaks the package-relative imports inside ``incident_scraper/app.py``
(``from . import theme`` -> "attempted relative import with no known parent
package"). Importing the package here with an ABSOLUTE import keeps the package
context intact, so app.py's relative imports resolve. `python -m incident_scraper.app`
still works independently.
"""
import sys
from incident_scraper.app import main

if __name__ == "__main__":
    sys.exit(main())
