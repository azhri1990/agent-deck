"""CRDT primitives beyond LWW/tombstones: vector clocks, MVReg, OR-Set.

Pure helpers (no I/O) so they can be unit-tested headlessly. The server wraps
them around the existing sync_state/sync_log tables.

- Vector clock: per-origin counters, used to decide "happens-before" vs
  "concurrent".
- MVReg (multi-value register): when two writes are concurrent, keep BOTH
  values instead of picking one; readers see every candidate.
- OR-Set (observed-remove set): add/remove with unique tags so a value added
  by one origin survives a concurrent remove by another.
"""
import json


def vc_inc(vc, origin):
    vc = dict(vc or {})
    vc[origin] = int(vc.get(origin) or 0) + 1
    return vc


def vc_merge(a, b):
    a, b = a or {}, b or {}
    keys = set(a) | set(b)
    return {k: max(int(a.get(k) or 0), int(b.get(k) or 0)) for k in keys}


def vc_compare(a, b):
    """Return 'lt', 'gt', 'eq' or 'concurrent' for two vector clocks."""
    a, b = a or {}, b or {}
    keys = set(a) | set(b)
    al = any(int(a.get(k) or 0) > int(b.get(k) or 0) for k in keys)
    bl = any(int(b.get(k) or 0) > int(a.get(k) or 0) for k in keys)
    if al and bl:
        return "concurrent"
    if al:
        return "gt"
    if bl:
        return "lt"
    return "eq"


def mvreg_merge(existing, incoming):
    """Merge two MVRegs.

    Each reg is {values: [any], vc: {origin: counter}}. Concurrent writes
    (incomparable clocks) accumulate every value; a happens-after write
    replaces the set.
    """
    existing = existing or {"values": [], "vc": {}}
    incoming = incoming or {"values": [], "vc": {}}
    cmp = vc_compare(existing.get("vc"), incoming.get("vc"))
    if cmp == "lt":
        return {"values": list(incoming.get("values") or []), "vc": dict(incoming.get("vc") or {})}
    if cmp == "gt":
        return {"values": list(existing.get("values") or []), "vc": dict(existing.get("vc") or {})}
    if cmp == "eq":
        return {"values": list(existing.get("values") or []), "vc": dict(existing.get("vc") or {})}
    # concurrent -> union of values, merged clock
    vals = []
    seen = set()
    for v in (existing.get("values") or []) + (incoming.get("values") or []):
        key = json.dumps(v, sort_keys=True, default=str)
        if key in seen:
            continue
        seen.add(key)
        vals.append(v)
    return {"values": vals, "vc": vc_merge(existing.get("vc"), incoming.get("vc"))}


def orset_add(s, element, tag):
    """Add an element with a unique tag (origin+counter)."""
    s = dict(s or {})
    elems = list(s.get("elements") or [])
    elems.append({"element": element, "tag": tag})
    s["elements"] = elems
    return s


def orset_remove(s, element):
    """Remove every observed tag for element (tombstone by tag)."""
    s = dict(s or {})
    elems = s.get("elements") or []
    removed = [e["tag"] for e in elems if e.get("element") == element]
    tomb = list(s.get("tombstones") or [])
    tomb.extend(removed)
    s["tombstones"] = tomb
    s["elements"] = [e for e in elems if e.get("element") != element]
    return s


def orset_merge(a, b):
    """Merge two OR-Sets: union of adds minus tombstones from either side."""
    a, b = a or {}, b or {}
    tomb = set((a.get("tombstones") or []) + (b.get("tombstones") or []))
    elems = []
    seen = set()
    for e in (a.get("elements") or []) + (b.get("elements") or []):
        tag = e.get("tag")
        if tag in tomb or tag in seen:
            continue
        seen.add(tag)
        elems.append(e)
    return {"elements": elems, "tombstones": sorted(tomb)}


def state_key(mode, key):
    """sync_state row key for a CRDT entry: ``crdt:<mode>:<key>``."""
    return "crdt:%s:%s" % (mode, key)


def state_clock(mode, state):
    """Monotonic scalar clock for a CRDT state, stored beside it in sync_state."""
    state = state or {}
    if mode == "orset":
        return len(state.get("elements") or []) + len(state.get("tombstones") or [])
    return sum(int(v or 0) for v in (state.get("vc") or {}).values())


def orset_members(s):
    s = s or {}
    out = []
    seen = set()
    for e in s.get("elements") or []:
        if e.get("tag") in (s.get("tombstones") or []):
            continue
        if e.get("element") in seen:
            continue
        seen.add(e.get("element"))
        out.append(e.get("element"))
    return out
