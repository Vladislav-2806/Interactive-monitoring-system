import random
from datetime import datetime, timedelta

ROUTERS = [
    ("RTR-001", "ул. Софьи Ковалевской, 20", "Кировский",       56.8501433, 60.6538842),
    ("RTR-002", "ул. Мичурина, 23А",          "Ленинский",      56.845199,  60.628448),
    ("RTR-003", "ул. Шейнкмана, 110А",        "Ленинский",      56.8226,    60.588),
    ("RTR-004", "ул. Московская, 131",        "Ленинский",      56.8225,    60.5881),
    ("RTR-005", "ул. Азина, 24",              "Железнодорожный",56.8549,    60.6069),
    ("RTR-006", "ул. Чапаева, 14/10",         "Октябрьский",    56.819917,  60.611901),
    ("RTR-007", "ул. Декабристов, 69",        "Октябрьский",    56.823092,  60.610256),
    ("RTR-008", "ул. 8 Марта, 49",            "Ленинский",      56.824168,  60.604712),
    ("RTR-009", "ул. Чайковского, 11",        "Верх-Исетский",  56.8181,    60.6167),
    ("RTR-010", "ул. Воеводина, 8",           "Ленинский",      56.8347,    60.6021),
]

LIMITS = {
    "ping_ms":       (3.0, 350.0),
    "download_mbps": (0.5, 500.0),
    "upload_mbps":   (0.3, 300.0),
    "packet_loss":   (0.0, 15.0),
    "jitter_ms":     (0.0, 80.0),
}

PRIORITY = {"mass_outage": 0, "gradual": 1, "temporary_failure": 2, "spike": 3}

MIN_MEASUREMENTS = 1
MAX_MEASUREMENTS = 60


def _clamp_n(n):
    return max(MIN_MEASUREMENTS, min(MAX_MEASUREMENTS, int(n)))


def _base_profile():
    return {
        "ping_ms":       random.uniform(8, 25),
        "download_mbps": random.uniform(80, 250),
        "upload_mbps":   random.uniform(40, 180),
        "packet_loss":   random.uniform(0.0, 0.15),
        "jitter_ms":     random.uniform(1.5, 6.0),
    }


def _target_reading(severity):
    if severity == "medium":
        return {
            "ping_ms":       random.uniform(95, 180),
            "download_mbps": random.uniform(15, 45),
            "upload_mbps":   random.uniform(8, 10),
            "packet_loss":   random.uniform(3, 8),
            "jitter_ms":     random.uniform(32, 58),
        }
    return {
        "ping_ms":       random.uniform(210, 320),
        "download_mbps": random.uniform(1, 9),
        "upload_mbps":   random.uniform(0.5, 1.8),
        "packet_loss":   random.uniform(10, 15),
        "jitter_ms":     random.uniform(62, 78),
    }


def _noise(v, pct):
    return v * random.uniform(1 - pct, 1 + pct)


def _clamp(v, key):
    lo, hi = LIMITS[key]
    return max(lo, min(hi, v))


def _normal_reading(base):
    return {
        "ping_ms":       _noise(base["ping_ms"], 0.08),
        "download_mbps": _noise(base["download_mbps"], 0.05),
        "upload_mbps":   _noise(base["upload_mbps"], 0.05),
        "packet_loss":   max(0.0, base["packet_loss"] * random.uniform(0.5, 1.5)),
        "jitter_ms":     _noise(base["jitter_ms"], 0.15),
    }


def _interp(a, b, t):
    return {k: a[k] + (b[k] - a[k]) * t for k in a}


def _pick_window(n, dur, margin=1):
    lo = margin
    hi = n - dur - margin
    if hi <= lo:
        return max(0, n - dur)
    return random.randint(lo, hi)


def _build_scenarios(n_routers, n_measurements, seed):
    random.seed(seed)
    scenarios = {i: [] for i in range(n_routers)}
    if n_measurements < 6:
        return scenarios

    order = list(range(n_routers))
    random.shuffle(order)
    types = ["gradual", "spike", "temporary_failure"]

    for k, r in enumerate(order):
        t = types[k % len(types)]
        if t == "gradual":
            dur = min(random.randint(4, 15), max(3, n_measurements // 3))
            start = _pick_window(n_measurements, dur)
            sev = random.choice(["medium", "medium", "critical"])
            scenarios[r].append((start, start + dur, "gradual",
                                 {"target": _target_reading(sev)}))
        elif t == "spike":
            dur = random.randint(1, min(3, n_measurements))
            start = _pick_window(n_measurements, dur)
            target = _target_reading(random.choice(["medium", "critical"]))
            metric = random.choice(list(target.keys()))
            scenarios[r].append((start, start + dur, "spike",
                                 {"metric": metric, "value": target[metric]}))
        else:
            dur = random.randint(2, min(5, n_measurements))
            start = _pick_window(n_measurements, dur)
            target = _target_reading(random.choice(["medium", "medium", "critical"]))
            affected = random.sample(list(target.keys()), k=random.randint(2, 4))
            scenarios[r].append((start, start + dur, "temporary_failure",
                                 {"affected": affected, "target": target}))

    by_district = {}
    for i in range(n_routers):
        by_district.setdefault(ROUTERS[i % len(ROUTERS)][2], []).append(i)
    groups = [rs for rs in by_district.values() if len(rs) >= 2]
    if groups and n_measurements >= 8:
        affected = max(groups, key=len)
        dur = min(random.randint(4, 8), max(3, n_measurements // 2))
        start = max(0, n_measurements - dur - random.randint(0, 2))
        target = _target_reading(random.choice(["medium", "critical"]))
        for r in affected:
            scenarios[r].append((start, start + dur, "mass_outage",
                                 {"target": target}))
    return scenarios


def _resolve_reading(active, i, base):
    hits = [s for s in active if s[0] <= i < s[1]]
    if not hits:
        return _normal_reading(base)
    hits.sort(key=lambda s: PRIORITY.get(s[2], 99))
    start, end, stype, params = hits[0]

    if stype == "gradual":
        t = (i - start) / max(1, end - start - 1)
        interp = _interp(base, params["target"], t)
        return {k: _noise(v, 0.03) for k, v in interp.items()}

    r = _normal_reading(base)
    if stype == "spike":
        r[params["metric"]] = params["value"] * random.uniform(0.9, 1.1)
    elif stype == "temporary_failure":
        for m in params["affected"]:
            r[m] = params["target"][m] * random.uniform(0.9, 1.1)
    else:
        for m in params["target"]:
            r[m] = params["target"][m] * random.uniform(0.95, 1.05)
    return r


def generate_telemetry(n_routers=10, n_measurements=30, start_time=None, seed=42):
    n_routers = min(n_routers, len(ROUTERS))
    n_measurements = _clamp_n(n_measurements)
    if start_time is None:
        start_time = datetime(2026, 11, 11, 10, 0, 0)

    random.seed(seed)
    scenarios = _build_scenarios(n_routers, n_measurements, seed)
    bases = {i: _base_profile() for i in range(n_routers)}

    rows = []
    for i in range(n_routers):
        rid, loc, dist, lat, lon = ROUTERS[i]
        for m in range(n_measurements):
            r = _resolve_reading(scenarios[i], m, bases[i])
            rows.append({
                "router_id":     rid,
                "location":      loc,
                "district":      dist,
                "lat":           lat,
                "lon":           lon,
                "ping_ms":       round(_clamp(r["ping_ms"], "ping_ms"), 1),
                "download_mbps": round(_clamp(r["download_mbps"], "download_mbps"), 1),
                "upload_mbps":   round(_clamp(r["upload_mbps"], "upload_mbps"), 1),
                "packet_loss":   round(_clamp(r["packet_loss"], "packet_loss"), 2),
                "jitter_ms":     round(_clamp(r["jitter_ms"], "jitter_ms"), 1),
                "timestamp":     (start_time + timedelta(minutes=m)).strftime("%Y-%m-%d %H:%M:%S"),
            })
    return rows


def get_router_measurements(rows, router_id):
    return [r for r in rows if r["router_id"] == router_id]


def get_district_measurements(rows, district):
    return [r for r in rows if r["district"] == district]


def group_by_router(rows):
    out = {}
    for r in rows:
        out.setdefault(r["router_id"], []).append(r)
    return out


def group_by_district(rows):
    out = {}
    for r in rows:
        out.setdefault(r["district"], []).append(r)
    return out

_ROUTER_STATE = {}


def _init_router_state(by_router):
    if _ROUTER_STATE:
        return
    for rid, readings in by_router.items():
        if not readings:
            continue
        last = readings[-1]
        try:
            last_ts = datetime.strptime(last["timestamp"], "%Y-%m-%d %H:%M:%S")
        except (ValueError, KeyError):
            last_ts = datetime.now()
        _ROUTER_STATE[rid] = {
            "base": _base_profile(),
            "count": len(readings),
            "scenarios": [],
            "next_new_at": len(readings) + random.randint(8, 20),
            "last_ts": last_ts,
        }


def _pick_scenario():
    r = random.random()
    if r < 0.45:
        stype, dur = "spike", random.randint(1, 3)
    elif r < 0.80:
        stype, dur = "temporary_failure", random.randint(3, 6)
    else:
        stype, dur = "gradual", random.randint(8, 15)

    sev = random.choice(["medium", "medium", "critical"])
    target = _target_reading(sev)

    if stype == "spike":
        metric = random.choice(list(target.keys()))
        return stype, dur, {"metric": metric, "value": target[metric]}
    if stype == "temporary_failure":
        affected = random.sample(list(target.keys()), k=random.randint(2, 4))
        return stype, dur, {"affected": affected, "target": target}
    return stype, dur, {"target": target}


def _maybe_add_scenario(rid, idx):
    st = _ROUTER_STATE.get(rid)
    if st is None or idx < st["next_new_at"]:
        return
    if any(s[0] <= idx < s[1] for s in st["scenarios"]):
        return
    stype, dur, params = _pick_scenario()
    st["scenarios"].append((idx, idx + dur, stype, params))
    st["next_new_at"] = idx + dur + random.randint(10, 25)


def _maybe_mass_outage(idx):
    if random.random() > 0.04:
        return
    by_dist = {}
    for r in ROUTERS:
        if r[0] in _ROUTER_STATE:
            by_dist.setdefault(r[2], []).append(r[0])
    groups = [rs for rs in by_dist.values() if len(rs) >= 3]
    if not groups:
        return
    affected = random.choice(groups)
    target = _target_reading("critical")
    dur = random.randint(4, 7)
    for rid in affected:
        st = _ROUTER_STATE[rid]
        st["scenarios"].append((idx, idx + dur, "mass_outage", {"target": target}))
        st["next_new_at"] = idx + dur + random.randint(10, 25)


def generate_next_measurements(by_router):
    _init_router_state(by_router)
    if not _ROUTER_STATE:
        return []

    meta_by_rid = {r[0]: r for r in ROUTERS}
    new_rows = []

    any_rid = next(iter(_ROUTER_STATE))
    current_idx = _ROUTER_STATE[any_rid]["count"]
    _maybe_mass_outage(current_idx)

    for rid, readings in by_router.items():
        st = _ROUTER_STATE.get(rid)
        if st is None:
            continue
        idx = st["count"]
        _maybe_add_scenario(rid, idx)
        r = _resolve_reading(st["scenarios"], idx, st["base"])
        st["count"] = idx + 1
        ts = st["last_ts"] + timedelta(minutes=1)
        st["last_ts"] = ts

        meta = meta_by_rid[rid]
        new_rows.append({
            "router_id":     rid,
            "location":      meta[1],
            "district":      meta[2],
            "lat":           meta[3],
            "lon":           meta[4],
            "ping_ms":       round(_clamp(r["ping_ms"], "ping_ms"), 1),
            "download_mbps": round(_clamp(r["download_mbps"], "download_mbps"), 1),
            "upload_mbps":   round(_clamp(r["upload_mbps"], "upload_mbps"), 1),
            "packet_loss":   round(_clamp(r["packet_loss"], "packet_loss"), 2),
            "jitter_ms":     round(_clamp(r["jitter_ms"], "jitter_ms"), 1),
            "timestamp":     ts.strftime("%Y-%m-%d %H:%M:%S"),
        })
    return new_rows