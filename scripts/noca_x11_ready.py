"""Wait until NOCA's own X11 provider reports a usable desktop (it probes only once when the service starts)."""
import sys
import time

from computer_controller.platforms.linux.x11 import X11VisualNative

last = None
for _ in range(45):
    native = X11VisualNative()
    snap = native.capabilities()
    native.close()
    if snap.reason != last:
        print("[noca] desktop:", snap.reason or "ready", snap.platform_details, flush=True)
        last = snap.reason
    if snap.reason is None and snap.roots_ready and snap.capture_ready:
        sys.exit(0)
    time.sleep(1)
sys.exit("::error::NOCA cannot use the virtual desktop: " + str(last))
