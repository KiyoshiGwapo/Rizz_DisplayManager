"""Read-only report of what Windows says about your displays. Changes nothing.

    python diagnose.py
"""
from displaymanager.services.display_service import create_display_service

import sys

svc = create_display_service()
if sys.platform.startswith("linux"):
    print(f"Session: {getattr(svc, '_session', '?')}")
    print(f"Capabilities: {svc.capabilities}")
for m in svc.detect():
    print(f"Display {m.number}: {m.name} [{m.connection or '?'}]  {m.status}"
          f"{'  PRIMARY' if m.primary else ''}")
    if m.active:
        print(f"    {m.width}x{m.height} @ {m.refresh} Hz  at ({m.x},{m.y})  {m.orientation.label}")
        modes = svc.supported_modes(m)
        print(f"    {len(modes)} supported modes; largest: {modes[0] if modes else 'n/a'}")
