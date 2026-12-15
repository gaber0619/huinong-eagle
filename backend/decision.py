"""决策引擎：把「当前湿度 + 未来趋势 + 病害」翻译成农户能执行的建议。

这是整个后端唯一一处「业务规则」集中的地方。
以后要改阈值、换作物、加规则，只动这个文件，接口和前端都不用碰。
"""

DISEASE_LABELS = {
    "leaf_spot": "叶斑病",
    "rust": "锈病",
    "blight": "枯萎病",
    "powdery_mildew": "白粉病",
}


def _trend_text(delta: float) -> str:
    if delta < -0.3:
        return "持续下降"
    if delta > 0.3:
        return "回升"
    return "基本平稳"


def build_advice(snapshot: dict, threshold: float = 18.0) -> dict:
    """返回一个给前端直接渲染的建议对象。

    level: danger / warn / ok / unknown —— 前端只认这四个，决定卡片颜色。
    """
    soil = snapshot.get("soil") or {}
    moisture = soil.get("moisture")
    prediction = snapshot.get("prediction") or {}
    values = prediction.get("values") or []
    disease = snapshot.get("disease") or []

    if moisture is None:
        return {
            "level": "unknown",
            "action": "none",
            "title": "等待数据",
            "water_mm": 0,
            "reasons": ["还没有收到土壤湿度数据"],
            "disease_risk": "unknown",
        }

    future = values[-1] if values else moisture
    delta = future - moisture
    trend = _trend_text(delta)
    reasons = [
        f"当前土壤湿度 {moisture:.1f}%，阈值 {threshold:.0f}%",
        f"未来 {prediction.get('horizon_h', len(values) or 0)} 小时预计 {future:.1f}%（{trend}）",
    ]

    if moisture < threshold and delta < -0.3:
        level, action, title = "danger", "irrigate", "建议立即灌溉"
    elif moisture < threshold:
        level, action, title = "warn", "wait", "建议延迟灌溉，观察是否返潮"
    elif future < threshold + 1.0 and delta < -0.5:
        level, action, title = "warn", "watch", "提前预警，准备灌溉"
    else:
        level, action, title = "ok", "none", "暂不需要灌溉"

    water_mm = 0
    if action == "irrigate":
        # 缺得越多，补得越多；限制在 6~20mm，避免给出离谱建议
        water_mm = max(6, min(20, round((threshold - future) * 2 + 8)))
        title = f"{title} {water_mm} mm"

    max_conf = max((d.get("confidence", 0) for d in disease), default=0)
    if max_conf >= 0.8:
        disease_risk = "high"
    elif max_conf >= 0.5:
        disease_risk = "medium"
    elif disease:
        disease_risk = "low"
    else:
        disease_risk = "none"

    if disease:
        top = max(disease, key=lambda d: d.get("confidence", 0))
        label = top.get("label") or DISEASE_LABELS.get(top.get("class"), top.get("class", "病害"))
        reasons.append(f"检测到{label}，置信度 {max_conf:.0%}，扩散风险 {disease_risk}")

    return {
        "level": level,
        "action": action,
        "title": title,
        "water_mm": water_mm,
        "reasons": reasons,
        "disease_risk": disease_risk,
    }
