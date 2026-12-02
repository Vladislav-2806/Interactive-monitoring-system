import time
from datetime import datetime, timedelta
from collections import defaultdict
from telemetry_gen import *

PING_MED, PING_CRIT = 90, 200
DOWN_MED, DOWN_CRIT = 50, 10
UP_MED, UP_CRIT = 10, 2
LOSS_MED, LOSS_CRIT = 3, 10
JIT_MED, JIT_CRIT = 30, 60


def _level(value, med, crit, higher_is_worse=True):
    if higher_is_worse:
        if value > crit:
            return "critical"
        if value > med:
            return "medium"
        return "ok"
    if value < crit:
        return "critical"
    if value < med:
        return "medium"
    return "ok"


def diagnose(router):
    reading = by_router[router][-1]
    ping = reading.get("ping_ms", 0)
    down = reading.get("download_mbps", 0)
    up = reading.get("upload_mbps", 0)
    loss = reading.get("packet_loss", 0)
    jitter = reading.get("jitter_ms", 0)

    lv = {
        "ping": _level(ping, PING_MED, PING_CRIT),
        "download": _level(down, DOWN_MED, DOWN_CRIT, higher_is_worse=False),
        "upload": _level(up, UP_MED, UP_CRIT, higher_is_worse=False),
        "loss": _level(loss, LOSS_MED, LOSS_CRIT),
        "jitter": _level(jitter, JIT_MED, JIT_CRIT),
    }

    bad = [k for k, v in lv.items() if v != "ok"]
    if not bad:
        return "Все показатели в норме. Отклонений не выявлено."

    ping_bad = lv["ping"] != "ok"
    loss_bad = lv["loss"] != "ok"
    jitter_bad = lv["jitter"] != "ok"
    down_bad = lv["download"] != "ok"
    up_bad = lv["upload"] != "ok"

    causes = []

    if ping_bad and loss_bad:
        causes.append("высокий ping и потери пакетов → проблемы с качеством канала связи")

    if jitter_bad and loss_bad and not ping_bad:
        causes.append("высокие jitter и потери пакетов → нестабильность соединения")

    if down_bad and not ping_bad and not loss_bad:
        causes.append("низкая скорость загрузки при нормальном ping → ограничение пропускной способности или высокая нагрузка")

    if up_bad and not down_bad and not ping_bad:
        causes.append("низкая скорость отдачи → ограничение исходящего канала или нагрузка")

    if ping_bad and jitter_bad and not loss_bad:
        causes.append("высокие ping и jitter → перегрузка канала или нестабильная линия")

    if not causes:
        metric_names = {
            "ping": "ping", "download": "скорость загрузки", "upload": "скорость отдачи",
            "loss": "потери пакетов", "jitter": "jitter",
        }
        causes.append(
            "отклонение по показателям: " + ", ".join(metric_names[k] for k in bad)
        )

    text = "; ".join(causes)
    return f"Вероятная причина (предположительно): {text}. Требует дополнительной проверки."


rows = generate_telemetry(
    n_routers=10, n_measurements=30, seed=42,
    start_time=datetime.now() - timedelta(minutes=29),
)
by_router = group_by_router(rows)

UPDATE_INTERVAL_SEC = 1
_LAST_TICK = [time.perf_counter()]
_VISIBLE_POINTS = 30


def tick_update():
    """Вызывается каждый кадр; дописывает новое измерение раз в UPDATE_INTERVAL_SEC."""
    global rows, by_router
    now = time.perf_counter()
    if now - _LAST_TICK[0] < UPDATE_INTERVAL_SEC:
        return
    _LAST_TICK[0] = now
    try:
        new_rows = generate_next_measurements(by_router)
    except Exception:
        return
    for r in new_rows:
        rid = r["router_id"]
        by_router.setdefault(rid, []).append(r)
        rows.append(r)


def get_routers_time_statuses(rowtrs=by_router):
    statuses = []

    for router_num in range(1, 11):
        one_router = (by_router[f"RTR-00{router_num}" if router_num<10 else f"RTR-0{router_num}"])
        statuses.append([])

        for one_time in one_router:
            if(one_time["ping_ms"]>200 or one_time["download_mbps"]<10 or one_time["upload_mbps"]<2 or one_time["packet_loss"]>=10 or one_time["jitter_ms"]>60):
                statuses[-1].append("CRITICAL")
            elif(one_time["ping_ms"]>90 or one_time["download_mbps"]<50 or one_time["upload_mbps"]<10 or one_time["packet_loss"]>=3 or one_time["jitter_ms"]>30):
                statuses[-1].append("MEDIUM")
            else:
                statuses[-1].append("OK")

    return statuses


def get_routers_statuses_intime(rowtrs=by_router):
    statuses = get_routers_time_statuses(rowtrs)
    if not statuses or not statuses[0]:
        return {}
    n = len(statuses[0])
    start = max(0, n - _VISIBLE_POINTS)

    result = {}
    for j in range(start, n):
        time_str = rowtrs["RTR-001"][j]['timestamp'][-8:-3]
        cnt = [0, 0, 0]
        for i in range(10):
            if statuses[i][j] == "OK":
                cnt[0] += 1
            elif statuses[i][j] == "MEDIUM":
                cnt[1] += 1
            elif statuses[i][j] == "CRITICAL":
                cnt[2] += 1
        result[time_str] = cnt
    return result


def get_percent_by_raion(rowtrs=by_router):
    statuses = get_routers_time_statuses(rowtrs)
    if not statuses or not statuses[0]:
        return {}
    n = len(statuses[0])
    start = max(0, n - _VISIBLE_POINTS)

    district_problem = {}
    district_total = {}
    total_problem = 0

    for router_num in range(1, 11):
        rid = f"RTR-00{router_num}" if router_num < 10 else f"RTR-0{router_num}"
        for j in range(start, n):
            d = rowtrs[rid][j]["district"]
            district_total[d] = district_total.get(d, 0) + 1
            if statuses[router_num - 1][j] in ("MEDIUM", "CRITICAL"):
                district_problem[d] = district_problem.get(d, 0) + 1
                total_problem += 1

    if total_problem == 0:
        return {d: 0 for d in district_total}

    percent = {d: (district_problem.get(d, 0) * 100) // total_problem for d in district_total}
    return dict(sorted(percent.items(), key=lambda x: x[1], reverse=True))


def get_routers_speed(rowtrs=by_router):
    n = len(by_router["RTR-001"])
    start = max(0, n - _VISIBLE_POINTS)

    speed_sum = {"ping_ms": 0, "download_mbps": 0, "upload_mbps": 0, "packet_loss": 0, "jitter_ms": 0}
    count = 0
    for router_num in range(1, 11):
        rid = f"RTR-00{router_num}" if router_num < 10 else f"RTR-0{router_num}"
        for j in range(start, n):
            one = rowtrs[rid][j]
            for p in speed_sum:
                speed_sum[p] += one[p]
            count += 1

    if count == 0:
        return ({k: 0 for k in speed_sum}, [0] * 5, [0] * 5)

    middle = {p: round(speed_sum[p] / count, 1) for p in speed_sum}
    max_p = {"ping_ms": 350, "download_mbps": 500, "upload_mbps": 300, "packet_loss": 15, "jitter_ms": 80}

    percent = [int(middle[p] * 100 / max_p[p]) for p in ["ping_ms", "download_mbps", "upload_mbps", "packet_loss", "jitter_ms"]]
    colors = []
    colors.append(2 if middle["ping_ms"] > 200 else 1 if middle["ping_ms"] > 90 else 0)
    colors.append(2 if middle["download_mbps"] < 10 else 1 if middle["download_mbps"] < 50 else 0)
    colors.append(2 if middle["upload_mbps"] < 2 else 1 if middle["upload_mbps"] < 10 else 0)
    colors.append(2 if middle["packet_loss"] >= 10 else 1 if middle["packet_loss"] >= 3 else 0)
    colors.append(2 if middle["jitter_ms"] > 60 else 1 if middle["jitter_ms"] > 30 else 0)

    return middle, percent, colors


def get_now_routers(time_param):
    now_routers = []
    statuses_now = get_routers_time_statuses()

    if time_param == 0 or time_param == "Период":
        for router_num in range(1, 11):
            rid = f"RTR-00{router_num}" if router_num < 10 else f"RTR-0{router_num}"
            last = by_router[rid][-1]
            now_routers.append([
                last["router_id"], last["location"], last["district"],
                last["ping_ms"], last["download_mbps"], last["upload_mbps"],
                last["packet_loss"], last["jitter_ms"],
                statuses_now[router_num - 1][-1],
            ])
        return now_routers

    if time_param == "Все время":
        period = len(by_router["RTR-001"])
    else:
        try:
            period = int(str(time_param).split()[0])
        except (ValueError, IndexError):
            period = len(by_router["RTR-001"])

    for router_num in range(1, 11):
        rid = f"RTR-00{router_num}" if router_num < 10 else f"RTR-0{router_num}"
        readings = by_router[rid]
        start_idx = max(0, len(readings) - period)
        cnt = len(readings) - start_idx
        if cnt == 0:
            now_routers.append([rid, readings[0]["location"], readings[0]["district"],
                                0.0, 0.0, 0.0, 0.0, 0.0, "OK"])
            continue

        avg = [0.0] * 5
        for i in range(start_idx, len(readings)):
            avg[0] += readings[i]["ping_ms"]
            avg[1] += readings[i]["download_mbps"]
            avg[2] += readings[i]["upload_mbps"]
            avg[3] += readings[i]["packet_loss"]
            avg[4] += readings[i]["jitter_ms"]
        for i in range(5):
            avg[i] = round(avg[i] / cnt, 1)

        if avg[0] > 200 or avg[1] < 10 or avg[2] < 2 or avg[3] >= 10 or avg[4] > 60:
            st = "CRITICAL"
        elif avg[0] > 90 or avg[1] < 50 or avg[2] < 10 or avg[3] >= 3 or avg[4] > 30:
            st = "MEDIUM"
        else:
            st = "OK"

        now_routers.append([readings[0]["router_id"], readings[0]["location"],
                            readings[0]["district"]] + avg + [st])

    return now_routers


def get_filter_params():
    filtr_params = [["Период"], ["Адрес"], ["Статус"]]

    time_len = len(get_routers_time_statuses()[0])

    if(time_len<10):
        filtr_params[0] = ["Период", "Все время"]
    elif(time_len<30):
        filtr_params[0] = ["Период", "Все время", "10 минут"]
    else:
        filtr_params[0] = ["Период", "Все время", "10 минут", "30 минут"]

    for router_num in range(1, 11):
        one_router = (by_router[f"RTR-00{router_num}" if router_num<10 else f"RTR-0{router_num}"])

        filtr_params[1].append(one_router[0]["location"])

    filtr_params[2] = ["Статус", "OK", "MEDIUM", "CRITICAL"]

    return filtr_params


def get_details_for_router(router_name):
    return [by_router[router_name][0]["location"], by_router[router_name][0]["district"], get_routers_time_statuses()[int(router_name[-3: :])-1][-1]]


def get_metric_states(router_name, metric):
    mapping = {"ping": "ping_ms", "down": "download_mbps", "up": "upload_mbps",
               "loss": "packet_loss", "jitter": "jitter_ms"}
    key = mapping.get(metric, metric)
    readings = by_router[router_name]
    n = len(readings)
    start = max(0, n - _VISIBLE_POINTS)
    return [readings[i][key] for i in range(start, n)]


def get_details_params(router_name):
    min_params = [[], [], [], [], []]
    max_params = [[], [], [], [], []]
    average_params = [0, 0, 0, 0, 0]

    for one_time in by_router[router_name]:
        min_p = [one_time["ping_ms"], one_time["download_mbps"], one_time["upload_mbps"], one_time["packet_loss"], one_time["jitter_ms"]]
        for j in range(5):
            min_params[j].append(min_p[j])
            max_params[j].append(min_p[j])
            average_params[j] += min_p[j]

    min_params = [min(min_params[0]), min(min_params[1]), min(min_params[2]), min(min_params[3]), min(min_params[4])]
    max_params = [max(max_params[0]), max(max_params[1]), max(max_params[2]), max(max_params[3]), max(max_params[4])]
    average_params = [int(10*average_params[0]/len(by_router[router_name]))/10, 
                      int(10*average_params[1]/len(by_router[router_name]))/10,
                      int(10*average_params[2]/len(by_router[router_name]))/10,
                      int(10*average_params[3]/len(by_router[router_name]))/10,
                      int(10*average_params[4]/len(by_router[router_name]))/10]

    return [min_params, max_params, average_params]


def get_now_details_params(router_name):
    one_time = by_router[router_name][-1]
    return [one_time["ping_ms"], one_time["download_mbps"], one_time["upload_mbps"], one_time["packet_loss"], one_time["jitter_ms"]]


def router_still_intime(router_name):
    statuses = get_routers_time_statuses()[int(router_name[-3:]) - 1]
    trimmed = statuses[-_VISIBLE_POINTS:]
    return [trimmed.count("OK"), trimmed.count("MEDIUM"), trimmed.count("CRITICAL")]


def _level2(v, med, crit, higher_is_worse=True):
    if higher_is_worse:
        return "critical" if v > crit else ("medium" if v > med else "ok")
    return "critical" if v < crit else ("medium" if v < med else "ok")


def _classify(reading):
    levels = {
        "ping": _level(reading.get("ping_ms", 0), PING_MED, PING_CRIT),
        "download": _level(reading.get("download_mbps", 0), DOWN_MED, DOWN_CRIT, False),
        "upload": _level(reading.get("upload_mbps", 0), UP_MED, UP_CRIT, False),
        "loss": _level(reading.get("packet_loss", 0), LOSS_MED, LOSS_CRIT),
        "jitter": _level(reading.get("jitter_ms", 0), JIT_MED, JIT_CRIT),
    }
    if "critical" in levels.values():
        return "critical"
    if "medium" in levels.values():
        return "medium"
    return "ok"


def diagnose2(reading):
    lv = {
        "ping": _level(reading.get("ping_ms", 0), PING_MED, PING_CRIT),
        "download": _level(reading.get("download_mbps", 0), DOWN_MED, DOWN_CRIT, False),
        "upload": _level(reading.get("upload_mbps", 0), UP_MED, UP_CRIT, False),
        "loss": _level(reading.get("packet_loss", 0), LOSS_MED, LOSS_CRIT),
        "jitter": _level(reading.get("jitter_ms", 0), JIT_MED, JIT_CRIT),
    }
    bad = [k for k, v in lv.items() if v != "ok"]
    if not bad:
        return "Все показатели в норме."

    causes = []
    p, l, j = lv["ping"] != "ok", lv["loss"] != "ok", lv["jitter"] != "ok"
    d, u = lv["download"] != "ok", lv["upload"] != "ok"

    if p and l:
        causes.append("высокий ping и потери пакетов — проблемы с качеством канала связи")
    if j and l and not p:
        causes.append("высокие jitter и потери пакетов — нестабильность соединения")
    if d and not p and not l:
        causes.append("низкая скорость загрузки при нормальном ping — ограничение пропускной способности или нагрузка")
    if u and not d and not p:
        causes.append("низкая скорость отдачи — ограничение исходящего канала")
    if p and j and not l:
        causes.append("высокие ping и jitter — перегрузка канала или нестабильная линия")
    if not causes:
        causes.append("отклонение: " + ", ".join(bad))

    return "; ".join(causes)


def _consecutive_bad(minute_keys, minutes=None):
    n = 0
    for k in sorted(minute_keys, reverse=True):
        if _classify(minutes[k]) == "ok":
            break
        n += 1
    return n


def _districts_map():
    return {r[0]: r[2] for r in ROUTERS}


def _consecutive_bad_list(readings):
    n = 0
    for r in reversed(readings):
        if _classify(r) == "ok":
            break
        n += 1
    return n


def build_recommendations(districts=None):
    data = by_router
    if districts is None:
        districts = _districts_map()

    routers_info = {}
    for rid, readings in data.items():
        if not readings:
            continue
        last = readings[-1]
        routers_info[rid] = {
            "status": _classify(last),
            "cause": diagnose(rid),
            "duration": _consecutive_bad_list(readings),
            "district": districts.get(rid, "—"),
        }

    district_crit = defaultdict(list)
    for rid, info in routers_info.items():
        if info["status"] == "critical":
            district_crit[info["district"]].append(rid)
    mass_districts = {d: rids for d, rids in district_crit.items() if len(rids) >= 3}

    recs, handled = [], set()

    for district, rids in mass_districts.items():
        handled.update(rids)
        score = 100 + 80 + min(len(rids) * 5, 30) + min(len(rids) * 3, 20)
        recs.append({
            "priority": "высокий",
            "priority_score": score,
            "object": f"{district} район ({len(rids)} роутера)",
            "problem": f"Массовое нарушение: {len(rids)} роутеров в CRITICAL одновременно",
            "recommendation": "Инициировать проверку сетевого оборудования района",
            "type": "district",
        })

    for rid, info in routers_info.items():
        if rid in handled or info["status"] == "ok":
            continue

        score = (100 if info["status"] == "critical" else 40) + min(info["duration"], 20)

        if info["status"] == "critical":
            rec = "Рассмотреть выезд бригады" if info["duration"] >= 10 else "Передать заявку техническому специалисту"
        else:
            rec = "Провести удалённую диагностику" if info["duration"] >= 5 else "Продолжить наблюдение"

        priority = "высокий" if score >= 90 else ("средний" if score >= 50 else "низкий")

        recs.append({
            "priority": priority,
            "priority_score": score,
            "object": f"{rid} ({info['district']})",
            "problem": _short_cause(last),
            "recommendation": rec,
            "type": "router",
        })

    recs.sort(key=lambda x: -x["priority_score"])
    return recs


PRIORITY_ORDER = {"высокий": 3, "средний": 2, "низкий": 1}


def sort_recommendations(recs, by="priority"):
    if by == "score":
        return sorted(recs, key=lambda r: -r.get("priority_score", 0))
    return sorted(
        recs,
        key=lambda r: (-PRIORITY_ORDER.get(r.get("priority", "низкий"), 0),
                       -r.get("priority_score", 0)),
    )


def _short_cause(reading):
    lv = {
        "ping":   _level(reading.get("ping_ms", 0), PING_MED, PING_CRIT),
        "download": _level(reading.get("download_mbps", 0), DOWN_MED, DOWN_CRIT, False),
        "upload": _level(reading.get("upload_mbps", 0), UP_MED, UP_CRIT, False),
        "loss":   _level(reading.get("packet_loss", 0), LOSS_MED, LOSS_CRIT),
        "jitter": _level(reading.get("jitter_ms", 0), JIT_MED, JIT_CRIT),
    }
    p, l, j = lv["ping"] != "ok", lv["loss"] != "ok", lv["jitter"] != "ok"
    d, u = lv["download"] != "ok", lv["upload"] != "ok"

    if p and l:
        return "Канал связи"
    if j and l:
        return "Нестабильность"
    if d and not p and not l:
        return "Нагрузка"
    if u and not d and not p:
        return "Исходящий канал"
    if p and j:
        return "Перегрузка"
    if p:
        return "Высокий ping"
    if l:
        return "Потери пакетов"
    if d:
        return "Низкая скорость"
    if u:
        return "Низкая отдача"
    if j:
        return "Высокий jitter"
    return "Отклонение"


def build_notifications(threshold=3):
    tick_update()
    global by_router
    districts = {r[0]: r[2] for r in ROUTERS}
    notifications = []

    for rid, readings in by_router.items():
        if not readings:
            continue
        district = readings[0].get("district") or districts.get(rid, "—")
        streak = 0
        notified = False

        for m, r in enumerate(readings):
            if _classify(r) == "critical":
                streak += 1
                if streak >= threshold and not notified:
                    notifications.append({
                        "id":        f"{rid}_{r.get('timestamp', m)}",
                        "time":      r.get("timestamp", f"мин {m}"),
                        "router_id": rid,
                        "district":  district,
                        "status":    "CRITICAL",
                        "cause":     _short_cause(r),
                    })
                    notified = True
            else:
                streak = 0
                notified = False

    notifications.sort(key=lambda n: n["time"])
    return notifications


def get_states_count():
    counts = [0, 0, 0]
    statuses = get_routers_time_statuses()
    for onerouter in statuses:
        counts[["OK", "MEDIUM", "CRITICAL"].index(onerouter[-1])] += 1

    return counts


def get_stats_trend():
    statuses = get_routers_time_statuses()
    if not statuses or len(statuses[0]) < 2:
        return 0, 0

    now_p = sum(1 for rs in statuses if rs[-1] in ("MEDIUM", "CRITICAL"))
    prev_p = sum(1 for rs in statuses if rs[-2] in ("MEDIUM", "CRITICAL"))

    if prev_p == 0:
        return (0, 100) if now_p > 0 else (0, 0)

    change = now_p - prev_p
    pct = abs(int(round(change / prev_p * 100)))

    if change > 0:
        return 0, pct
    if change < 0:
        return 1, pct
    return 0, 0


def get_notifications_per_hour():
    notifications = build_notifications()
    if not notifications:
        return 0

    try:
        last_dt = datetime.strptime(by_router["RTR-001"][-1]["timestamp"], "%Y-%m-%d %H:%M:%S")
    except (ValueError, KeyError):
        return len(notifications)

    hour_ago = last_dt - timedelta(hours=1)
    count = 0
    for n in notifications:
        try:
            if datetime.strptime(n["time"], "%Y-%m-%d %H:%M:%S") >= hour_ago:
                count += 1
        except (ValueError, KeyError):
            continue
    return count


def get_minutes_since_last_notification():
    notifications = build_notifications()
    if not notifications:
        return -1

    try:
        latest = max(notifications, key=lambda n: n["time"])
        last_n = datetime.strptime(latest["time"], "%Y-%m-%d %H:%M:%S")
        last_d = datetime.strptime(by_router["RTR-001"][-1]["timestamp"], "%Y-%m-%d %H:%M:%S")
        return max(0, int((last_d - last_n).total_seconds() / 60))
    except (ValueError, KeyError):
        return -1


def get_network_speeds():
    total_down = 0.0
    total_up = 0.0
    count = 0
    for readings in by_router.values():
        if readings:
            total_down += readings[-1]["download_mbps"]
            total_up += readings[-1]["upload_mbps"]
            count += 1
    if count == 0:
        return 0.0, 0.0
    return round(total_down / count, 1), round(total_up / count, 1)


def get_recommendations_count():
    recs = build_recommendations()
    total = len(recs)
    important = sum(1 for r in recs if r.get("priority") == "высокий")
    return important, total


MONTHS_RU = {
    1: "января", 2: "февраля", 3: "марта", 4: "апреля",
    5: "мая", 6: "июня", 7: "июля", 8: "августа",
    9: "сентября", 10: "октября", 11: "ноября", 12: "декабря",
}


def get_last_measurement_datetime():
    try:
        ts = by_router["RTR-001"][-1]["timestamp"]
        dt = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
        return f"{dt.day} {MONTHS_RU[dt.month]} {dt.strftime('%H:%M')}"
    except (ValueError, KeyError, IndexError):
        return "—"

def force_update():
    """Принудительно добавляет новые измерения во все роутеры (без ожидания таймера)."""
    global rows, by_router
    try:
        new_rows = generate_next_measurements(by_router)
    except Exception:
        return 0
    for r in new_rows:
        rid = r["router_id"]
        by_router.setdefault(rid, []).append(r)
        rows.append(r)
    _LAST_TICK[0] = time.perf_counter()  # сбрасываем таймер, чтобы tick_update не добавил ещё раз сразу
    return len(new_rows)