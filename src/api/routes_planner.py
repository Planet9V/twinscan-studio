"""FastAPI routes for the merged Shipwright planner service inside ``hardware-engine``.

Exposes the exact root paths expected by Shipwright's ``PLANNER_URL`` so Shipwright
can target ``http://hardware-engine:8000`` / ``http://twinscan-api.railway.internal:8000``
with 100% API compatibility:

- ``GET /planner/health``
- ``POST /plan``
- ``POST /route``
- ``POST /impact``
- ``POST /harness``
- ``GET /enclosure/health``
- ``POST /enclosure/yapp``
"""

from __future__ import annotations

import shutil
from typing import Annotated, Any, Dict, List, Optional, Tuple

import networkx as nx
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, model_validator

from src.planner.enclosure import (
    YAPP_VERSION,
    BoxSpec,
    EnclosureError,
    generate as generate_yapp,
)
from src.planner.harness import (
    HarnessError,
    HarnessRequest,
    render as render_harness,
)
from src.planner.impact import ImpactRequest, impact as impact_of
from src.planner.routing import RouteRequest, route as route_wires

router = APIRouter(tags=["planner"])


class PlanNode(BaseModel):
    """Single task or decision node in a Shipwright build order graph."""

    id: str = Field(min_length=1)
    minutes: float = Field(default=0, ge=0)
    remaining: Optional[float] = Field(default=None, ge=0)


class PlanGraph(BaseModel):
    """Directed dependency graph submitted to ``POST /plan``."""

    nodes: List[PlanNode] = Field(default_factory=list)
    edges: List[Tuple[str, str]] = Field(default_factory=list)

    @model_validator(mode="after")
    def known_ids(self) -> "PlanGraph":
        """Validate that node IDs are unique and every edge references known nodes."""
        ids: set[str] = set()
        for n in self.nodes:
            if n.id in ids:
                raise ValueError(f"node id {n.id!r} appears more than once")
            ids.add(n.id)
        for a, b in self.edges:
            for x in (a, b):
                if x not in ids:
                    raise ValueError(f"edge ({a!r}, {b!r}) names unknown node {x!r}")
        return self


def _blocked_nodes(graph: nx.DiGraph) -> Tuple[List[List[str]], set[str]]:
    """Return strongly connected cyclic components and every node blocked by them."""
    cycles: List[List[str]] = []
    for comp in nx.strongly_connected_components(graph):
        if len(comp) > 1 or any(graph.has_edge(n, n) for n in comp):
            cycles.append(sorted(comp))
    cycles.sort()
    blocked: set[str] = set()
    stack = [n for c in cycles for n in c]
    while stack:
        node = stack.pop()
        if node in blocked:
            continue
        blocked.add(node)
        stack.extend(s for s in graph.successors(node) if s not in blocked)
    return cycles, blocked


def compute_build_plan(g: PlanGraph) -> Dict[str, Any]:
    """Compute topological waves, earliest start/finish, critical path, and cycle blocks.

    Args:
        g: Validated directed dependency graph with node durations.

    Returns:
        Dictionary with ``order``, ``wave``, ``start``, ``finish``, ``critical_path``,
        ``total_minutes``, ``planned_minutes``, ``cycles``, and ``blocked``.
    """
    graph = nx.DiGraph()
    for n in g.nodes:
        rem = n.minutes if n.remaining is None else n.remaining
        graph.add_node(n.id, minutes=float(n.minutes), remaining=float(rem))
    graph.add_edges_from(g.edges)

    cycles, blocked = _blocked_nodes(graph)
    acyclic = graph.subgraph(n for n in graph if n not in blocked)

    wave: Dict[str, int] = {}
    order: List[str] = []
    for i, gen in enumerate(nx.topological_generations(acyclic)):
        for n in sorted(gen):
            wave[n] = i
            order.append(n)
    idx = {n: i for i, n in enumerate(order)}

    start: Dict[str, float] = {}
    finish: Dict[str, float] = {}
    planned: Dict[str, float] = {}
    pred: Dict[str, Optional[str]] = {}
    for n in order:
        best: Optional[str] = None
        for p in acyclic.predecessors(n):
            if best is None or (finish[p], planned[p], -idx[p]) > (finish[best], planned[best], -idx[best]):
                best = p
        s = finish[best] if best is not None else 0.0
        start[n] = s
        finish[n] = s + acyclic.nodes[n]["remaining"]
        planned[n] = (planned[best] if best is not None else 0.0) + acyclic.nodes[n]["minutes"]
        pred[n] = best

    critical: List[str] = []
    total = planned_total = 0.0
    if order:
        end = max(order, key=lambda n: (finish[n], planned[n], -idx[n]))
        total, planned_total = finish[end], planned[end]
        cursor: Optional[str] = end
        while cursor is not None:
            critical.append(cursor)
            cursor = pred[cursor]
        critical.reverse()

    return {
        "order": order,
        "wave": wave,
        "start": start,
        "finish": finish,
        "critical_path": critical,
        "total_minutes": total,
        "planned_minutes": planned_total,
        "cycles": cycles,
        "blocked": sorted(blocked),
    }


@router.get("/planner/health")
def planner_health() -> Dict[str, Any]:
    """Return merged planner readiness and active NetworkX version."""
    return {"ok": True, "networkx": nx.__version__}


@router.post("/plan")
def plan_graph(g: PlanGraph) -> Dict[str, Any]:
    """Compute build order, parallel waves, critical path, and blocked cycle nodes."""
    return compute_build_plan(g)


@router.post("/route")
def route_enclosure_wires(req: RouteRequest) -> Dict[str, Any]:
    """Route 3D wire bundles through free enclosure space using NetworkX."""
    return route_wires(req)


@router.post("/impact")
def compute_change_impact(req: ImpactRequest) -> Dict[str, Any]:
    """Return every downstream node reachable from changed rows grouped by section."""
    return impact_of(req)


@router.post("/harness")
def render_wiring_harness(req: HarnessRequest) -> Dict[str, Any]:
    """Render a wiring harness via the isolated ``wireviz`` subprocess."""
    try:
        return render_harness(req)
    except HarnessError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.message) from exc


@router.get("/enclosure/health")
def enclosure_health() -> Dict[str, Any]:
    """Report OpenSCAD executable availability and vendored YAPP_Box version."""
    exe = shutil.which("openscad")
    return {"ok": exe is not None, "openscad": exe, "yapp": YAPP_VERSION}


@router.post("/enclosure/yapp")
def generate_yapp_enclosure(
    spec: BoxSpec,
    timeout: Annotated[float, Query(allow_inf_nan=False)] = 120.0,
) -> Dict[str, Any]:
    """Run YAPP_Box in an isolated OpenSCAD subprocess and return base/lid binary STLs."""
    if not shutil.which("openscad"):
        raise HTTPException(status_code=503, detail="OpenSCAD is not installed in the planner container.")
    try:
        return generate_yapp(spec, timeout=max(10.0, min(timeout, 300.0)))
    except EnclosureError as exc:
        text = str(exc)
        raise HTTPException(
            status_code=504 if "did not finish" in text else 422,
            detail=text,
        ) from exc
