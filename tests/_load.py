"""Lädt das Paket chihiros ohne dessen __init__ (die importiert Home Assistant, das hier nicht installiert ist)."""
import os
import sys
import types

_PATH = os.path.join(os.path.dirname(__file__), "..", "custom_components", "chihiros")

if "chihiros" not in sys.modules:
    package = types.ModuleType("chihiros")
    package.__path__ = [os.path.abspath(_PATH)]
    sys.modules["chihiros"] = package
