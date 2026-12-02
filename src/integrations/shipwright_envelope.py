"""Canonical ``hardware.envelope/v2`` serializer, sync validator, and live economics calculator."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional

from src.integrations.shipwright_auth import project_belongs_to_workspace
from src.microbit.cad_kernel import check_cad_collisions, evaluate_cad_document
from src.microbit.catalog import ACCESSORY_BY_ID, BOARD_PROFILES, validate_project_wiring
from src.microbit.prototype_pack import (
    _ACCESSORY_POWER_AND_COST,
    _BOARD_POWER_AND_COST,
    build_prototype_summary,
)

SCHEMA_VERSION = "hardware.envelope/v2"

SNAPMAKER_U1_TOOLHEAD_RECIPES: Dict[str, Dict[str, str]] = {
    "unit_a": {
        "T0": "PETG Peanut Brown (Chassis · 240C)",
        "T1": "PETG Cream (Embossed Mark & Stitch Trim)",
        "T2": "TPU 95A Black (40mm Speaker Gasket & Corner Bumpers)",
        "T3": "PVA (Sealed Baffle & USB-C Bridge Supports)",
    },
    "unit_b": {
        "T0": "PETG Peanut Brown (Saddle A1 Tag Body)",
        "T1": "PETG Cream (0.4mm Flush Stitch & MK1 Inlay)",
        "T2": "TPU 95A Black (Strap Collar & Dust Lip)",
        "T3": "PVA (Bayonet & Steel Cable Eyelet Supports)",
    },
    "weekend_puck": {
        "T0": "PLA+ Matte (Puck Shell · 210C)",
        "T1": "PLA+ Accent (On/Off/Vol Icon & Badge)",
        "T2": "TPU 95A (Perimeter Impact Bumper & Strap Keepers)",
        "T3": "PETG Breakaway (AA Bay Interior Supports)",
    },
}


def _canonical_sha256(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _infer_toolhead_map(project: Dict[str, Any]) -> Dict[str, str]:
    cad_doc = dict(project.get("cad_document") or {})
    if isinstance(cad_doc.get("toolhead_map"), dict) and cad_doc["toolhead_map"]:
        return {str(k): str(v) for k, v in cad_doc["toolhead_map"].items()}
    name_l = str(project.get("name") or "").lower()
    fam = project.get("product_family") or {}
    role_l = str(fam.get("unit_role") or fam.get("unit_label") or fam.get("role") or "").lower()
    if "puck" in name_l:
        return dict(SNAPMAKER_U1_TOOLHEAD_RECIPES["weekend_puck"])
    if "unit b" in name_l or "unit b" in role_l or "sidekick" in name_l or "tag" in name_l:
        return dict(SNAPMAKER_U1_TOOLHEAD_RECIPES["unit_b"])
    return dict(SNAPMAKER_U1_TOOLHEAD_RECIPES["unit_a"])


def _unit_payload_from_project(project: Dict[str, Any]) -> Dict[str, Any]:
    """Build a single ``hardware.envelope/v2`` unit payload with live BOM & filament rollup.

    Args:
        project: Persisted hardware project dictionary from ``MicrobitProjectStore``.

    Returns:
        Canonical unit dictionary containing BOM, wiring, ERC, mechanics, behavior,
        and non-double-counted ``unit_cost_rollup`` figures.
    """
    board_id = str(project.get("board_id") or "xiao_esp32s3")
    board = BOARD_PROFILES.get(board_id) or {}
    attachments = list(project.get("attachments") or [])
    cad_doc = dict(project.get("cad_document") or {})
    enclosure_cfg = dict(project.get("enclosure_config") or {})

    wiring = dict(project.get("wiring") or {})
    if not wiring:
        wiring = validate_project_wiring(attachments, board_id=board_id)

    summary = build_prototype_summary(project)
    summary_bom = dict(summary.get("bom") or {})
    summary_bom_items: List[Dict[str, Any]] = list(summary_bom.get("items") or [])

    controller_row = next(
        (
            item
            for item in summary_bom_items
            if str(item.get("item_id") or "") == "ELEC-00"
            or str(item.get("category") or "").strip().lower() == "controller"
        ),
        None,
    )
    if controller_row is not None and (
        controller_row.get("unit_cost_usd") is not None
        or controller_row.get("total_cost_usd") is not None
    ):
        mcu_cost_usd = float(
            controller_row.get("unit_cost_usd")
            if controller_row.get("unit_cost_usd") is not None
            else controller_row.get("total_cost_usd")
        )
    else:
        mcu_cost_usd = float((_BOARD_POWER_AND_COST.get(board_id) or {}).get("unit_cost_usd") or 0.0)

    bom_items: List[Dict[str, Any]] = []
    if board:
        bom_items.append(
            {
                "item_id": board_id,
                "name": board.get("name", board_id),
                "role": "mcu",
                "qty": 1,
                "cost_usd": round(mcu_cost_usd, 2),
                "dims_mm": list(board.get("dimensions_mm") or [21.0, 17.8, 7.2]),
                "in_stock": bool(board.get("in_stock", False)),
                "claim_ids": [],
            }
        )

    for att in attachments:
        acc_id = str(att.get("accessory_id") or "")
        spec = ACCESSORY_BY_ID.get(acc_id) or {}
        acc_cost_raw = spec.get("unit_cost_usd")
        if acc_cost_raw is None:
            acc_cost_raw = (_ACCESSORY_POWER_AND_COST.get(acc_id) or {}).get("unit_cost_usd")
        bom_items.append(
            {
                "item_id": acc_id,
                "name": str(att.get("label") or spec.get("name") or acc_id),
                "role": str(spec.get("category") or "module"),
                "qty": 1,
                "cost_usd": round(float(acc_cost_raw or 0.0), 2),
                "dims_mm": list(spec.get("dimensions_mm") or [20.0, 15.0, 6.0]),
                "in_stock": bool(spec.get("in_stock", False)),
                "claim_ids": [],
            }
        )

    wiring_list = [
        {
            "att_id": str(att.get("id") or ""),
            "accessory_id": str(att.get("accessory_id") or ""),
            "pin": str(att.get("pin") or ""),
            "secondary_pin": att.get("secondary_pin"),
            "bus": str((ACCESSORY_BY_ID.get(str(att.get("accessory_id") or "")) or {}).get("protocol") or "GPIO"),
            "erc": "permit" if wiring.get("ok", True) else "conflict",
        }
        for att in attachments
    ]

    # Estimate enclosure outer bounds & filament grams cleanly via DFM / CSG doc or fallback config
    outer_dims = [
        float(enclosure_cfg.get("width_mm") or 54.0),
        float(enclosure_cfg.get("depth_mm") or 38.0),
        float(enclosure_cfg.get("height_mm") or 18.0),
    ]
    filament_g = 22.0
    dfm: Optional[Dict[str, Any]] = summary.get("dfm") if isinstance(summary.get("dfm"), dict) else None
    if dfm is not None:
        bbox = dfm.get("bounding_box_mm")
        if isinstance(bbox, list) and len(bbox) == 3:
            outer_dims = [round(float(bbox[0]), 2), round(float(bbox[1]), 2), round(float(bbox[2]), 2)]
        raw_mass = dfm.get("mass_g") if dfm.get("mass_g") is not None else dfm.get("estimated_filament_g")
        if raw_mass is not None and float(raw_mass) > 0:
            filament_g = float(raw_mass)
    elif any(f.get("enabled", True) for f in (cad_doc.get("features") or [])):
        try:
            mesh, eval_dfm, _ = evaluate_cad_document(cad_doc, board_id=board_id)
            dfm = eval_dfm
            if len(mesh.faces) > 0:
                ext = (mesh.bounds[1] - mesh.bounds[0]).tolist()
                outer_dims = [round(float(ext[0]), 2), round(float(ext[1]), 2), round(float(ext[2]), 2)]
            raw_mass = eval_dfm.get("mass_g") if eval_dfm.get("mass_g") is not None else eval_dfm.get("estimated_filament_g")
            if raw_mass is not None and float(raw_mass) > 0:
                filament_g = float(raw_mass)
        except Exception:
            pass

    col_report = check_cad_collisions(project)

    # Separate 3D-print filament row from hardware BOM rows so filament is never double-counted
    if summary_bom_items:
        print_rows = [
            item
            for item in summary_bom_items
            if str(item.get("category") or "").strip().lower() == "3d print"
            or str(item.get("item_id") or "").strip().upper() == "CAD-01"
        ]
        non_print_rows = [item for item in summary_bom_items if item not in print_rows]
        prototype_bom_usd = round(
            sum(float(item.get("total_cost_usd") or 0.0) for item in non_print_rows),
            2,
        )
        print_bom_usd = round(
            sum(float(item.get("total_cost_usd") or 0.0) for item in print_rows),
            2,
        )
    else:
        print_rows = []
        print_bom_usd = 0.0
        raw_total = summary_bom.get("total_cost_usd")
        if raw_total is not None:
            prototype_bom_usd = round(float(raw_total), 2)
        else:
            prototype_bom_usd = round(
                sum(float(item.get("cost_usd") or 0.0) * float(item.get("qty") or 1) for item in bom_items),
                2,
            )

    if print_rows:
        filament_cost_usd = print_bom_usd
    elif isinstance(dfm, dict) and dfm.get("estimated_cost_usd") is not None:
        filament_cost_usd = round(float(dfm["estimated_cost_usd"]), 2)
    else:
        filament_cost_usd = round(filament_g * 0.025, 2)

    total_prototype_unit_usd = round(prototype_bom_usd + filament_cost_usd, 2)

    fam = project.get("product_family") or {}
    raw_unit_id = str(fam.get("unit_role") or fam.get("unit_label") or fam.get("role") or project.get("id") or "unit_1")
    return {
        "unit_id": raw_unit_id.lower().replace(" ", "_"),
        "project_id": str(project.get("id") or ""),
        "name": str(project.get("name") or ""),
        "board_id": board_id,
        "product_family": dict(project.get("product_family") or {}),
        "bom": bom_items,
        "wiring": wiring_list,
        "erc": {
            "ok": bool(wiring.get("ok", True)),
            "conflicts": list(wiring.get("conflicts") or []),
            "warnings": list(wiring.get("warnings") or []),
        },
        "mechanics": {
            "printer_id": str(cad_doc.get("printer_id") or "snapmaker_u1"),
            "outer_dims_mm": outer_dims,
            "estimated_filament_g": round(filament_g, 2),
            "filament_cost_usd": filament_cost_usd,
            "collision_count": int(col_report.get("collision_count", 0) or 0),
            "enclosure_config": enclosure_cfg,
            "cad_document": cad_doc,
            "toolhead_map": _infer_toolhead_map(project),
        },
        "behavior": {
            "sim_rules": list(project.get("sim_rules") or []),
            "code_sha256": _canonical_sha256(project.get("code") or ""),
        },
        "unit_cost_rollup": {
            "prototype_bom_usd": prototype_bom_usd,
            "filament_cost_usd": filament_cost_usd,
            "total_prototype_unit_usd": total_prototype_unit_usd,
            "fba_small_standard_compliant": min(outer_dims) <= 19.0,
        },
    }


def _collect_family_projects(
    store: Any,
    project_id: str,
    include_siblings: bool,
    workspace_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    primary = store.get_project(project_id)
    if primary is None:
        return []
    if workspace_id is not None and not project_belongs_to_workspace(primary, workspace_id):
        raise PermissionError(f"Cross-tenant access denied for project: {project_id}")
    if not include_siblings:
        return [primary]

    fam = dict(primary.get("product_family") or {})
    sibling_ids = [str(s) for s in fam.get("sibling_project_ids") or [] if str(s)]
    family_id = str(fam.get("family_id") or "").strip()

    ordered: List[Dict[str, Any]] = [primary]
    seen = {str(primary.get("id") or "")}

    for sid in sibling_ids:
        if sid in seen:
            continue
        sib = store.get_project(sid)
        if sib is not None and project_belongs_to_workspace(sib, workspace_id):
            ordered.append(sib)
            seen.add(sid)

    if family_id:
        for cand in store.list_projects():
            cid = str(cand.get("id") or "")
            if cid in seen:
                continue
            if not project_belongs_to_workspace(cand, workspace_id):
                continue
            cfam = dict(cand.get("product_family") or {})
            if str(cfam.get("family_id") or "").strip() == family_id:
                ordered.append(cand)
                seen.add(cid)

    return ordered


def build_hardware_envelope_v2(
    store: Any,
    project_id: str,
    *,
    revision_seq: Optional[int] = None,
    source: str = "twinscan",
    include_siblings: bool = True,
    workspace_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Serialize one project or its linked multi-unit family into ``hardware.envelope/v2``.

    Args:
        store: Active ``MicrobitProjectStore`` holding persisted projects.
        project_id: Primary project ID to export.
        revision_seq: Optional monotonic sequence number override.
        source: Origin service tag (``twinscan`` or ``shipwright``).
        include_siblings: Whether to include sibling units sharing ``product_family``.
        workspace_id: Optional verified tenant workspace ID for strict multi-tenant scoping.

    Returns:
        Canonical ``hardware.envelope/v2`` JSON dictionary.

    Raises:
        KeyError: If ``project_id`` is not found in ``store``.
        PermissionError: If ``workspace_id`` does not own ``project_id``.
    """
    projects = _collect_family_projects(
        store,
        project_id,
        include_siblings=include_siblings,
        workspace_id=workspace_id,
    )
    if not projects:
        raise KeyError(f"Project not found: {project_id}")

    primary = projects[0]
    fam = dict(primary.get("product_family") or {})
    family_id = str(fam.get("family_id") or f"fam_{primary.get('id', 'default')}")
    family_name = str(fam.get("family_name") or primary.get("name") or "TwinScan Hardware Family")
    units = [_unit_payload_from_project(p) for p in projects]

    max_stored_seq = max(int(p.get("shipwright_revision_seq") or 1) for p in projects)
    seq = int(revision_seq) if revision_seq is not None else max_stored_seq
    sha = _canonical_sha256(units)

    total_proto_usd = round(sum(u["unit_cost_rollup"]["total_prototype_unit_usd"] for u in units), 2)
    total_filament_g = round(sum(u["mechanics"]["estimated_filament_g"] for u in units), 2)
    decisions = [
        {
            "id": f"dec_mcu_{idx + 1}",
            "topic": "mcu",
            "unit_id": u["unit_id"],
            "choice": u["board_id"],
            "status": "locked",
        }
        for idx, u in enumerate(units)
    ]

    out: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "family_id": family_id,
        "family_name": family_name,
        "workspace_id": primary.get("workspace_id") or workspace_id,
        "revision": {"seq": seq, "sha256": sha, "source": source},
        "decisions": decisions,
        "units": units,
        "economics": {
            "total_prototype_cost_usd": total_proto_usd,
            "total_filament_g": total_filament_g,
            "recommended_printer": "snapmaker_u1",
            "sku_ladder": [
                {"sku": "Baggage Tag (Robotic Solo)", "retail_usd": 24.99, "cogs_1k_usd": 6.50, "dtc_margin_pct": 74.0},
                {"sku": "Carry-On Pro (Studio Voice)", "retail_usd": 49.99, "cogs_1k_usd": 14.50, "dtc_margin_pct": 71.0},
                {"sku": "The Pro Duo (Carry-On + Tag)", "retail_usd": 64.99, "cogs_1k_usd": 21.00, "dtc_margin_pct": 68.0},
            ],
        },
        "claims": list(fam.get("claims") or []),
    }
    link_proto = primary.get("device_link_protocol") or fam.get("device_link_protocol")
    if isinstance(link_proto, dict) and link_proto:
        out["device_link_protocol"] = dict(link_proto)
    return out


def sync_hardware_envelope_v2(
    store: Any,
    envelope: Dict[str, Any],
    *,
    force: bool = False,
    workspace_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Validate and apply an incoming ``hardware.envelope/v2`` payload with optimistic locking.

    Args:
        store: Active ``MicrobitProjectStore``.
        envelope: Incoming ``hardware.envelope/v2`` payload from Shipwright.
        force: Bypass monotonic ``revision.seq`` conflict rejection when ``True``.
        workspace_id: Optional verified tenant workspace ID enforced on updates and stamped
            onto synced/created projects.

    Returns:
        Dictionary with ``ok``, ``conflict``, ``updated_project_ids``, and reconciled ``envelope``.

    Raises:
        ValueError: If schema version or units are invalid.
        PermissionError: If any targeted project belongs to a different tenant workspace.
    """
    if str(envelope.get("schema_version") or "") != SCHEMA_VERSION:
        raise ValueError(f"Unsupported schema_version: expected {SCHEMA_VERSION!r}.")
    units = list(envelope.get("units") or [])
    if not units:
        raise ValueError("Envelope contains no units to sync.")

    revision = dict(envelope.get("revision") or {})
    incoming_seq = int(revision.get("seq") or 1)

    for u in units:
        pid = str(u.get("project_id") or "").strip()
        if pid:
            existing = store.get_project(pid)
            if existing is not None:
                if workspace_id is not None and not project_belongs_to_workspace(existing, workspace_id):
                    raise PermissionError(f"Cross-tenant sync denied for project: {pid}")
                if not force:
                    stored_seq = int(existing.get("shipwright_revision_seq") or 0)
                    if incoming_seq < stored_seq:
                        return {
                            "ok": False,
                            "conflict": True,
                            "detail": f"Stale revision seq {incoming_seq} < stored {stored_seq} for project {pid}.",
                            "stored_seq": stored_seq,
                        }

    updated_ids: List[str] = []
    next_seq = max(1, incoming_seq)
    family_id = str(envelope.get("family_id") or "")
    family_name = str(envelope.get("family_name") or "")
    envelope_link_proto = envelope.get("device_link_protocol")

    for u in units:
        pid = str(u.get("project_id") or "").strip()
        existing = store.get_project(pid) if pid else None
        mechanics = dict(u.get("mechanics") or {})
        behavior = dict(u.get("behavior") or {})
        prod_family = dict(u.get("product_family") or {})
        if family_id and not prod_family.get("family_id"):
            prod_family["family_id"] = family_id
        if family_name and not prod_family.get("family_name"):
            prod_family["family_name"] = family_name
        if isinstance(envelope_link_proto, dict) and envelope_link_proto and not prod_family.get("device_link_protocol"):
            prod_family["device_link_protocol"] = dict(envelope_link_proto)

        if existing is not None:
            patch = dict(existing)
            if u.get("name"):
                patch["name"] = str(u["name"])
            if u.get("board_id"):
                patch["board_id"] = str(u["board_id"])
            if prod_family:
                patch["product_family"] = prod_family
            if isinstance(mechanics.get("enclosure_config"), dict) and mechanics["enclosure_config"]:
                patch["enclosure_config"] = mechanics["enclosure_config"]
            if isinstance(mechanics.get("cad_document"), dict) and mechanics["cad_document"]:
                patch["cad_document"] = mechanics["cad_document"]
            if isinstance(behavior.get("sim_rules"), list):
                patch["sim_rules"] = behavior["sim_rules"]
            if workspace_id is not None:
                patch["workspace_id"] = workspace_id
            patch["shipwright_revision_seq"] = next_seq
            saved = store.save_project(patch)
            updated_ids.append(saved["id"])
        else:
            attachments = [
                {
                    "id": w.get("att_id") or f"att_{idx + 1}",
                    "accessory_id": w.get("accessory_id"),
                    "label": w.get("accessory_id"),
                    "pin": w.get("pin") or "D1",
                    "secondary_pin": w.get("secondary_pin"),
                }
                for idx, w in enumerate(u.get("wiring") or [])
                if w.get("accessory_id")
            ]
            created = store.create_project(
                name=str(u.get("name") or u.get("unit_id") or "Shipwright Unit"),
                board_id=str(u.get("board_id") or "xiao_esp32s3"),
            )
            if attachments:
                created["attachments"] = attachments
            if isinstance(mechanics.get("enclosure_config"), dict) and mechanics["enclosure_config"]:
                created["enclosure_config"] = mechanics["enclosure_config"]
            if isinstance(mechanics.get("cad_document"), dict) and mechanics["cad_document"]:
                created["cad_document"] = mechanics["cad_document"]
            if isinstance(behavior.get("sim_rules"), list):
                created["sim_rules"] = behavior["sim_rules"]
            if prod_family:
                created["product_family"] = prod_family
            if workspace_id is not None:
                created["workspace_id"] = workspace_id
            created["shipwright_revision_seq"] = next_seq
            saved = store.save_project(created)
            updated_ids.append(saved["id"])

    reconciled = build_hardware_envelope_v2(
        store,
        updated_ids[0],
        revision_seq=next_seq,
        source="twinscan",
        include_siblings=True,
        workspace_id=workspace_id,
    )
    return {
        "ok": True,
        "conflict": False,
        "updated_project_ids": updated_ids,
        "envelope": reconciled,
    }
