"""
Soothing Purr - plays a synthesized cat purring sound when you hold Shift.

Hold Shift to purr. Close the window or press Escape to quit.

Dependencies: pip install numpy pygame pyobjc-framework-Cocoa
"""

import sys
import time
import threading

import numpy as np
import pygame

# ---------------------------------------------------------------------------
# Trackpad pressure detection (two strategies)
#
# 1. MultitouchSupport.framework (private API) — gives real pressure values
#    for any finger touch, but needs Input Monitoring permission.  Works best
#    when the app is built as a .app bundle.
#
# 2. NSEvent local monitor (pyobjc) — fallback.  Detects mouse-move as
#    "touching" and gives Force Touch pressure on click/drag, but cannot
#    distinguish light-touch pressure without a click.
# ---------------------------------------------------------------------------
_touch_pressure = 0.0
_touching = False

# --------------- Strategy 1: MultitouchSupport.framework -------------------
_mt_available = False
_mt_active = False

try:
    import ctypes
    import ctypes.util

    _MT = ctypes.CDLL(
        "/System/Library/PrivateFrameworks/"
        "MultitouchSupport.framework/MultitouchSupport"
    )
    _CF = ctypes.CDLL(ctypes.util.find_library("CoreFoundation"))

    class _MTPoint(ctypes.Structure):
        _fields_ = [("x", ctypes.c_float), ("y", ctypes.c_float)]

    class _MTVector(ctypes.Structure):
        _fields_ = [("position", _MTPoint), ("velocity", _MTPoint)]

    class _MTTouch(ctypes.Structure):
        _fields_ = [
            ("frame", ctypes.c_int32),
            ("timestamp", ctypes.c_double),
            ("pathIndex", ctypes.c_int32),
            ("state", ctypes.c_int32),
            ("fingerID", ctypes.c_int32),
            ("handID", ctypes.c_int32),
            ("normalizedVector", _MTVector),
            ("zTotal", ctypes.c_float),
            ("_field9", ctypes.c_int32),
            ("angle", ctypes.c_float),
            ("majorAxis", ctypes.c_float),
            ("minorAxis", ctypes.c_float),
            ("absoluteVector", _MTVector),
            ("_field14", ctypes.c_int32),
            ("_field15", ctypes.c_int32),
            ("density", ctypes.c_float),
        ]

    _MTContactCB = ctypes.CFUNCTYPE(
        None, ctypes.c_void_p, ctypes.POINTER(_MTTouch),
        ctypes.c_int32, ctypes.c_double, ctypes.c_int32,
    )

    _MT.MTDeviceCreateList.restype = ctypes.c_void_p
    _MT.MTDeviceCreateList.argtypes = []
    _MT.MTRegisterContactFrameCallback.restype = None
    _MT.MTRegisterContactFrameCallback.argtypes = [ctypes.c_void_p, _MTContactCB]
    _MT.MTDeviceStart.restype = None
    _MT.MTDeviceStart.argtypes = [ctypes.c_void_p, ctypes.c_int32]

    _CF.CFArrayGetCount.restype = ctypes.c_long
    _CF.CFArrayGetCount.argtypes = [ctypes.c_void_p]
    _CF.CFArrayGetValueAtIndex.restype = ctypes.c_void_p
    _CF.CFArrayGetValueAtIndex.argtypes = [ctypes.c_void_p, ctypes.c_long]
    _CF.CFRunLoopRunInMode.restype = ctypes.c_int32
    _CF.CFRunLoopRunInMode.argtypes = [ctypes.c_void_p, ctypes.c_double, ctypes.c_bool]
    _kCFRunLoopDefaultMode = ctypes.c_void_p.in_dll(_CF, "kCFRunLoopDefaultMode")

    _mt_got_callback = threading.Event()

    @_MTContactCB
    def _mt_callback(device, touches, num_touches, timestamp, frame):
        global _touch_pressure, _touching
        _mt_got_callback.set()
        max_p = 0.0
        any_touch = False
        for i in range(num_touches):
            t = touches[i]
            if t.state in (2, 4):  # 2=start, 4=touching/moving
                any_touch = True
                if t.zTotal > max_p:
                    max_p = t.zTotal
        _touching = any_touch
        _touch_pressure = max_p

    def _start_mt():
        """Start MT devices and pump run loop. Returns True if callbacks arrive."""
        global _mt_active
        device_list = _MT.MTDeviceCreateList()
        count = _CF.CFArrayGetCount(device_list)
        if count == 0:
            return False

        def _run():
            global _mt_active
            for i in range(count):
                dev = _CF.CFArrayGetValueAtIndex(device_list, i)
                _MT.MTRegisterContactFrameCallback(dev, _mt_callback)
                _MT.MTDeviceStart(dev, 0)
            _mt_active = True
            while _mt_active:
                _CF.CFRunLoopRunInMode(_kCFRunLoopDefaultMode, 0.05, False)

        t = threading.Thread(target=_run, daemon=True)
        t.start()
        # Wait up to 1s for the first callback to confirm it works
        return _mt_got_callback.wait(timeout=1.0)

    _mt_available = True

except (OSError, AttributeError):
    _mt_available = False

# --------------- Strategy 2: NSEvent fallback ------------------------------
_ns_monitor = None
_ns_last_move = 0.0
_NS_TOUCH_TIMEOUT = 0.15

try:
    from AppKit import NSEvent as _NSEvent

    def _setup_ns_monitor():
        global _ns_monitor
        mask = (1 << 1) | (1 << 2) | (1 << 5) | (1 << 6) | (1 << 34)

        def handler(event):
            global _touch_pressure, _touching, _ns_last_move
            etype = event.type()
            try:
                if etype == 5:      # NSMouseMoved
                    _touching = True
                    _touch_pressure = 0.0
                    _ns_last_move = time.monotonic()
                elif etype == 2:    # NSLeftMouseUp
                    _touch_pressure = 0.0
                elif etype == 34:   # NSEventTypePressure
                    _touch_pressure = event.pressure()
                    _touching = _touch_pressure > 0
                else:               # NSLeftMouseDown / Dragged
                    _touch_pressure = event.pressure()
                    _touching = True
            except Exception:
                pass
            return event

        _ns_monitor = _NSEvent.addLocalMonitorForEventsMatchingMask_handler_(
            mask, handler
        )

    _ns_available = True
except ImportError:
    _ns_available = False

    def _setup_ns_monitor():
        pass

# ---------------------------------------------------------------------------
SAMPLE_RATE = 44100
BUFFER_SIZE = 2048


def generate_purr_chunk(phase, frames):
    """Generate a chunk of purr audio starting at the given phase."""
    t = phase + np.arange(frames) / SAMPLE_RATE

    tone = (
        0.35 * np.sin(2 * np.pi * 150 * t)
        + 0.25 * np.sin(2 * np.pi * 200 * t)
        + 0.15 * np.sin(2 * np.pi * 300 * t)
        + 0.10 * np.sin(2 * np.pi * 100 * t)
    )
    purr = 0.5 + 0.5 * np.sin(2 * np.pi * 25 * t)
    breath = 0.6 + 0.4 * np.sin(2 * np.pi * 2.5 * t)
    layer1 = tone * purr * breath

    tone2 = (
        0.35 * np.sin(2 * np.pi * 160 * t)
        + 0.25 * np.sin(2 * np.pi * 210 * t)
        + 0.15 * np.sin(2 * np.pi * 310 * t)
        + 0.10 * np.sin(2 * np.pi * 110 * t)
    )
    purr2 = 0.5 + 0.5 * np.sin(2 * np.pi * 23 * t)
    breath2 = 0.6 + 0.4 * np.sin(2 * np.pi * 2.0 * t)
    layer2_wave = 0.5 + 0.5 * np.sin(2 * np.pi * 0.1 * t)
    layer2 = tone2 * purr2 * breath2 * layer2_wave

    master_wave = 0.3 + 0.7 * np.sin(2 * np.pi * 0.15 * t)
    samples = (2 * layer1 + 2 * layer2) * master_wave

    peak = np.max(np.abs(samples))
    if peak > 0.95:
        samples = samples * (0.95 / peak)

    new_phase = phase + frames / SAMPLE_RATE
    return samples, new_phase


def make_silent_chunk(frames):
    return np.zeros(frames)


def samples_to_sound(samples):
    """Convert float samples to a pygame Sound object."""
    pcm = (samples * 32767).astype(np.int16)
    stereo = np.column_stack((pcm, pcm))
    return pygame.sndarray.make_sound(stereo.copy())


pygame.init()
pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2, buffer=BUFFER_SIZE)
screen = pygame.display.set_mode((400, 200))
pygame.display.set_caption("Soothing Purr")

font = pygame.font.SysFont(None, 36)
small_font = pygame.font.SysFont(None, 24)
clock = pygame.time.Clock()

CHUNK_SECONDS = 30
purr_samples, _ = generate_purr_chunk(0.0, SAMPLE_RATE * CHUNK_SECONDS)
purr_sound = samples_to_sound(purr_samples)

silent_samples = make_silent_chunk(SAMPLE_RATE)
silent_sound = samples_to_sound(silent_samples)

channel = pygame.mixer.Channel(0)
purring = False

# Decide input strategy once at startup
_using_mt = False
if _mt_available and _start_mt():
    _using_mt = True
    print("Trackpad: using MultitouchSupport (real pressure)")
else:
    _mt_active = False
    _setup_ns_monitor()
    print("Trackpad: using NSEvent fallback (touch + click pressure)")

print("=== Soothing Purr ===")
print("Hold Shift to purr. Press Escape or close window to quit.")

running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            running = False

    keys = pygame.key.get_pressed()
    shift_held = keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]

    # Purr trigger: Shift key OR touchpad pressure
    want_purr = shift_held or (_touching and _touch_pressure > 0)

    if want_purr and not purring:
        channel.play(purr_sound, loops=-1)
        purring = True
    elif not want_purr and purring:
        channel.fadeout(200)
        purring = False

    # Scale volume with touchpad pressure when purring via touch
    if purring and _touching and _touch_pressure > 0 and not shift_held:
        vol = min(1.0, max(0.05, _touch_pressure))
        channel.set_volume(vol)
    elif purring:
        channel.set_volume(1.0)

    # NSEvent fallback: timeout to detect finger lift on move-only touches
    if not _using_mt and _touching and _touch_pressure == 0.0:
        if time.monotonic() - _ns_last_move > _NS_TOUCH_TIMEOUT:
            _touching = False

    screen.fill((30, 30, 40))
    if purring:
        text = font.render("Purring...", True, (180, 255, 180))
    else:
        text = font.render("Hold Shift to purr", True, (200, 200, 200))
    rect = text.get_rect(center=(200, 90))
    screen.blit(text, rect)

    if _touching:
        if _touch_pressure > 0:
            pressure_text = small_font.render(
                f"Touchpad pressure: {_touch_pressure:.2f}",
                True, (150, 180, 255),
            )
        else:
            pressure_text = small_font.render(
                "Touchpad: touching", True, (150, 180, 255),
            )
    else:
        pressure_text = small_font.render(
            "Touchpad pressure: --", True, (120, 120, 130),
        )
    pressure_rect = pressure_text.get_rect(center=(200, 130))
    screen.blit(pressure_text, pressure_rect)

    pygame.display.flip()
    clock.tick(30)

# Cleanup
if _ns_monitor is not None:
    try:
        _NSEvent.removeMonitor_(_ns_monitor)
    except Exception:
        pass
_mt_active = False  # signal MT thread to stop
pygame.quit()
print("Goodbye!")
