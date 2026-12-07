"""PyInstaller entry point for the IE Local Demo .app: the double-click launcher in src/ie_demo/desktop.py."""
import sys

from ie_demo.desktop import main

sys.exit(main())
