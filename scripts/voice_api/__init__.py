# -*- coding: utf-8 -*-
"""موتورهای آنلاین گفتار فارسی: Cilla (اصلی)، CAMB و ElevenLabs (اختیاری)، Piper (پشتیبان)."""
try:  # وقتی پوشه voice_api در sys.path باشد (حالت اجرای اسکریپت‌ها)
    from base import FallbackChain, SynthJob, SynthResult  # noqa: F401
    from cilla import CillaAdapter  # noqa: F401
except Exception:  # ورود به‌صورت package
    from .base import FallbackChain, SynthJob, SynthResult  # noqa: F401
    from .cilla import CillaAdapter  # noqa: F401
