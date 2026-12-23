"""Sound registry: generator modules declare sounds with @sound(...)."""
from __future__ import annotations

SOUNDS: dict[str, dict] = {}


def sound(name, variants=1, cat="sfx", stereo=False, norm=("lufs", -20.0, -1.0), loop=False, q=5,
          desc="", aliases=(), sheet=True):
    """Register a generator fn(rng, v) -> np.ndarray (mono (n,) or stereo (2, n)).

    norm:
      ("peak", db)                -> scale so the sample peak equals db
      ("lufs", target, ceiling)   -> scale to max momentary loudness (400 ms) then limit to ceiling
      ("short", target, ceiling)  -> same with a 50 ms window (very short sounds)
      ("int", target, ceiling)    -> integrated loudness (loops / music)
      None                        -> keep level, only safety limit at -0.5 dBFS
    q: oggenc quality (-1..10)
    """

    def deco(fn):
        SOUNDS[name] = dict(name=name, fn=fn, variants=variants, cat=cat, stereo=stereo, norm=norm, loop=loop,
                            q=q, desc=desc, aliases=list(aliases), sheet=sheet,
                            module=getattr(getattr(fn, "func", fn), "__module__", ""))
        return fn

    return deco
