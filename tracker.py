"""Nhật ký ăn uống: cộng tổng, so với mức tham khảo, chuỗi ngày/tuần và báo cáo. Không dùng AI."""
import uuid
from collections import Counter
from datetime import date, datetime, timedelta, timezone

# Giờ Việt Nam. Máy chủ Streamlit Cloud chạy giờ quốc tế nên phải cộng 7 tiếng.
VN_TIME = timezone(timedelta(hours=7))

MEALS = ["Sáng", "Trưa", "Tối", "Bữa phụ"]
WEEK_NEEDS_DAYS = 5  # một tuần "đạt" khi có ghi ít nhất 5 ngày (nhóm chọn)

# (khóa, tên, đơn vị, kiểu): "goal" nên đạt, "limit" không nên vượt, "around" nên gần mức
NUTRIENTS = [
    ("kcal", "Năng lượng", "kcal", "around"),
    ("protein", "Đạm (protein)", "g", "goal"),
    ("carb", "Tinh bột (carb)", "g", "around"),
    ("fat", "Chất béo", "g", "around"),
    ("fiber", "Chất xơ", "g", "goal"),
    ("sugar", "Đường", "g", "limit"),
    ("sodium", "Natri", "mg", "limit"),
]


def now() -> datetime:
    return datetime.now(VN_TIME)


def today() -> date:
    return now().date()


def default_meal(hour: int) -> str:
    if 4 <= hour < 10:
        return "Sáng"
    if 10 <= hour < 15:
        return "Trưa"
    if 17 <= hour < 22:
        return "Tối"
    return "Bữa phụ"


def make_entry(name: str, grams: float, meal: str, day: date, time_text: str, values: dict,
               missing: list = None) -> dict:
    """Một dòng nhật ký. values là dinh dưỡng của đúng phần đã ăn."""
    entry = {
        "id": uuid.uuid4().hex[:10], "date": day.isoformat(), "time": time_text, "meal": meal,
        "name": name, "grams": round(float(grams), 1), "missing": list(missing or []),
    }
    for key, *_ in NUTRIENTS:
        value = values.get(key)
        entry[key] = None if value is None else round(float(value), 2)
    return entry


def between(diary: list, start: date, end: date) -> list:
    """Các dòng nhật ký từ ngày start đến ngày end (tính cả hai đầu)."""
    return [e for e in diary if start.isoformat() <= e["date"] <= end.isoformat()]


def totals(entries: list) -> dict:
    return {key: sum(e.get(key) or 0 for e in entries) for key, *_ in NUTRIENTS}


def missing_names(entries: list) -> list:
    """Những thứ đã ăn mà chưa có số liệu: tổng thực tế sẽ cao hơn số đang hiện."""
    names = []
    for entry in entries:
        names += entry.get("missing", [])
    return list(dict.fromkeys(names))


def compare(eaten: dict, target: dict) -> list:
    """Chênh lệch giữa đã ăn và mức tham khảo cho từng chất."""
    rows = []
    for key, label, unit, kind in NUTRIENTS:
        goal = target[key]
        diff = eaten[key] - goal
        ratio = eaten[key] / goal if goal else 0
        if kind == "limit":
            note = f"Vượt {diff:.0f} {unit}" if diff > 0 else f"Còn được {-diff:.0f} {unit}"
        elif kind == "goal":
            note = "Đã đủ" if diff >= 0 else f"Thiếu {-diff:.0f} {unit}"
        elif abs(ratio - 1) <= 0.1:
            note = "Gần đúng mức"
        else:
            note = f"Dư {diff:.0f} {unit}" if diff > 0 else f"Còn {-diff:.0f} {unit}"
        rows.append({"key": key, "label": label, "unit": unit, "kind": kind, "eaten": eaten[key],
                     "target": goal, "diff": diff, "ratio": ratio, "note": note})
    return rows


def _runs(marks: list, step: timedelta) -> int:
    """Chuỗi liên tiếp dài nhất trong danh sách ngày đã sắp xếp."""
    best = run = 0
    previous = None
    for mark in marks:
        run = run + 1 if previous is not None and mark - previous == step else 1
        best = max(best, run)
        previous = mark
    return best


def daily_streak(diary: list, day: date):
    """(chuỗi hiện tại, chuỗi dài nhất). Hôm nay chưa ghi thì chuỗi tính đến hôm qua vẫn còn."""
    days = {date.fromisoformat(e["date"]) for e in diary}
    cursor = day if day in days else day - timedelta(days=1)
    current = 0
    while cursor in days:
        current += 1
        cursor -= timedelta(days=1)
    return current, _runs(sorted(days), timedelta(days=1))


def weekly_streak(diary: list, day: date):
    """(chuỗi tuần hiện tại, dài nhất, số ngày đã ghi trong tuần này). Tuần bắt đầu từ thứ Hai."""
    days = {date.fromisoformat(e["date"]) for e in diary}
    per_week = Counter(d - timedelta(days=d.weekday()) for d in days)
    this_week = day - timedelta(days=day.weekday())
    good = {week for week, count in per_week.items() if count >= WEEK_NEEDS_DAYS}
    cursor = this_week if this_week in good else this_week - timedelta(weeks=1)
    current = 0
    while cursor in good:
        current += 1
        cursor -= timedelta(weeks=1)
    return current, _runs(sorted(good), timedelta(weeks=1)), per_week.get(this_week, 0)


def period_range(kind: str, anchor: date):
    """Ngày đầu và ngày cuối của ngày / tuần / tháng chứa `anchor`."""
    if kind == "Ngày":
        return anchor, anchor
    if kind == "Tuần":
        start = anchor - timedelta(days=anchor.weekday())
        return start, start + timedelta(days=6)
    start = anchor.replace(day=1)
    next_month = (start + timedelta(days=32)).replace(day=1)
    return start, next_month - timedelta(days=1)


def summarize(diary: list, water: dict, start: date, end: date) -> dict:
    """Số liệu cho báo cáo. Trung bình chỉ tính trên những ngày có ghi."""
    entries = between(diary, start, end)
    by_day = {}
    for entry in entries:
        by_day.setdefault(entry["date"], []).append(entry)
    count = len(by_day)
    total = totals(entries)
    length = (end - start).days + 1
    all_days = [(start + timedelta(days=i)).isoformat() for i in range(length)]
    return {
        "start": start, "end": end, "days": length, "logged_days": count, "entries": entries,
        "total": total,
        "average": {key: value / count if count else 0 for key, value in total.items()},
        "kcal_by_day": [{"Ngày": d[8:] + "/" + d[5:7], "kcal": totals(by_day.get(d, []))["kcal"]}
                        for d in all_days],
        "meals": Counter(e["meal"] for e in entries),
        "days_with_breakfast": sum(any(e["meal"] == "Sáng" for e in day) for day in by_day.values()),
        "late_meals": sum(e["time"] >= "21:00" for e in entries),
        "meals_per_day": sum(len({e["meal"] for e in day}) for day in by_day.values()) / count if count else 0,
        "water_average": sum(water.get(d, 0) for d in all_days) / count if count else 0,
        "foods": Counter(e["name"] for e in entries).most_common(5),
        "missing": missing_names(entries),
    }


def remarks(summary: dict, target: dict = None) -> list:
    """Nhận xét theo quy tắc, dùng được khi không có khóa AI."""
    count = summary["logged_days"]
    if not count:
        return ["Chưa có dữ liệu trong khoảng này. Hãy ghi bữa ăn ở tab **Hôm nay**."]
    lines = [f"Bạn đã ghi {count}/{summary['days']} ngày."]
    if count > 1 and summary["days_with_breakfast"] < count * 0.7:
        lines.append(f"Chỉ {summary['days_with_breakfast']}/{count} ngày có bữa sáng. Thử ăn sáng đều hơn.")
    if summary["late_meals"]:
        lines.append(f"Có {summary['late_meals']} lần ăn sau 21 giờ.")
    if target:
        average = summary["average"]
        ratio = average["kcal"] / target["kcal"]
        if ratio > 1.1:
            lines.append(f"Năng lượng trung bình cao hơn mức tham khảo {average['kcal'] - target['kcal']:.0f} kcal/ngày.")
        elif ratio < 0.9:
            lines.append(f"Năng lượng trung bình thấp hơn mức tham khảo {target['kcal'] - average['kcal']:.0f} kcal/ngày "
                         "(cũng có thể do chưa ghi đủ).")
        else:
            lines.append("Năng lượng trung bình gần đúng mức tham khảo.")
        if average["protein"] < target["protein"] * 0.8:
            lines.append("Đạm còn thiếu nhiều. Thêm trứng, ức gà, cá, đậu hũ hoặc sữa.")
        if average["fiber"] < target["fiber"] * 0.8:
            lines.append("Chất xơ còn thấp. Thêm rau, trái cây, đậu, gạo lứt.")
        if average["sugar"] > target["sugar"]:
            lines.append("Đường (tính cả đường tự nhiên) đang cao. Bớt nước ngọt, trà sữa, sữa đặc.")
        if average["sodium"] > target["sodium"]:
            lines.append("Natri (muối) đang cao. Bớt nước mắm, mì gói, đồ chế biến sẵn.")
        if summary["water_average"] < target["water"] * 0.8:
            lines.append("Nước uống ghi nhận còn ít.")
    if summary["missing"]:
        lines.append(f"Chưa có số liệu cho: {', '.join(summary['missing'])}; tổng thực tế cao hơn.")
    return lines
