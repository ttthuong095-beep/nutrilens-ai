"""Tính mức tham khảo hằng ngày theo hồ sơ cá nhân. Toàn bộ là công thức, KHÔNG dùng AI.

Nguồn các con số:
  [1] Mifflin và St Jeor (1990): công thức năng lượng khi nghỉ (BMR).
  [2] Hệ số vận động 1,2 – 1,9: cách dùng phổ biến đi kèm công thức [1].
  [3] AHA/ACC/TOS 2013: muốn giảm cân thì ăn ít hơn khoảng 500–750 kcal mỗi ngày.
  [4] Harvard Health: không ăn dưới 1200 (nữ) / 1500 (nam) kcal nếu không có chuyên môn theo dõi.
  [5] Iraki và cộng sự 2019: muốn tăng cơ thì ăn dư khoảng 10–20%.
  [6] ISSN 2017: người có tập luyện cần khoảng 1,4–2,0 g đạm cho mỗi kg cân nặng.
  [7] IOM (Mỹ): đạm 10–35%, béo 20–35%, tinh bột 45–65% năng lượng; xơ 14 g mỗi 1000 kcal.
  [8] WHO: xơ ít nhất 25 g, đường tự do dưới 10% năng lượng, natri dưới 2000 mg (muối dưới 5 g);
      vận động 150–300 phút mỗi tuần và tập cơ ít nhất 2 ngày.
  [9] EFSA 2010: tổng nước mỗi ngày nữ 2,0 L, nam 2,5 L (tính cả nước trong thức ăn).

Những con số do nhóm tự chọn (không lấy thẳng từ nguồn) đều có chú thích "nhóm chọn".
"""
from typing import Dict, List

SEXES = ["Nữ", "Nam"]

ACTIVITY = {  # khóa -> (mô tả, hệ số [2])
    "sedentary": ("Ít vận động: ngồi học, ít đi lại", 1.2),
    "light": ("Nhẹ: tập 1–3 buổi mỗi tuần", 1.375),
    "moderate": ("Vừa: tập 3–5 buổi mỗi tuần", 1.55),
    "active": ("Nhiều: tập 6–7 buổi mỗi tuần", 1.725),
    "very": ("Rất nhiều: tập nặng hoặc lao động tay chân", 1.9),
}

GOALS = {
    "auto": "Chưa biết, tư vấn giúp mình",
    "maintain": "Giữ cân, ăn lành mạnh",
    "lose_fat": "Giảm cân, giảm mỡ",
    "gain_muscle": "Tăng cơ",
    "gain_weight": "Tăng cân",
    "recomp": "Săn chắc: giảm mỡ, giữ hoặc tăng cơ",
}

DIETS = {
    "auto": "Chưa biết, tư vấn giúp mình",
    "balanced": "Ăn cân bằng",
    "high_protein": "Nhiều đạm",
    "low_carb": "Bớt tinh bột",
    "vegetarian": "Ăn chay",
    "if16_8": "Nhịn ăn gián đoạn 16:8",
}

CONDITIONS = {
    "pregnant": "Đang mang thai hoặc cho con bú",
    "diabetes": "Tiểu đường",
    "kidney": "Bệnh thận",
    "heart": "Tim mạch hoặc huyết áp",
    "eating": "Từng bị rối loạn ăn uống",
}

KCAL_PER_KG = 7700  # ước lượng thô: 1 kg mỡ cơ thể ≈ 7700 kcal
MAX_DEFICIT = 750   # [3]
MIN_KCAL = {"Nữ": 1200, "Nam": 1500}  # [4]


def bmi(profile: dict) -> float:
    height = profile["height_cm"] / 100
    return profile["weight_kg"] / (height * height)


def bmi_label(value: float) -> str:
    """Ngưỡng dành cho người châu Á (WHO khu vực Tây Thái Bình Dương)."""
    if value < 18.5:
        return "thiếu cân"
    if value < 23:
        return "bình thường"
    if value < 25:
        return "thừa cân"
    return "béo phì"


def recommend(profile: dict) -> dict:
    """Tư vấn như huấn luyện viên cho người chưa biết nên theo chế độ nào (theo quy tắc, không AI)."""
    value = bmi(profile)
    active = profile["activity"] in ("moderate", "active", "very")
    reasons = [f"BMI của bạn là {value:.1f} ({bmi_label(value)})."]
    if profile["age"] < 18:
        goal = "maintain"
        reasons.append("Bạn dưới 18 tuổi, đang lớn nên ưu tiên ăn đủ, không ăn kiêng.")
    elif value < 18.5:
        goal = "gain_weight"
        reasons.append("Cân nặng đang thấp, nên tăng cân từ từ bằng đủ bữa và đủ đạm.")
    elif value >= 23:
        goal = "lose_fat"
        reasons.append("Giảm mỡ từ từ (khoảng 0,5 kg mỗi tuần) và tập để giữ cơ.")
    elif active:
        goal = "gain_muscle"
        reasons.append("Cân nặng ổn và bạn tập đều, phù hợp để tăng cơ.")
    else:
        goal = "recomp"
        reasons.append("Cân nặng ổn, nên ăn đủ đạm và bắt đầu tập tạ để săn chắc.")
    if "vegetarian" == profile.get("diet"):
        diet = "vegetarian"
    else:
        diet = "high_protein" if goal == "gain_muscle" and active else "balanced"
    reasons.append(f"Chế độ gợi ý: {DIETS[diet].lower()}, vì dễ theo và không phải bỏ nhóm thức ăn nào.")
    return {"goal": goal, "diet": diet, "reasons": reasons}


def workout_plan(goal: str) -> List[str]:
    """Gợi ý tập luyện đi kèm, dựa trên khuyến cáo vận động của WHO [8]."""
    base = ["Vận động vừa (đi bộ nhanh, đạp xe) 150–300 phút mỗi tuần."]
    if goal in ("gain_muscle", "recomp", "gain_weight"):
        return ["Tập tạ hoặc kháng lực 3 buổi mỗi tuần, cách ngày (chân, đẩy, kéo)."] + base + [
            "Ngủ 7–9 tiếng để cơ hồi phục."]
    if goal == "lose_fat":
        return base + ["Tập tạ ít nhất 2 buổi mỗi tuần để giữ cơ khi giảm mỡ.",
                       "Tăng số bước đi bộ hằng ngày, đi cầu thang bộ."]
    return base + ["Tập cơ (tạ, chống đẩy, squat) ít nhất 2 ngày mỗi tuần."]


BEGINNER_STEPS = [
    "Calo là đơn vị năng lượng của thức ăn. Ăn nhiều hơn mức tiêu hao thì tăng cân, ít hơn thì giảm.",
    "Tuần 1: chỉ ghi lại mọi thứ bạn ăn, chưa cần đổi gì.",
    "Tuần 2: mỗi bữa có một phần đạm (trứng, thịt, cá, đậu) và một phần rau.",
    "Tuần 3: chỉnh khẩu phần cơm, bún, dầu mỡ để gần mức năng lượng tham khảo.",
    "Tuần 4: cân vào buổi sáng vài lần, lấy trung bình, rồi chỉnh nhẹ khẩu phần nếu cần.",
]


def compute(profile: dict) -> dict:
    """Mức tham khảo mỗi ngày. Trả về cả các lưu ý an toàn để hiện cho người dùng."""
    notes: List[str] = []
    advice = recommend(profile)
    goal = advice["goal"] if profile["goal"] == "auto" else profile["goal"]
    diet = advice["diet"] if profile["diet"] == "auto" else profile["diet"]
    weight, sex, age = profile["weight_kg"], profile["sex"], profile["age"]
    conditions = set(profile.get("conditions", []))

    # 1. Năng lượng [1][2]
    bmr = 10 * weight + 6.25 * profile["height_cm"] - 5 * age + (5 if sex == "Nam" else -161)
    tdee = bmr * ACTIVITY[profile["activity"]][1]

    # 2. An toàn trước, mục tiêu sau
    cutting = goal in ("lose_fat", "recomp")
    if age < 18:
        notes.append("Công thức này dành cho người trưởng thành. Dưới 18 tuổi, hãy hỏi phụ huynh và "
                     "bác sĩ dinh dưỡng; ứng dụng không đặt mức ăn kiêng.")
        goal, cutting = "maintain", False
    if conditions:
        names = ", ".join(CONDITIONS[c].lower() for c in conditions if c in CONDITIONS)
        notes.append(f"Bạn chọn: {names}. Hãy hỏi bác sĩ trước khi đổi cách ăn; các con số dưới đây "
                     "chỉ để tham khảo.")
        if cutting:
            goal, cutting = "maintain", False
    if cutting and bmi(profile) < 18.5:
        notes.append("BMI của bạn đang thấp nên ứng dụng không đặt mức giảm cân.")
        goal, cutting = "maintain", False

    target_weight = profile.get("target_weight") or weight
    weeks = profile.get("weeks") or 12
    kcal = tdee
    if goal == "lose_fat":
        change = max(weight - target_weight, 0)
        deficit = change * KCAL_PER_KG / (weeks * 7) if change else 500  # 500: mức thấp của [3]
        if deficit > MAX_DEFICIT:
            deficit = MAX_DEFICIT
            real_weeks = change * KCAL_PER_KG / (deficit * 7)
            notes.append(f"Giảm {change:g} kg trong {weeks} tuần là quá nhanh. Ứng dụng giới hạn ăn ít hơn "
                         f"{MAX_DEFICIT} kcal mỗi ngày, dự kiến cần khoảng {real_weeks:.0f} tuần.")
        kcal = tdee - deficit
        floor = MIN_KCAL[sex]
        if kcal < floor:
            kcal = min(floor, tdee)
            notes.append(f"Không đặt mức dưới {floor} kcal mỗi ngày. Muốn giảm thêm thì tăng vận động.")
    elif goal == "recomp":
        kcal = max(tdee * 0.9, min(MIN_KCAL[sex], tdee))  # ăn ít hơn nhẹ 10% (nhóm chọn)
    elif goal == "gain_muscle":
        kcal = tdee * 1.10  # [5]
    elif goal == "gain_weight":
        change = max(target_weight - weight, 0)
        surplus = change * KCAL_PER_KG / (weeks * 7) if change else tdee * 0.10
        if surplus > tdee * 0.20:
            surplus = tdee * 0.20
            notes.append("Tăng cân nhanh quá thì phần lớn là mỡ, nên ứng dụng giới hạn ăn dư 20% [5].")
        kcal = tdee + surplus

    # 3. Đạm [6]: g cho mỗi kg cân nặng (mức cụ thể trong khoảng là nhóm chọn)
    if "kidney" in conditions:
        per_kg = 0.8
        notes.append("Người bệnh thận không nên tự tăng đạm. Lượng đạm phải do bác sĩ quyết định.")
    elif age < 18:
        per_kg = 1.0
    elif diet == "high_protein":
        per_kg = 2.0
    elif goal in ("gain_muscle", "recomp", "lose_fat"):
        per_kg = 1.6
    elif profile["activity"] in ("moderate", "active", "very"):
        per_kg = 1.4
    else:
        per_kg = 1.0
    protein = min(per_kg * weight, kcal * 0.35 / 4)  # không quá 35% năng lượng [7]

    # 4. Béo và tinh bột [7]: 1 g béo = 9 kcal, 1 g đạm hoặc tinh bột = 4 kcal
    fat_share = 0.35 if diet == "low_carb" else 0.25
    fat = kcal * fat_share / 9
    carb = max(kcal - protein * 4 - fat * 9, 0) / 4

    if diet == "if16_8":
        notes.append("16:8 nghĩa là ăn trong 8 tiếng, nhịn 16 tiếng. Không hợp với người tiểu đường, "
                     "mang thai, dưới 18 tuổi hoặc từng rối loạn ăn uống.")

    meals = profile.get("meals_per_day") or 3
    return {
        "bmr": bmr, "tdee": tdee, "goal": goal, "diet": diet, "bmi": bmi(profile),
        "kcal": kcal, "protein": protein, "fat": fat, "carb": carb,
        "fiber": max(25, 14 * kcal / 1000),           # [7][8]
        "sugar": kcal * 0.10 / 4,                     # [8] giới hạn trên
        "sodium": 2000,                               # [8] giới hạn trên (mg)
        "water_total": 2500 if sex == "Nam" else 2000,  # [9]
        "water": 2000 if sex == "Nam" else 1600,      # phần uống ≈ 80% tổng [9]
        "meals": meals, "kcal_per_meal": kcal / meals, "per_kg": protein / weight, "notes": notes,
    }


def describe(profile: dict, target: Dict) -> str:
    """Tóm tắt hồ sơ thành vài dòng chữ (dùng khi người dùng cho phép gửi kèm cho AI)."""
    allergies = ", ".join(profile.get("allergies", [])) or "không"
    conditions = ", ".join(CONDITIONS[c] for c in profile.get("conditions", []) if c in CONDITIONS) or "không"
    return (
        f"Giới tính {profile['sex']}, {profile['age']} tuổi, cao {profile['height_cm']} cm, "
        f"nặng {profile['weight_kg']} kg (BMI {target['bmi']:.1f}).\n"
        f"Vận động: {ACTIVITY[profile['activity']][0]}. Số bữa mỗi ngày: {target['meals']}.\n"
        f"Mục tiêu: {GOALS[target['goal']]}. Chế độ: {DIETS[target['diet']]}. "
        f"Dị ứng: {allergies}. Bệnh lý: {conditions}.\n"
        f"Mức tham khảo mỗi ngày: {target['kcal']:.0f} kcal, đạm {target['protein']:.0f} g, "
        f"tinh bột {target['carb']:.0f} g, béo {target['fat']:.0f} g, xơ {target['fiber']:.0f} g, "
        f"nước uống {target['water']} ml."
    )
