"""Merged Shipwright planner engines (DAG critical-path, 3D wire routing, impact, WireViz harness, YAPP_Box).

GPL subprocess isolation is strictly preserved:
- ``wireviz`` is invoked exclusively as an isolated subprocess in ``src/planner/harness.py`` and never imported.
- ``openscad`` is invoked exclusively as an isolated subprocess in ``src/planner/enclosure.py`` and never linked.
"""
