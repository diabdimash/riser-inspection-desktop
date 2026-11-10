"""Fullscreen image viewer CSS — modal dialog with zoom in / zoom out,
fit / 100% buttons, draggable canvas. Distinct from .fs-thumb (which
lives with the filmstrip styles in _photo.py)."""

CSS = r"""
.fs-viewer {
  position: fixed;
  inset: 0;
  background: #000;
  display: flex;
  flex-direction: column;
  z-index: 9000;
}
.fs-toolbar {
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 52px;
  background: linear-gradient(180deg, rgba(0,0,0,0.7), rgba(0,0,0,0));
  display: flex;
  align-items: center;
  padding: 0 16px;
  gap: 8px;
  z-index: 10;
  pointer-events: none;
}
.fs-toolbar > * { pointer-events: auto; }
.fs-toolbar .fs-title {
  color: #cbd5e1;
  font-family: 'JetBrains Mono', monospace;
  font-size: 12.5px;
}
.fs-toolbar .fs-spacer { flex: 1; }
.fs-toolbar .fs-btn {
  background: rgba(15,23,42,0.6) !important;
  border: 1px solid rgba(255,255,255,0.14) !important;
  color: #e2e8f0 !important;
  border-radius: 6px !important;
  padding: 6px 10px !important;
  font-size: 12px !important;
  height: 32px !important; min-height: 32px !important;
  cursor: pointer;
  display: inline-flex !important; align-items: center; gap: 6px;
  font-family: inherit !important;
  white-space: nowrap;
}
.fs-toolbar .fs-btn:hover { background: rgba(15,23,42,0.9) !important; }
.fs-toolbar .fs-zoom-label {
  color: #cbd5e1;
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  min-width: 56px;
  text-align: center;
}
.fs-canvas {
  flex: 1;
  overflow: auto;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #000;
  cursor: grab;
}
.fs-canvas.dragging { cursor: grabbing; }
.fs-canvas img {
  display: block;
  user-select: none;
  -webkit-user-drag: none;
  transition: width 0.15s ease, height 0.15s ease;
}

/* Photo info bar — horizontal row of pills with subtle dividers + icons */
"""
