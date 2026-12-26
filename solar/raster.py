"""In-process SVG rasterization via librsvg + Cairo (ctypes) with rsvg-convert fallback."""

from __future__ import annotations

import ctypes
import re
import subprocess as sp
from ctypes import (
    CFUNCTYPE,
    POINTER,
    Structure,
    byref,
    c_char_p,
    c_double,
    c_int,
    c_size_t,
    c_ubyte,
    c_uint,
    c_void_p,
    string_at,
)
from functools import lru_cache

CAIRO_FORMAT_ARGB32 = 0
CAIRO_FORMAT_RGB24 = 1
CAIRO_OPERATOR_CLEAR = 0
CAIRO_OPERATOR_OVER = 2
CAIRO_STATUS_SUCCESS = 0

_SVG_TAG_RE = re.compile(rb"<svg\b[^>]*>", re.DOTALL)
_WIDTH_RE = re.compile(rb'\bwidth="([^"]+)"')
_HEIGHT_RE = re.compile(rb'\bheight="([^"]+)"')
_VIEWBOX_RE = re.compile(rb'\bviewBox="([^"]+)"')


class _RsvgRectangle(Structure):
  _fields_ = [
      ("x", c_double),
      ("y", c_double),
      ("width", c_double),
      ("height", c_double),
  ]


class _GError(Structure):
  _fields_ = [
      ("domain", c_uint),
      ("code", c_int),
      ("message", c_char_p),
  ]


_WRITE_FUNC = CFUNCTYPE(c_int, c_void_p, POINTER(c_ubyte), c_uint)


class _NativeLibs:
  def __init__(self) -> None:
    rsvg = ctypes.CDLL("librsvg-2.so.2")
    cairo = ctypes.CDLL("libcairo.so.2")
    gobj = ctypes.CDLL("libgobject-2.0.so.0")
    glib = ctypes.CDLL("libglib-2.0.so.0")

    rsvg.rsvg_handle_new_from_data.argtypes = [c_char_p, c_size_t, POINTER(POINTER(_GError))]
    rsvg.rsvg_handle_new_from_data.restype = c_void_p

    rsvg.rsvg_handle_get_intrinsic_size_in_pixels.argtypes = [c_void_p, POINTER(c_double), POINTER(c_double)]
    rsvg.rsvg_handle_get_intrinsic_size_in_pixels.restype = c_int

    rsvg.rsvg_handle_render_document.argtypes = [
        c_void_p,
        c_void_p,
        POINTER(_RsvgRectangle),
        POINTER(POINTER(_GError)),
    ]
    rsvg.rsvg_handle_render_document.restype = c_int

    cairo.cairo_image_surface_create.argtypes = [c_int, c_int, c_int]
    cairo.cairo_image_surface_create.restype = c_void_p
    cairo.cairo_image_surface_get_data.argtypes = [c_void_p]
    cairo.cairo_image_surface_get_data.restype = c_void_p
    cairo.cairo_image_surface_get_stride.argtypes = [c_void_p]
    cairo.cairo_image_surface_get_stride.restype = c_int
    cairo.cairo_surface_flush.argtypes = [c_void_p]
    cairo.cairo_surface_flush.restype = None
    cairo.cairo_surface_destroy.argtypes = [c_void_p]
    cairo.cairo_surface_destroy.restype = None
    cairo.cairo_surface_write_to_png_stream.argtypes = [c_void_p, _WRITE_FUNC, c_void_p]
    cairo.cairo_surface_write_to_png_stream.restype = c_int

    cairo.cairo_create.argtypes = [c_void_p]
    cairo.cairo_create.restype = c_void_p
    cairo.cairo_destroy.argtypes = [c_void_p]
    cairo.cairo_destroy.restype = None
    cairo.cairo_save.argtypes = [c_void_p]
    cairo.cairo_save.restype = None
    cairo.cairo_restore.argtypes = [c_void_p]
    cairo.cairo_restore.restype = None
    cairo.cairo_set_operator.argtypes = [c_void_p, c_int]
    cairo.cairo_set_operator.restype = None
    cairo.cairo_paint.argtypes = [c_void_p]
    cairo.cairo_paint.restype = None

    gobj.g_object_unref.argtypes = [c_void_p]
    gobj.g_object_unref.restype = None

    glib.g_error_free.argtypes = [POINTER(_GError)]
    glib.g_error_free.restype = None

    self.rsvg = rsvg
    self.cairo = cairo
    self.gobj = gobj
    self.glib = glib


@lru_cache(maxsize=1)
def _get_libs() -> _NativeLibs | None:
  try:
    return _NativeLibs()
  except OSError:
    return None


def has_native_rsvg() -> bool:
  """Return True if in-process librsvg + Cairo libraries loaded successfully."""
  return _get_libs() is not None


# Per-process reusable (surface, context) cache keyed by (cairo_fmt, width, height).
_SURFACE_CACHE: dict[tuple[int, int, int], tuple[c_void_p, c_void_p]] = {}


def _get_surface(libs: _NativeLibs, fmt: int, width: int, height: int) -> tuple[c_void_p, c_void_p]:
  key = (fmt, width, height)
  pair = _SURFACE_CACHE.get(key)
  if pair is None:
    if len(_SURFACE_CACHE) >= 6:
      for surf, cr in _SURFACE_CACHE.values():
        libs.cairo.cairo_destroy(cr)
        libs.cairo.cairo_surface_destroy(surf)
      _SURFACE_CACHE.clear()
    surf = libs.cairo.cairo_image_surface_create(fmt, width, height)
    if not surf:
      raise RuntimeError(f"cairo_image_surface_create failed for {width}x{height} fmt={fmt}")
    cr = libs.cairo.cairo_create(surf)
    if not cr:
      libs.cairo.cairo_surface_destroy(surf)
      raise RuntimeError(f"cairo_create failed for {width}x{height} fmt={fmt}")
    pair = (surf, cr)
    _SURFACE_CACHE[key] = pair
  return pair


def crop_svg_viewport(
    svg_bytes: bytes,
    x: int,
    y: int,
    vw: int,
    vh: int,
    out_w: int,
    out_h: int,
) -> bytes:
  """Rewrite the root <svg> width, height, and viewBox attributes in-place."""
  m = _SVG_TAG_RE.search(svg_bytes)
  if m is None:
    raise ValueError("Input does not contain a root <svg> tag")
  tag = m.group(0)
  for pat, repl in (
      (_WIDTH_RE, f'width="{out_w}"'.encode()),
      (_HEIGHT_RE, f'height="{out_h}"'.encode()),
      (_VIEWBOX_RE, f'viewBox="{x} {y} {vw} {vh}"'.encode()),
  ):
    if pat.search(tag):
      tag = pat.sub(repl, tag, count=1)
    else:
      tag = tag[:-1] + b" " + repl + b">"
  return svg_bytes[:m.start()] + tag + svg_bytes[m.end():]


def _parse_svg_px(raw: bytes | None) -> float | None:
  if not raw:
    return None
  s = raw.strip().decode("ascii", errors="ignore")
  if s.endswith("px"):
    s = s[:-2]
  try:
    v = float(s)
  except ValueError:
    return None
  return v if v > 0 else None


def _svg_dimensions(libs: _NativeLibs, handle: c_void_p, svg_bytes: bytes) -> tuple[float, float]:
  w_px = c_double(0.0)
  h_px = c_double(0.0)
  if libs.rsvg.rsvg_handle_get_intrinsic_size_in_pixels(handle, byref(w_px), byref(h_px)):
    if w_px.value > 0 and h_px.value > 0:
      return w_px.value, h_px.value
  m = _SVG_TAG_RE.search(svg_bytes)
  if m is not None:
    tag = m.group(0)
    wm = _WIDTH_RE.search(tag)
    hm = _HEIGHT_RE.search(tag)
    w = _parse_svg_px(wm.group(1) if wm else None)
    h = _parse_svg_px(hm.group(1) if hm else None)
    if w and h:
      return w, h
    vm = _VIEWBOX_RE.search(tag)
    if vm:
      parts = vm.group(1).split()
      if len(parts) == 4:
        try:
          vw, vh = float(parts[2]), float(parts[3])
          if vw > 0 and vh > 0:
            return vw, vh
        except ValueError:
          pass
  return 3840.0, 2160.0


def _render_to_surface(
    libs: _NativeLibs,
    svg_bytes: bytes,
    fmt: int,
    width: int | None,
    height: int | None,
) -> tuple[c_void_p, int, int]:
  err = POINTER(_GError)()
  handle = libs.rsvg.rsvg_handle_new_from_data(svg_bytes, len(svg_bytes), byref(err))
  if not handle:
    msg = err.contents.message.decode("utf-8", errors="replace") if err and err.contents.message else "unknown error"
    if err:
      libs.glib.g_error_free(err)
    raise RuntimeError(f"rsvg_handle_new_from_data failed: {msg}")
  try:
    if width is None or height is None:
      nat_w, nat_h = _svg_dimensions(libs, handle, svg_bytes)
      if width is None and height is None:
        out_w = max(1, int(round(nat_w)))
        out_h = max(1, int(round(nat_h)))
      elif width is not None:
        out_w = max(1, int(width))
        out_h = max(1, int(round(out_w * nat_h / nat_w)))
      else:
        out_h = max(1, int(height))
        out_w = max(1, int(round(out_h * nat_w / nat_h)))
    else:
      out_w = max(1, int(width))
      out_h = max(1, int(height))

    surf, cr = _get_surface(libs, fmt, out_w, out_h)
    libs.cairo.cairo_save(cr)
    libs.cairo.cairo_set_operator(cr, CAIRO_OPERATOR_CLEAR)
    libs.cairo.cairo_paint(cr)
    libs.cairo.cairo_set_operator(cr, CAIRO_OPERATOR_OVER)
    libs.cairo.cairo_restore(cr)

    rect = _RsvgRectangle(0.0, 0.0, float(out_w), float(out_h))
    ok = libs.rsvg.rsvg_handle_render_document(handle, cr, byref(rect), byref(err))
    if not ok:
      msg = err.contents.message.decode("utf-8", errors="replace") if err and err.contents.message else "unknown error"
      if err:
        libs.glib.g_error_free(err)
      raise RuntimeError(f"rsvg_handle_render_document failed: {msg}")
    libs.cairo.cairo_surface_flush(surf)
    return surf, out_w, out_h
  finally:
    libs.gobj.g_object_unref(handle)


def _rsvg_convert_png(svg_bytes: bytes, width: int | None = None, height: int | None = None) -> bytes:
  cmd = ["rsvg-convert"]
  if width is not None:
    cmd.extend(["-w", str(width)])
  if height is not None:
    cmd.extend(["-h", str(height)])
  return sp.check_output(cmd, input=svg_bytes)


def rasterize_svg_png(svg_bytes: bytes, width: int | None = None) -> bytes:
  """Render SVG bytes to PNG bytes using in-process librsvg/Cairo when available."""
  libs = _get_libs()
  if libs is None:
    return _rsvg_convert_png(svg_bytes, width=width)

  surf, _w, _h = _render_to_surface(libs, svg_bytes, CAIRO_FORMAT_ARGB32, width, None)
  chunks: list[bytes] = []

  def _writer(_closure: c_void_p, data: POINTER(c_ubyte), length: int) -> int:
    chunks.append(string_at(data, length))
    return CAIRO_STATUS_SUCCESS

  cb = _WRITE_FUNC(_writer)
  status = libs.cairo.cairo_surface_write_to_png_stream(surf, cb, None)
  if status != CAIRO_STATUS_SUCCESS:
    raise RuntimeError(f"cairo_surface_write_to_png_stream failed (status={status})")
  return b"".join(chunks)


def render_svg_raw_bgr0(svg_bytes: bytes, width: int, height: int) -> bytes:
  """Render SVG bytes into contiguous raw bgr0 (CAIRO_FORMAT_RGB24) pixels."""
  libs = _get_libs()
  if libs is None:
    png = _rsvg_convert_png(svg_bytes, width=width, height=height)
    return sp.check_output(
        [
            "ffmpeg", "-loglevel", "error",
            "-f", "image2pipe", "-c:v", "png", "-i", "-",
            "-f", "rawvideo", "-pix_fmt", "bgr0", "-",
        ],
        input=png,
    )

  surf, out_w, out_h = _render_to_surface(libs, svg_bytes, CAIRO_FORMAT_RGB24, width, height)
  data_ptr = libs.cairo.cairo_image_surface_get_data(surf)
  stride = libs.cairo.cairo_image_surface_get_stride(surf)
  row_bytes = out_w * 4
  if stride == row_bytes:
    return string_at(data_ptr, stride * out_h)
  raw = string_at(data_ptr, stride * out_h)
  return b"".join(raw[y * stride:y * stride + row_bytes] for y in range(out_h))
