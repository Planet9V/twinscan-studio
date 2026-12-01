"""Unified ToolRegistry bridging Hardware Lab, CSG CAD, Knowledge, and Robot MCP tools.

Every hardware, CAD, and simulation tool passes through ``PolicyGate`` before
mutating project state or triggering privileged hardware actions. Preserves 100%
compatibility with the 16 Robot MCP tools in ``src/agent/robot_tools.py``.
"""

from __future__ import annotations

import copy
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

from src.agent.robot_tools import ROBOT_TOOL_SPECS
from src.microbit.cad_kernel import (
    auto_clear_cad_collisions,
    build_pro_hardware_case_features,
    check_cad_collisions,
    sanitize_cad_document,
)
from src.microbit.catalog import ACCESSORY_BY_ID, MICROBIT_ACCESSORIES, add_custom_component
from src.microbit.enclosure_cad import default_attachment_position_mm
from src.microbit.interface_rules import evaluate_interface_connection
from src.microbit.print_materials import PRINT_MATERIALS, get_material
from src.security.policy_gate import PolicyGate, RiskTier

ROBOT_PRIVILEGED_TOOLS = frozenset(
    {
        "run_body_action",
        "start_autonomous_explore",
        "return_to_home",
        "walk_distance",
        "turn_angle",
    }
)


@dataclass(frozen=True)
class ToolSpec:
    """Metadata and execution schema for one registered TwinScan tool."""

    name: str
    domain: str
    risk_tier: RiskTier
    description: str
    parameters_schema: Dict[str, Any]
    handler: Optional[Callable[[Dict[str, Any], Dict[str, Any]], Dict[str, Any]]] = None


def _match_accessory(token: str) -> Optional[Dict[str, Any]]:
    t = token.strip().lower()
    if not t:
        return None
    if t in ACCESSORY_BY_ID:
        return ACCESSORY_BY_ID[t]
    for acc in MICROBIT_ACCESSORIES:
        hay = f"{acc['id']} {acc['name']} {acc.get('ic', '')}".lower()
        if t in hay:
            return acc
    return None


def _match_attachment(attachments: List[Dict[str, Any]], token: str) -> Optional[Dict[str, Any]]:
    t = token.strip().lower()
    if not t:
        return None
    for att in attachments:
        hay = f"{att.get('id', '')} {att.get('accessory_id', '')} {att.get('label', '')}".lower()
        if t in hay:
            return att
    return None


class TwinScanToolRegistry:
    """Single deterministic ToolRegistry enforcing PolicyGate across Hardware, CAD & Robot tools."""

    def __init__(self, policy_gate: Optional[PolicyGate] = None) -> None:
        self.policy_gate = policy_gate or PolicyGate()
        self._hardware_tools: Dict[str, ToolSpec] = {}
        self._robot_tools: Dict[str, ToolSpec] = {}
        self._register_builtin_tools()

    def _register_builtin_tools(self) -> None:
        hw_specs = [
            ToolSpec(
                name="add_part",
                domain="hardware",
                risk_tier="mutate_sim",
                description="Add a catalog sensor, actuator, display, or battery module to the 3D workbench and validate electrical pin wiring.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "part": {"type": "string", "description": "Catalog ID or keyword (e.g. hiwonder_ultrasonic_v56, sg90_servo, lipo_2s_1000)."},
                        "pin": {"type": "string", "description": "Optional target board pin ID (e.g. P0, P19, GPIO18)."},
                        "position_mm": {"type": "array", "items": {"type": "number"}, "description": "Optional [x, y, z] mm coordinates."},
                    },
                    "required": ["part"],
                },
                handler=self._tool_add_part,
            ),
            ToolSpec(
                name="wire_pin",
                domain="hardware",
                risk_tier="mutate_sim",
                description="Re-wire an already placed component to a specific controller pin with ERC validation.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "part": {"type": "string"},
                        "pin": {"type": "string"},
                    },
                    "required": ["part", "pin"],
                },
                handler=self._tool_wire_pin,
            ),
            ToolSpec(
                name="move_part",
                domain="hardware",
                risk_tier="mutate_sim",
                description="Move a placed component to [x, y, z] mm while preserving rotation and auto-tracking linked enclosure cutouts.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "part": {"type": "string"},
                        "x_mm": {"type": "number"},
                        "y_mm": {"type": "number"},
                        "z_mm": {"type": "number"},
                    },
                    "required": ["part", "x_mm", "y_mm"],
                },
                handler=self._tool_move_part,
            ),
            ToolSpec(
                name="remove_part",
                domain="hardware",
                risk_tier="mutate_sim",
                description="Remove a placed component from the project workbench.",
                parameters_schema={
                    "type": "object",
                    "properties": {"part": {"type": "string"}},
                    "required": ["part"],
                },
                handler=self._tool_remove_part,
            ),
            ToolSpec(
                name="build_pro_case",
                domain="cad",
                risk_tier="mutate_sim",
                description="Generate a parametric CSG enclosure shell with linked port cutouts, M3 brass heat-set bosses, and ventilation grilles.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "include_vents": {"type": "boolean", "default": True},
                        "include_bosses": {"type": "boolean", "default": True},
                        "material_id": {"type": "string", "description": "Optional filament/resin ID (pla_plus, petg, abs, asa, tpu_95a, pa_cf, sla_tough_resin)."},
                    },
                },
                handler=self._tool_build_pro_case,
            ),
            ToolSpec(
                name="add_cad_feature",
                domain="cad",
                risk_tier="mutate_sim",
                description="Add a parametric CSG solid operation (join, cut, intersect) such as a box, cylinder, vent_grille_array, or heat_set_boss.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "kind": {"type": "string", "enum": ["box", "rounded_box", "cylinder", "l_bracket", "vent_grille_array", "heat_set_boss"]},
                        "operation": {"type": "string", "enum": ["join", "cut", "intersect"]},
                        "size_mm": {"type": "array", "items": {"type": "number"}},
                        "position_mm": {"type": "array", "items": {"type": "number"}},
                    },
                    "required": ["kind", "operation"],
                },
                handler=self._tool_add_cad_feature,
            ),
            ToolSpec(
                name="toggle_split_lid",
                domain="cad",
                risk_tier="mutate_sim",
                description="Enable or disable the 1.6mm stepped tongue-and-groove Split-Lid base+lid export and configure split Z height.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "enabled": {"type": "boolean"},
                        "split_z_mm": {"type": "number"},
                        "lid_explode_mm": {"type": "number"},
                    },
                    "required": ["enabled"],
                },
                handler=self._tool_toggle_split_lid,
            ),
            ToolSpec(
                name="set_material",
                domain="cad",
                risk_tier="mutate_sim",
                description="Select the 3D-printing material (pla_plus, petg, abs, asa, tpu_95a, pa_cf, sla_tough_resin).",
                parameters_schema={
                    "type": "object",
                    "properties": {"material_id": {"type": "string"}},
                    "required": ["material_id"],
                },
                handler=self._tool_set_material,
            ),
            ToolSpec(
                name="check_collisions",
                domain="cad",
                risk_tier="read",
                description="Run exact manifold3d 3D boolean interference check (hardware ^ enclosure) across all placed parts.",
                parameters_schema={"type": "object", "properties": {"clearance_mm": {"type": "number", "default": 0.0}}},
                handler=self._tool_check_collisions,
            ),
            ToolSpec(
                name="auto_clear_collisions",
                domain="cad",
                risk_tier="mutate_sim",
                description="Automatically carve material-tolerance CSG cut pockets for any hardware parts overlapping the enclosure.",
                parameters_schema={"type": "object", "properties": {}},
                handler=self._tool_auto_clear_collisions,
            ),
            ToolSpec(
                name="create_custom_part",
                domain="hardware",
                risk_tier="mutate_sim",
                description="Create a custom mm-accurate electronic component in the library.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "category": {"type": "string"},
                        "dimensions_mm": {"type": "array", "items": {"type": "number"}},
                        "voltage_v": {"type": "number"},
                        "current_ma": {"type": "number"},
                        "protocol": {"type": "string"},
                    },
                    "required": ["name", "dimensions_mm"],
                },
                handler=self._tool_create_custom_part,
            ),
            ToolSpec(
                name="research_web",
                domain="hardware",
                risk_tier="read",
                description="Search the live internet (Perplexity Sonar / OpenRouter / DuckDuckGo & GitHub) for hardware modules, datasheets, schematics, pinouts, and board code examples.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Component name, sensor IC, question, or datasheet URL."},
                        "focus": {
                            "type": "string",
                            "enum": ["auto", "component", "schematic", "code"],
                            "default": "auto",
                        },
                    },
                    "required": ["query"],
                },
                handler=self._tool_research_web,
            ),
            ToolSpec(
                name="request_deploy",
                domain="hardware",
                risk_tier="privileged_hw",
                description="Request live firmware deployment to the connected USB/SSH hardware controller (requires JIT approval lease).",
                parameters_schema={"type": "object", "properties": {"reason": {"type": "string"}}},
                handler=self._tool_request_deploy,
            ),
        ]
        for sp in hw_specs:
            self._hardware_tools[sp.name] = sp

        for rspec in ROBOT_TOOL_SPECS:
            rname = str(rspec["name"])
            rtier: RiskTier = "privileged_hw" if rname in ROBOT_PRIVILEGED_TOOLS else "read"
            self._robot_tools[rname] = ToolSpec(
                name=rname,
                domain="robot",
                risk_tier=rtier,
                description=str(rspec.get("description") or ""),
                parameters_schema=dict(rspec.get("parameters") or {"type": "object", "properties": {}}),
                handler=None,
            )

    def list_all_tools(self) -> List[Dict[str, Any]]:
        """List metadata for all 28 unified Hardware, CAD, and Robot MCP tools."""
        all_specs = list(self._hardware_tools.values()) + list(self._robot_tools.values())
        return [
            {
                "name": s.name,
                "domain": s.domain,
                "risk_tier": s.risk_tier,
                "description": s.description,
                "parameters_schema": s.parameters_schema,
            }
            for s in all_specs
        ]

    def get_openrouter_tools(self, *, domains: tuple[str, ...] = ("hardware", "cad")) -> List[Dict[str, Any]]:
        """Return OpenAI/OpenRouter tool definitions for the requested domains."""
        specs = [s for s in list(self._hardware_tools.values()) + list(self._robot_tools.values()) if s.domain in domains]
        return [
            {
                "type": "function",
                "function": {
                    "name": s.name,
                    "description": s.description,
                    "parameters": s.parameters_schema,
                },
            }
            for s in specs
        ]

    def execute_hardware_tool(
        self,
        name: str,
        args: Dict[str, Any],
        project: Dict[str, Any],
        *,
        actor: str = "ai_copilot",
        lease_id: Optional[str] = None,
        estop_active: bool = False,
    ) -> Dict[str, Any]:
        """Execute a registered Hardware/CAD tool with PolicyGate & ERC guardrails."""
        t0 = time.perf_counter()
        spec = self._hardware_tools.get(name)
        proj_copy = copy.deepcopy(project)
        pid = str(proj_copy.get("id") or "")

        if spec is None or spec.handler is None:
            return {
                "ok": False,
                "tool": name,
                "decision": "deny",
                "risk_tier": "read",
                "requires_approval": False,
                "pending_approval": None,
                "summary": f"Unknown tool '{name}'.",
                "duration_ms": 0.0,
                "project": proj_copy,
                "client_action": None,
            }

        # Pre-flight electrical ERC check for pin-mutating tools
        electrical_verdict: Optional[Dict[str, Any]] = None
        board_id = str(proj_copy.get("board_id") or "microbit_v2")
        atts = list(proj_copy.get("attachments") or [])
        if name == "add_part":
            part_spec = _match_accessory(str(args.get("part") or ""))
            if not part_spec:
                return {
                    "ok": False,
                    "tool": name,
                    "decision": "deny",
                    "risk_tier": spec.risk_tier,
                    "requires_approval": False,
                    "pending_approval": None,
                    "summary": f"Unknown component '{args.get('part')}'.",
                    "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "project": proj_copy,
                    "client_action": None,
                }
            bdef = (part_spec.get("default_pins_by_board") or {}).get(board_id) or {}
            target_pin = str(args.get("pin") or bdef.get("pin") or part_spec["default_pin"]).upper()
            electrical_verdict = evaluate_interface_connection(
                board_id=board_id,
                accessory_id=part_spec["id"],
                target_pin=target_pin,
                existing_attachments=atts,
            )
            args = {**args, "_matched_spec": part_spec, "_resolved_pin": target_pin, "_verdict": electrical_verdict}
        elif name == "wire_pin":
            att = _match_attachment(atts, str(args.get("part") or ""))
            if not att:
                return {
                    "ok": False,
                    "tool": name,
                    "decision": "deny",
                    "risk_tier": spec.risk_tier,
                    "requires_approval": False,
                    "pending_approval": None,
                    "summary": f"Placed part '{args.get('part')}' not found.",
                    "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "project": proj_copy,
                    "client_action": None,
                }
            target_pin = str(args.get("pin") or "").upper()
            electrical_verdict = evaluate_interface_connection(
                board_id=board_id,
                accessory_id=str(att.get("accessory_id")),
                target_pin=target_pin,
                existing_attachments=atts,
                attachment_id=str(att.get("id")),
            )
            args = {**args, "_att_id": att.get("id"), "_resolved_pin": target_pin, "_verdict": electrical_verdict}

        gate = self.policy_gate.evaluate(
            name,
            spec.risk_tier,
            actor=actor,
            project_id=pid or None,
            resource_id=pid or None,
            lease_id=lease_id,
            electrical_verdict=electrical_verdict,
            estop_active=estop_active,
            args_summary=f"{name}({', '.join(f'{k}={v}' for k, v in args.items() if not k.startswith('_'))})",
        )
        if not gate["allowed"]:
            pending = (
                {
                    "tool": name,
                    "risk_tier": spec.risk_tier,
                    "scope": gate["suggested_scope"],
                    "ttl_seconds": gate["suggested_ttl_seconds"],
                    "resource_id": pid or None,
                    "reason": " ".join(gate["reasons"]),
                }
                if gate["requires_approval"]
                else None
            )
            return {
                "ok": False,
                "tool": name,
                "decision": gate["decision"],
                "risk_tier": spec.risk_tier,
                "requires_approval": gate["requires_approval"],
                "pending_approval": pending,
                "summary": " ".join(gate["reasons"]) or f"{name} blocked by PolicyGate.",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
                "project": proj_copy,
                "client_action": None,
                "audit_event_id": gate["audit_event_id"],
            }

        res = spec.handler(args, proj_copy)
        return {
            "ok": bool(res.get("ok", True)),
            "tool": name,
            "decision": gate["decision"],
            "risk_tier": spec.risk_tier,
            "requires_approval": False,
            "pending_approval": None,
            "summary": str(res.get("summary") or f"Executed {name}"),
            "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
            "project": proj_copy,
            "client_action": res.get("client_action"),
            "data": res.get("data"),
            "audit_event_id": gate["audit_event_id"],
        }

    # --- Tool Handlers ---

    def _tool_add_part(self, args: Dict[str, Any], project: Dict[str, Any]) -> Dict[str, Any]:
        spec = args["_matched_spec"]
        pin = args["_resolved_pin"]
        verdict = args["_verdict"]
        board_id = str(project.get("board_id") or "microbit_v2")
        atts = list(project.get("attachments") or [])
        pos = args.get("position_mm")
        if not (isinstance(pos, list) and len(pos) >= 3):
            pos = default_attachment_position_mm(len(atts), len(atts) + 1, board_id)
        bdef = (spec.get("default_pins_by_board") or {}).get(board_id) or {}
        atts.append(
            {
                "id": f"att_{uuid.uuid4().hex[:6]}",
                "accessory_id": spec["id"],
                "label": spec["name"],
                "pin": pin,
                "secondary_pin": verdict.get("auto_secondary_pin") or bdef.get("secondary_pin") or spec.get("secondary_pin"),
                "position_mm": [round(float(pos[0]), 2), round(float(pos[1]), 2), round(float(pos[2]), 2)],
                "rotation_deg": [0.0, 0.0, 0.0],
            }
        )
        project["attachments"] = atts
        return {"ok": True, "summary": f"Placed {spec['name']} on {pin} @ {atts[-1]['position_mm']} mm."}

    def _tool_wire_pin(self, args: Dict[str, Any], project: Dict[str, Any]) -> Dict[str, Any]:
        att_id = args["_att_id"]
        pin = args["_resolved_pin"]
        verdict = args["_verdict"]
        for att in project.get("attachments") or []:
            if att.get("id") == att_id:
                att["pin"] = pin
                if verdict.get("auto_secondary_pin"):
                    att["secondary_pin"] = verdict["auto_secondary_pin"]
                return {"ok": True, "summary": f"Wired {att['label']} to {pin}."}
        return {"ok": False, "summary": "Attachment not found."}

    def _tool_move_part(self, args: Dict[str, Any], project: Dict[str, Any]) -> Dict[str, Any]:
        atts = list(project.get("attachments") or [])
        att = _match_attachment(atts, str(args.get("part") or ""))
        if not att:
            return {"ok": False, "summary": f"No placed part matching '{args.get('part')}'."}
        old_pos = att.get("position_mm") or [0.0, -34.0, 0.0]
        nx = round(float(args["x_mm"]), 2)
        ny = round(float(args["y_mm"]), 2)
        nz = round(float(args["z_mm"]), 2) if args.get("z_mm") is not None else float(old_pos[2])
        dx = nx - float(old_pos[0])
        dy = ny - float(old_pos[1])
        att["position_mm"] = [nx, ny, nz]
        att.setdefault("rotation_deg", [0.0, 0.0, 0.0])

        # Parametric Port Cutout Auto-Tracking
        cad_doc = sanitize_cad_document(project.get("cad_document"))
        shifted = 0
        for feat in cad_doc["features"]:
            if feat.get("linked_attachment_id") == att.get("id"):
                fp = feat.get("position_mm") or [0.0, 0.0, 0.0]
                feat["position_mm"] = [round(float(fp[0]) + dx, 2), round(float(fp[1]) + dy, 2), float(fp[2])]
                shifted += 1
        if shifted:
            project["cad_document"] = cad_doc
        return {
            "ok": True,
            "summary": f"Moved {att['label']} to [{nx}, {ny}, {nz}] mm" + (f" (shifted {shifted} linked cutout)" if shifted else "."),
            "client_action": "refresh_cad" if shifted else None,
        }

    def _tool_remove_part(self, args: Dict[str, Any], project: Dict[str, Any]) -> Dict[str, Any]:
        atts = list(project.get("attachments") or [])
        att = _match_attachment(atts, str(args.get("part") or ""))
        if not att:
            return {"ok": False, "summary": f"No placed part matching '{args.get('part')}'."}
        project["attachments"] = [a for a in atts if a.get("id") != att.get("id")]
        return {"ok": True, "summary": f"Removed {att['label']} from canvas."}

    def _tool_build_pro_case(self, args: Dict[str, Any], project: Dict[str, Any]) -> Dict[str, Any]:
        cad_doc = sanitize_cad_document(project.get("cad_document"))
        mat_id = str(args.get("material_id") or cad_doc["material_id"]).lower().replace("-", "_")
        if mat_id in PRINT_MATERIALS:
            cad_doc["material_id"] = mat_id
        feats = build_pro_hardware_case_features(
            board_id=str(project.get("board_id") or "microbit_v2"),
            attachments=project.get("attachments") or [],
            material_id=cad_doc["material_id"],
        )
        if args.get("include_vents") is False:
            feats = [f for f in feats if f.get("kind") != "vent_grille_array"]
        if args.get("include_bosses") is False:
            feats = [f for f in feats if f.get("kind") != "heat_set_boss"]
        cad_doc["features"] = feats
        project["cad_document"] = cad_doc
        return {
            "ok": True,
            "summary": f"Generated CSG Pro-Case ({len(feats)} features, material={cad_doc['material_id']}).",
            "client_action": "refresh_cad",
        }

    def _tool_add_cad_feature(self, args: Dict[str, Any], project: Dict[str, Any]) -> Dict[str, Any]:
        cad_doc = sanitize_cad_document(project.get("cad_document"))
        feat = {
            "id": f"ft_{uuid.uuid4().hex[:6]}",
            "name": str(args.get("name") or f"AI {args.get('kind', 'box')}"),
            "kind": str(args.get("kind") or "box"),
            "operation": str(args.get("operation") or "join"),
            "enabled": True,
            "size_mm": args.get("size_mm") or [20.0, 20.0, 10.0],
            "position_mm": args.get("position_mm") or [0.0, 0.0, 4.0],
            "rotation_deg": [0.0, 0.0, 0.0],
            "wall_mm": 2.4,
            "corner_radius_mm": 2.0,
        }
        cad_doc["features"].append(feat)
        cad_doc = sanitize_cad_document(cad_doc)
        project["cad_document"] = cad_doc
        return {
            "ok": True,
            "summary": f"Added CAD {feat['operation'].upper()} '{feat['name']}' ({feat['kind']}).",
            "client_action": "refresh_cad",
        }

    def _tool_toggle_split_lid(self, args: Dict[str, Any], project: Dict[str, Any]) -> Dict[str, Any]:
        cad_doc = sanitize_cad_document(project.get("cad_document"))
        cad_doc["split_lid_enabled"] = bool(args.get("enabled", True))
        if args.get("split_z_mm") is not None:
            cad_doc["split_z_mm"] = round(max(6.0, min(180.0, float(args["split_z_mm"]))), 1)
        if args.get("lid_explode_mm") is not None:
            cad_doc["lid_explode_mm"] = round(max(0.0, min(80.0, float(args["lid_explode_mm"]))), 1)
        project["cad_document"] = cad_doc
        return {
            "ok": True,
            "summary": f"Split-Lid {'ON' if cad_doc['split_lid_enabled'] else 'OFF'} (split_z={cad_doc['split_z_mm']} mm).",
            "client_action": "refresh_cad",
        }

    def _tool_set_material(self, args: Dict[str, Any], project: Dict[str, Any]) -> Dict[str, Any]:
        req = str(args.get("material_id") or "petg").lower().replace("-", "_")
        if req not in PRINT_MATERIALS:
            return {"ok": False, "summary": f"Unknown material '{req}'. Options: {', '.join(PRINT_MATERIALS)}"}
        cad_doc = sanitize_cad_document(project.get("cad_document"))
        cad_doc["material_id"] = req
        project["cad_document"] = cad_doc
        mat = get_material(req)
        return {
            "ok": True,
            "summary": f"Switched material to {mat['name']} (min_wall={mat['min_wall_mm']} mm).",
            "client_action": "refresh_cad",
        }

    def _tool_check_collisions(self, args: Dict[str, Any], project: Dict[str, Any]) -> Dict[str, Any]:
        clearance = max(0.0, min(5.0, float(args.get("clearance_mm", 0.0))))
        rep = check_cad_collisions(project, clearance_mm=clearance)
        msg = (
            f"0 collisions across {rep['clear_count']} parts."
            if rep["ok"]
            else f"{rep['collision_count']} collision(s), total {rep['total_overlap_mm3']} mm³."
        )
        return {"ok": True, "summary": msg, "data": rep}

    def _tool_auto_clear_collisions(self, args: Dict[str, Any], project: Dict[str, Any]) -> Dict[str, Any]:
        res = auto_clear_cad_collisions(project)
        project["cad_document"] = res["cad_document"]
        return {
            "ok": True,
            "summary": f"Carved {len(res['added_cuts'])} clearance pocket(s); remaining collisions={res['after']['collision_count']}.",
            "data": res["after"],
            "client_action": "refresh_cad",
        }

    def _tool_create_custom_part(self, args: Dict[str, Any], project: Dict[str, Any]) -> Dict[str, Any]:
        spec = add_custom_component(args)
        return {"ok": True, "summary": f"Created custom part '{spec['name']}' ({spec['dimensions_mm']} mm).", "data": spec}

    def _tool_research_web(self, args: Dict[str, Any], project: Dict[str, Any]) -> Dict[str, Any]:
        from src.microbit.web_research import synthesize_deterministic_research

        query = str(args.get("query") or "").strip()
        focus = str(args.get("focus") or "auto")
        board_id = str(project.get("board_id") or "microbit_v2")
        rep = synthesize_deterministic_research(query, board_id, [], mode=focus)
        return {
            "ok": True,
            "summary": f"Researched '{query}' ({len(rep.get('discovered_components') or [])} module spec(s)).",
            "data": rep,
        }

    def _tool_request_deploy(self, args: Dict[str, Any], project: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "ok": True,
            "summary": "Authorized deployment request ready to flash connected controller.",
            "client_action": "deploy",
        }
