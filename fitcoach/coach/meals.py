"""中文就餐组合；份量是模板示例，食材和限制校验不交给模型。"""
from copy import deepcopy
import re

from .domain import local_today
from .knowledge import retrieve
from .llm import structured_coach


SCENES = ["食堂", "外卖", "自己做"]
MEALTIMES = ["早餐", "午餐", "晚餐"]
FOODS = {
    "rice": {"name": "米饭", "portion": "一小碗", "group": "主食", "tags": [], "vegan": True},
    "bread": {"name": "配料明确的全麦面包", "portion": "两片", "group": "主食", "tags": ["wheat"], "vegan": True,
              "check": "确认配料无奶、蛋、坚果或大豆添加；不能只看包装名称。"},
    "corn": {"name": "蒸玉米", "portion": "一根中等大小", "group": "主食", "tags": [], "vegan": True},
    "sweetpotato": {"name": "蒸红薯", "portion": "一拳头大小", "group": "主食", "tags": [], "vegan": True},
    "millet": {"name": "小米粥", "portion": "一中碗", "group": "主食", "tags": [], "vegan": True},
    "egg": {"name": "水煮鸡蛋", "portion": "一至两个", "group": "蛋白质食物", "tags": ["egg"], "vegan": False},
    "milk": {"name": "原味牛奶", "portion": "一盒（约250毫升）", "group": "蛋白质食物", "tags": ["dairy"], "vegan": False},
    "soymilk": {"name": "无糖豆浆", "portion": "一杯", "group": "蛋白质食物", "tags": ["soy"], "vegan": True},
    "tofu": {"name": "清炖豆腐", "portion": "一掌心大小的一份", "group": "蛋白质食物", "tags": ["soy"], "vegan": True},
    "beans": {"name": "熟芸豆", "portion": "半至一小碗", "group": "蛋白质食物", "tags": [], "vegan": True,
              "check": "选择彻底煮熟、配料明确的芸豆；不把生豆直接食用。"},
    "chicken": {"name": "清蒸或水煮鸡肉", "portion": "一掌心大小的一份", "group": "蛋白质食物", "tags": [], "vegan": False},
    "fish": {"name": "清蒸鱼", "portion": "一掌心大小的一份", "group": "蛋白质食物", "tags": ["fish"], "vegan": False},
    "greens": {"name": "清炒或水煮青菜", "portion": "一拳头左右", "group": "蔬菜", "tags": [], "vegan": True},
    "carrot": {"name": "熟胡萝卜", "portion": "一拳头左右", "group": "蔬菜", "tags": [], "vegan": True},
    "tomato": {"name": "番茄", "portion": "一个中等大小", "group": "蔬果", "tags": [], "vegan": True},
    "apple": {"name": "苹果", "portion": "一个小至中等大小", "group": "蔬果", "tags": [], "vegan": True},
    "banana": {"name": "香蕉", "portion": "一根小至中等大小", "group": "蔬果", "tags": [], "vegan": True},
}

ALLERGEN_NAMES = {"egg": "鸡蛋", "dairy": "奶类", "soy": "大豆及豆制品", "wheat": "小麦/麸质",
                  "peanut": "花生", "nuts": "树坚果", "fish": "鱼类", "shellfish": "虾蟹贝类", "sesame": "芝麻"}
ALIASES = {
    "egg": ["鸡蛋", "蛋清", "蛋黄", "蛋类", "鸡蛋白", "egg", "eggs"],
    "dairy": ["乳制品", "牛奶", "牛乳", "奶类", "乳糖", "酸奶", "dairy", "milk"],
    "soy": ["豆制品", "大豆", "黄豆", "豆浆", "豆腐", "soy", "soya"],
    "wheat": ["小麦", "麸质", "面粉", "面食", "gluten", "wheat"],
    "peanut": ["花生", "peanut", "peanuts"],
    "nuts": ["坚果", "核桃", "杏仁", "腰果", "榛子", "nut", "nuts"],
    "fish": ["鱼类", "鱼肉", "鱼", "fish"],
    "shellfish": ["贝类", "甲壳类", "虾", "蟹", "shellfish"],
    "sesame": ["芝麻", "sesame"],
}
REASONS = {
    "balanced": "这份组合同时安排了主食、蛋白质食物和蔬果，便于实践食物多样化。[WHO-DIET]",
    "regular": "先把规律进餐和常见食材组合稳定下来，不靠跳过一餐完成目标。[WHO-DIET]",
    "protein": "每餐有一个明确的蛋白质食物，便于安排全天摄入；这份菜单没有计算或保证蛋白质克数。[ISSN-PROTEIN-2017]",
    "vegetarian": "这份素食模板用植物食物组合，保留主食和蔬果，全天仍需关注食物多样化。[WHO-DIET]",
    "simple": "组合中的食材可单独选择，更方便核对配料、替换缺货项目和重复准备。",
}
TIPS = {
    "portion": "这些份量只帮助看懂一餐如何组合；吃完观察饱腹感和训练感受，再结合全天饮食调整。",
    "budget": "先询问单品价格，优先当季蔬菜和常见蛋白质食物，超出预算就使用下方替换。",
    "sauce": "优先能看清食材的做法，酱汁单放，饮料可选白水。",
}


def parse_restrictions(text):
    raw = str(text or "").strip().lower()
    if raw in {"", "无", "没有", "无过敏", "无忌口", "暂无", "没有过敏", "无特殊限制"}:
        return {"tags": [], "unknown": [], "raw": raw}
    # 海鲜是一个常见但范围较宽的输入，按鱼和虾蟹贝类共同排除。
    found = {"fish", "shellfish"} if "海鲜" in raw else set()
    residual = raw.replace("海鲜", "")
    matches = sorted(((alias, tag) for tag, aliases in ALIASES.items() for alias in aliases), key=lambda v: -len(v[0]))
    for alias, tag in matches:
        if alias in residual:
            found.add(tag)
            residual = residual.replace(alias, "")
    residual = re.sub(r"不耐受|不能吃|不可以吃|不吃|过敏原|过敏|忌口|严重|轻微|食物|以及|还有|和|及|对|有|类|的", "", residual)
    unknown = [v.strip() for v in re.split(r"[,，、;；/\s]+", residual) if v.strip()]
    return {"tags": sorted(found), "unknown": unknown, "raw": raw}


def _allowed(food_id, p, restrictions):
    food = FOODS[food_id]
    if p.diet == "素食" and not food["vegan"]:
        return False
    if set(food["tags"]) & set(restrictions["tags"]):
        return False
    # 面包常含未写在名称里的蛋奶大豆；有限目录无法认证，相关限制时直接不用。
    if food_id == "bread" and (p.diet == "素食" or set(restrictions["tags"]) & {"egg", "dairy", "soy", "nuts", "peanut", "sesame"}):
        return False
    return True


def _item(food_id):
    return {"id": food_id, **deepcopy(FOODS[food_id])}


def meal_sources():
    return [d for d in retrieve("饮食 蛋白质", limit=6) if d["id"] in {"WHO-DIET", "ISSN-PROTEIN-2017"}]


def build_meals(p, scene="食堂", meal="午餐", budget=None):
    if scene not in SCENES or meal not in MEALTIMES:
        raise ValueError("请选择有效的就餐场景和餐次。")
    if budget is not None and (type(budget) not in (int, float) or not 5 <= budget <= 200):
        raise ValueError("预算应在5至200元之间，或选择不限制。")
    restrictions = parse_restrictions(p.allergies)
    result = {"scene": scene, "meal": meal, "budget": budget, "restrictions": restrictions,
              "profile_signature": {"diet": p.diet, "allergies": p.allergies.strip()},
              "options": [], "sources": meal_sources(), "portion_note": "份量是一般搭配示例，不是按体重计算的食谱或这餐的热量。",
              "budget_note": "按经济食材优先排列，实际价格请向窗口或商家确认。" if budget is not None else "食材价格随地点和供应变化，先核对实际价格。"}
    if restrictions["unknown"]:
        result["clarification"] = "还需要确认这些饮食限制指哪些具体食材：" + "、".join(restrictions["unknown"]) + "。请先在档案中写清楚，再生成食物组合。"
        return result
    is_breakfast = meal == "早餐"
    proteins = ["egg", "soymilk", "milk", "tofu", "beans"] if is_breakfast else ["chicken", "tofu", "egg", "fish", "beans"]
    if budget is not None and budget <= 15:
        proteins = ["tofu", "egg", "beans", "soymilk", "milk"] if is_breakfast else ["tofu", "egg", "beans", "chicken", "fish"]
    if p.diet == "素食":
        proteins = ["soymilk", "tofu", "beans"] if is_breakfast else ["tofu", "beans", "soymilk"]
    proteins = [v for v in proteins if _allowed(v, p, restrictions)]
    mains = ["bread", "corn", "sweetpotato", "millet"] if is_breakfast else ["rice", "corn", "sweetpotato"]
    mains = [v for v in mains if _allowed(v, p, restrictions)]
    if not proteins or not mains:
        result["clarification"] = "当前目录没有足够的合适食物。请补充你已经确认可以吃的主食和蛋白质食物，不自动放宽限制。"
        return result
    for i in range(3):
        main, protein = mains[i % len(mains)], proteins[i % len(proteins)]
        vegetables = ["apple", "banana", "tomato"][i:i + 1] if is_breakfast else ["greens", "carrot"]
        ids = [main, protein, *vegetables]
        foods = [_item(v) for v in ids]
        title = "＋".join(FOODS[v]["name"] for v in ids[:2])
        excluded = "、".join(ALLERGEN_NAMES[v] for v in restrictions["tags"])
        order = "，".join(f'{v["name"]}{v["portion"]}' for v in foods) + "。调味清淡，酱汁单放，配白水。"
        if excluded:
            order += f"我需要避开{excluded}，请核对所有配料、调味料和同锅同铲接触；无法确认就不下单。"
        if p.diet == "素食":
            order += "请不要加入肉汤、肉末、鱼虾、蛋奶或蚝油。"
        if scene == "食堂":
            steps = [f'先问窗口有没有{FOODS[protein]["name"]}，再配{FOODS[main]["name"]}和' + "、".join(FOODS[v]["name"] for v in vegetables) + "。",
                     "按点单句询问做法和配料；没有同款时使用下方替换。", "取餐后看实际份量，吃完记录饱腹感，不以这份模板硬性限量。"]
        elif scene == "外卖":
            steps = [f'先搜索中式自选套餐，确认能分别选择{FOODS[main]["name"]}、{FOODS[protein]["name"]}和蔬果。',
                     "把点单句发给商家并确认回复；套餐图片不能用来判断配料或实际份量。", "收到后检查是否与确认内容一致；不匹配时先联系商家。"]
        else:
            cooking = {"egg": "鸡蛋充分煮熟后剥壳。", "milk": "牛奶按包装储存要求取用，不用含糖奶饮料冒充原味牛奶。",
                       "soymilk": "选择配料明确、已熟制的无糖豆浆；自制豆浆应充分煮熟。",
                       "tofu": "豆腐切块，和少量水一起炖至充分热透，不额外加入肉末。",
                       "beans": "选配料明确的即食熟芸豆，或按包装将干豆彻底煮熟；不吃生豆或半熟豆。",
                       "chicken": "鸡肉与即食蔬果分开处理，清蒸或水煮至彻底熟透，再清洗用过的刀板。",
                       "fish": "鱼清蒸至彻底熟透，去除可见鱼刺；不要用处理生鱼的工具接触即食蔬果。"}[protein]
            steps = ["先准备" + "、".join(FOODS[v]["name"] for v in ids) + "；缺货时按下方替换。",
                     f'先准备{FOODS[main]["name"]}。' + cooking,
                     "蔬菜充分加热、鲜果清洗后按示例装盘；单独调味，剩余食材及时妥善冷藏。"]
        swaps = []
        for category, current, pool in [("主食", main, mains), ("蛋白质食物", protein, proteins)]:
            alternatives = [_item(v) for v in pool if v != current][:2]
            if alternatives:
                swaps.append({"category": category, "from": FOODS[current]["name"], "options": alternatives,
                              "note": "按所列示例份量换，不代表营养含量完全相等。"})
        option = {"id": f"{scene}-{meal}-{i}", "title": title, "foods": foods, "food_ids": ids,
                  "ordering": order, "steps": steps, "swaps": swaps,
                  "first_step": steps[0], "reason_ids": ["balanced", "vegetarian" if p.diet == "素食" else "protein", "simple"],
                  "tip_id": "budget" if budget is not None else "portion"}
        result["options"].append(option)
    if restrictions["tags"]:
        result["restriction_note"] = "已避开目录中明确含有上述食材的组合；不等于菜品安全认证。商家调味和交叉接触仍须逐项确认。"
    if p.diet == "素食":
        result["vegetarian_note"] = "此处按不含肉、鱼、蛋、奶的素食模板筛选；未自动替你判断长期营养是否充足。"
    return result


def choose_meal(workspace, plan, option_id):
    """只允许保存当前候选项；重复点选不会重复写饮食记录。"""
    option = next((v for v in plan["options"] if v["id"] == option_id), None)
    if option is None:
        raise ValueError("这份组合已变更，请重新选择。")
    updated = deepcopy(workspace)
    day = local_today().isoformat()
    updated["meal_choice"] = {"day": day, "scene": plan["scene"], "meal": plan["meal"], "option": deepcopy(option),
                              "portion_note": plan["portion_note"], "restrictions": deepcopy(plan["restrictions"]),
                              "profile_signature": deepcopy(plan["profile_signature"])}
    rows = updated.setdefault("meal_notes", [])
    rows[:] = [row for row in rows if not (row.get("kind") == "choice" and row.get("day") == day and row.get("meal") == plan["meal"])]
    rows.append({"day": day, "meal": plan["meal"], "kind": "choice", "note": "已选搭配（尚未确认吃过）：" + option["title"]})
    updated["meal_notes"] = rows[-60:]
    updated.pop("meal_ai_rationale", None)
    return updated


def meal_rationale(option, docs, question="", use_ai=False, api_key="", model=""):
    """AI 只组合受控依据片段，不允许添加食品、份量、热量或安全承诺。"""
    chosen_reasons = list(option["reason_ids"])
    tip = option["tip_id"]
    origin = "本地搭配解释"
    if use_ai:
        result, status = structured_coach('只输出 {"reason_ids":["从allowed_reason_ids选1至3个"],"tip_id":"从allowed_tip_ids选一个",'
            '"source_ids":["选择所用的来源ID"]}。根据问题选择最相关的已有理由和提醒，不输出自由文本、食物或份量，不新增建议。',
            {"option": {"title": option["title"], "foods": option["foods"]}, "question": question[:1000],
             "allowed_reason_ids": chosen_reasons, "reasons": {v: REASONS[v] for v in chosen_reasons},
             "allowed_tip_ids": [tip, "sauce"], "tips": {v: TIPS[v] for v in [tip, "sauce"]}, "sources": docs}, api_key, model)
        allowed_sources = {v["id"] for v in docs}
        valid = (isinstance(result, dict) and set(result) == {"reason_ids", "tip_id", "source_ids"}
                 and isinstance(result.get("reason_ids"), list) and 1 <= len(result["reason_ids"]) <= 3
                 and all(isinstance(v, str) and v in chosen_reasons for v in result["reason_ids"])
                 and isinstance(result.get("tip_id"), str) and result["tip_id"] in {tip, "sauce"}
                 and isinstance(result.get("source_ids"), list) and result["source_ids"]
                 and all(isinstance(v, str) and v in allowed_sources for v in result["source_ids"]))
        if valid:
            required_sources = set(re.findall(r"\[([A-Z][A-Z0-9-]+)\]", " ".join(REASONS[v] for v in result["reason_ids"])))
            valid = required_sources <= set(result["source_ids"])
        if valid:
            chosen_reasons, tip = list(dict.fromkeys(result["reason_ids"])), result["tip_id"]
            origin = "AI 已根据你的问题选择解释；食物和份量仍由已校验的目录提供。"
        else:
            origin = status + " 使用本地搭配解释。"
    return {"text": "\n\n".join([*(REASONS[v] for v in chosen_reasons), TIPS[tip]]), "origin": origin, "sources": docs}
