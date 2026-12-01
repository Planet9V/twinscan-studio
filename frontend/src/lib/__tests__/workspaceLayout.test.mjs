import test from "node:test";
import assert from "node:assert/strict";

import {
  DOCK_BOUNDS,
  FLOATING_BOUNDS,
  bringPanelToFront,
  computeBoardCameraPreset,
  createDefaultWorkspaceLayout,
  deserializeWorkspaceLayout,
  moveFloatingPanel,
  resizeDockedPanel,
  resizeFloatingPanel,
  restoreMaximized,
  serializeWorkspaceLayout,
  setPanelMode,
  swapPanelDockSide,
  toggleCanvasMaximized,
} from "../workspaceLayout.ts";

test("test_default_presets_create_valid_layouts", () => {
  const split = createDefaultWorkspaceLayout("split_studio");
  assert.equal(split.preset, "split_studio");
  assert.equal(split.panels.parts.mode, "docked");
  assert.equal(split.panels.parts.dockSide, "left");
  assert.equal(split.panels.copilot.mode, "docked");
  assert.equal(split.panels.copilot.dockSide, "right");
  assert.equal(split.panels.workbench.mode, "minimized");

  const focus = createDefaultWorkspaceLayout("canvas_focus");
  assert.equal(focus.headerCompact, true);
  assert.equal(focus.panels.parts.mode, "minimized");
  assert.equal(focus.panels.copilot.mode, "minimized");
  assert.equal(focus.panels.workbench.mode, "minimized");

  const floating = createDefaultWorkspaceLayout("floating_hud");
  assert.equal(floating.panels.parts.mode, "floating");
  assert.equal(floating.panels.copilot.mode, "floating");
  assert.equal(floating.panels.workbench.mode, "minimized");
});

test("test_panel_mode_transitions_and_maximize_exclusivity", () => {
  let layout = createDefaultWorkspaceLayout("split_studio");
  layout = setPanelMode(layout, "parts", "floating");
  assert.equal(layout.panels.parts.mode, "floating");

  layout = setPanelMode(layout, "parts", "minimized");
  assert.equal(layout.panels.parts.mode, "minimized");

  layout = setPanelMode(layout, "parts", "maximized");
  assert.equal(layout.panels.parts.mode, "maximized");
  assert.equal(layout.canvasMaximized, false);

  layout = setPanelMode(layout, "copilot", "maximized");
  assert.equal(layout.panels.copilot.mode, "maximized");
  assert.equal(layout.panels.parts.mode, "docked");

  layout = toggleCanvasMaximized(layout);
  assert.equal(layout.canvasMaximized, true);
  assert.equal(layout.panels.copilot.mode, "docked");

  layout = restoreMaximized(layout);
  assert.equal(layout.canvasMaximized, false);
  assert.equal(layout.panels.copilot.mode, "docked");
});

test("test_swap_panel_dock_side", () => {
  let layout = createDefaultWorkspaceLayout("split_studio");
  layout = swapPanelDockSide(layout, "parts");
  assert.equal(layout.panels.parts.dockSide, "right");
  layout = swapPanelDockSide(layout, "copilot");
  assert.equal(layout.panels.copilot.dockSide, "left");
  layout = swapPanelDockSide(layout, "workbench");
  assert.equal(layout.panels.workbench.dockSide, "bottom");
  assert.equal(layout.panels.workbench.mode, "docked");
});

test("test_docked_resize_clamping", () => {
  let layout = createDefaultWorkspaceLayout("split_studio");
  layout = resizeDockedPanel(layout, "parts", 50);
  assert.equal(layout.panels.parts.dockedSizePx, DOCK_BOUNDS.side.min);
  layout = resizeDockedPanel(layout, "copilot", 999);
  assert.equal(layout.panels.copilot.dockedSizePx, DOCK_BOUNDS.side.max);
  layout = resizeDockedPanel(layout, "workbench", 80);
  assert.equal(layout.panels.workbench.dockedSizePx, DOCK_BOUNDS.bottom.min);
  layout = resizeDockedPanel(layout, "workbench", 900);
  assert.equal(layout.panels.workbench.dockedSizePx, DOCK_BOUNDS.bottom.max);
});

test("test_floating_move_and_resize_viewport_clamping", () => {
  const bounds = { containerWidth: 1000, containerHeight: 700 };
  let layout = createDefaultWorkspaceLayout("floating_hud");
  const initialZ = layout.panels.parts.zIndex;

  layout = moveFloatingPanel(layout, "parts", -120, -40, bounds);
  assert.equal(layout.panels.parts.floatingRect.x, 0);
  assert.equal(layout.panels.parts.floatingRect.y, 0);
  assert.ok(layout.panels.parts.zIndex > initialZ);

  layout = moveFloatingPanel(layout, "parts", 1400, 900, bounds);
  assert.equal(layout.panels.parts.floatingRect.x, bounds.containerWidth - FLOATING_BOUNDS.headerGrabMarginPx);
  assert.equal(layout.panels.parts.floatingRect.y, bounds.containerHeight - FLOATING_BOUNDS.headerGrabMarginPx);

  layout = resizeFloatingPanel(layout, "parts", 100, 100, bounds);
  assert.equal(layout.panels.parts.floatingRect.width, FLOATING_BOUNDS.minWidth);
  assert.equal(layout.panels.parts.floatingRect.height, FLOATING_BOUNDS.minHeight);

  const zBefore = layout.panels.copilot.zIndex;
  layout = bringPanelToFront(layout, "copilot");
  assert.ok(layout.panels.copilot.zIndex > zBefore);
});

test("test_serialization_roundtrip_and_corrupt_fallback", () => {
  let layout = createDefaultWorkspaceLayout("floating_hud");
  layout = resizeDockedPanel(layout, "parts", 345);
  const raw = serializeWorkspaceLayout(layout);
  const restored = deserializeWorkspaceLayout(raw);
  assert.equal(restored.preset, "floating_hud");
  assert.equal(restored.panels.parts.dockedSizePx, 345);
  assert.equal(restored.panels.parts.mode, "floating");

  const corrupt = deserializeWorkspaceLayout("{not-valid-json");
  assert.equal(corrupt.preset, "split_studio");
  const wrongVersion = deserializeWorkspaceLayout(JSON.stringify({ version: 99 }));
  assert.equal(wrongVersion.preset, "split_studio");
});

test("test_board_camera_presets_for_all_boards", () => {
  const boards = [
    "xiao_esp32s3",
    "xiao_esp32s3_sense",
    "xiao_mg24_sense",
    "xiao_nrf52840",
    "esp32_cam_ov2640",
    "microbit_v2",
    "rpi5_16gb",
    "rpi4_8gb",
    "puppypi_pro",
    "rpi_zero2w",
    "universal_pi",
  ];
  const views = ["iso", "top", "front", "back"];

  for (const b of boards) {
    for (const v of views) {
      const cam = computeBoardCameraPreset(b, v);
      assert.equal(cam.position.length, 3);
      assert.equal(cam.target.length, 3);
      assert.ok(cam.minDistance < cam.maxDistance);
    }
  }

  const xiao = computeBoardCameraPreset("xiao_mg24_sense", "iso");
  const mbit = computeBoardCameraPreset("microbit_v2", "iso");
  const puppy = computeBoardCameraPreset("puppypi_pro", "iso");
  assert.ok(xiao.minDistance <= 1.2);
  assert.ok(xiao.position[1] < mbit.position[1]);
  assert.ok(mbit.position[1] < puppy.position[1]);
});
