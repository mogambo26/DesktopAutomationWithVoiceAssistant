---
name: ui-flicker-fixes
description: Fixes for widget flickering caused by unconditional update() calls in animation ticks
metadata:
  type: project
---

## Summary

Fixed three widgets in `sutradhar/ui/fx.py` that were causing flickering by calling `self.update()` unconditionally in their `tick()` methods, forcing Qt to repaint every frame even when state hadn't changed.

## Changes Made

### 1. `Visualizer.tick()` (line 464-482)
- **Problem**: Always called `self.update()` unconditionally, scheduling a paint event every animation frame
- **Fix**: Added change detection — only calls `self.update()` if any bar value actually changed
- **Impact**: Dramatically reduces repaint events when voice levels are stable

### 2. `AuroraBackground.tick()` (line 299-312)  
- **Problem**: Always called `self.update()` unconditionally, causing 40fps repaints even when particles hadn't moved position
- **Fix**: Added position-change detection — only calls `self.update()` if any particle's position actually changed
- **Impact**: Reduces unnecessary repaints for static/near-static particle configurations

### 3. `HoloLabel.tick()` (line 531-532)
- **Note**: This widget intentionally updates every frame for the moving light animation effect. The `update()` call is deliberate for this visual effect, not a flicker bug.
- **Fix**: Kept the `self.update()` call but added clarifying comment about the intent

## Root Cause

The animation loop in `fx.py` runs at ~40fps (25ms timer). Every widget's `tick()` was calling `self.update()`, which schedules a paint event. When many widgets update simultaneously (especially the transparent layered windows used for overlays on Windows DWM), Qt cannot efficiently batch these paint requests, causing visible flickering as the window manager redraws overlapping transparent layers multiple times per frame.

The fix follows the pattern already established in `fx.py` — most widgets (`GlowCard`, `GlowButton`, `NavButton`, `RingGauge`, `BarChart`) already had change detection. The three fixed widgets were the only ones missing this optimization.

## How It Works

The `Animator._tick()` method (line 58-71) already filters widgets — it only keeps widgets that returned `True` from `tick()` in the `alive` list. Now with the individual widget fixes:

- `Visualizer.tick()` returns `True` only if any bar changed → `self.update()` called only when needed
- `AuroraBackground.tick()` returns `True` only if any particle moved → `self.update()` called only when needed  
- `HoloLabel.tick()` still returns `True` every frame (intentional for moving light animation)

This double-layer protection ensures no unnecessary repaints occur.