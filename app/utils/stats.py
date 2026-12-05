"""统计分析模块：对结构化食谱做应用统计处理。

用 Pandas 完成三类统计，并用 Matplotlib 生成图表：
1. 营养元素占比 —— 蛋白质 / 脂肪 / 碳水化合物的比例（饼图）
2. 卡路里与成本 —— 单餐总热量、单份成本、多人份总成本（柱状图）
3. 食材利用率 —— 输入食材在食谱中的使用频次（柱状图）

约定：
- 所有函数接收 main.Recipe 对象 + 原始输入食材文本。
- 图表函数返回 matplotlib.figure.Figure，供 Streamlit 的 st.pyplot 渲染。
"""

from __future__ import annotations

import os

import matplotlib
import pandas as pd

# 无 GUI 环境下使用非交互式后端（Streamlit 内必须）
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

# ---------------------------------------------------------------------------
# 中文字体适配：优先加载项目内置的 Noto Sans SC 字体文件，
# 不依赖系统字体，确保本地与 Streamlit Cloud（Linux 服务器）图表中文均不乱码。
# ---------------------------------------------------------------------------
_FONT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),  # app/
    "assets",
    "NotoSansSC-Regular.otf",
)

if os.path.exists(_FONT_PATH):
    font_manager.fontManager.addfont(_FONT_PATH)
    _font_name = font_manager.FontProperties(fname=_FONT_PATH).get_name()
    plt.rcParams["font.sans-serif"] = [_font_name, "DejaVu Sans"]
else:
    # 兜底：字体文件缺失时退回常见系统中文字体
    plt.rcParams["font.sans-serif"] = [
        "Microsoft YaHei",
        "SimHei",
        "PingFang SC",
        "Noto Sans CJK SC",
        "DejaVu Sans",
    ]
plt.rcParams["axes.unicode_minus"] = False  # 正确显示负号


# ---------------------------------------------------------------------------
# 1. 营养元素统计（饼图）
# ---------------------------------------------------------------------------
def nutrition_ratio_pie(recipe) -> "plt.Figure":
    """统计蛋白质 / 脂肪 / 碳水化合物的质量占比（克数比例）并绘制饼图。

    口径：直接按三大营养素的克数计算占比，直观反映「这顿饭吃进多少蛋白/脂肪/碳水」。
    """
    n = recipe.nutrition
    grams = {
        "蛋白质": n.protein,
        "脂肪": n.fat,
        "碳水化合物": n.carbs,
    }
    total = sum(grams.values())

    # 用 Pandas 组织数据，便于后续扩展（例如输出成表）
    df = pd.DataFrame(
        {"营养素": list(grams.keys()), "重量(g)": list(grams.values())}
    )
    df["占比"] = df["重量(g)"] / total * 100

    fig, ax = plt.subplots(figsize=(5, 4))
    colors = ["#e74c3c", "#f1c40f", "#2ecc71"]
    wedges, _texts, autotexts = ax.pie(
        df["重量(g)"],
        labels=df["营养素"],
        autopct="%1.1f%%",
        startangle=90,
        colors=colors,
        wedgeprops={"edgecolor": "white", "linewidth": 1.5},
    )
    for at in autotexts:
        at.set_color("white")
        at.set_fontsize(11)
    ax.set_title("三大宏量营养素质量占比", fontsize=13, fontweight="bold")
    ax.axis("equal")
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# 2. 卡路里与成本计算（柱状图）
# ---------------------------------------------------------------------------
def calories_cost_bar(recipe, servings: int = 2) -> tuple[float, float, float, "plt.Figure"]:
    """计算单餐总热量、单份成本、多人份成本，并绘制对比柱状图。

    Returns:
        (total_calories, per_serving_cost, total_cost, figure)
    """
    # 食材明细转 DataFrame
    df = pd.DataFrame(
        [
            {"食材": ing.name, "用量": ing.amount, "单价": ing.unit_price}
            for ing in recipe.ingredients
        ]
    )
    # 单份成本 = 所有食材单价之和（单价按「每份用量」口径，模型已折算）
    per_serving_cost = df["单价"].sum()
    total_cost = per_serving_cost * servings

    # 单份总热量直接取自结构化输出
    per_serving_cal = recipe.nutrition.calories
    total_calories = per_serving_cal * servings

    # 柱状图：单份 vs 多人份
    fig, ax = plt.subplots(figsize=(5, 4))
    labels = [f"单份(1人)", f"{servings}人份"]
    cal_values = [per_serving_cal, total_calories]
    cost_values = [per_serving_cost, total_cost]

    x = range(len(labels))
    width = 0.35
    ax.bar([i - width / 2 for i in x], cal_values, width, label="热量(kcal)", color="#e74c3c")
    ax.bar([i + width / 2 for i in x], cost_values, width, label="成本(元)", color="#3498db")

    ax.set_xticks(list(x))
    ax.set_xticklabels(labels)
    ax.set_title("单餐热量与成本估算", fontsize=13, fontweight="bold")
    ax.legend()
    ax.set_ylabel("数值")
    for i in x:
        ax.text(i - width / 2, cal_values[i], f"{cal_values[i]:.0f}", ha="center", va="bottom")
        ax.text(i + width / 2, cost_values[i], f"{cost_values[i]:.1f}", ha="center", va="bottom")
    fig.tight_layout()

    return total_calories, per_serving_cost, total_cost, fig


# ---------------------------------------------------------------------------
# 3. 食材利用率分析（柱状图）
# ---------------------------------------------------------------------------
def _normalize(name: str) -> str:
    """轻量归一化：去掉常见冗余字符，便于食材名匹配。"""
    return name.strip()


def ingredient_usage_bar(recipes, identified_ingredients) -> tuple[pd.DataFrame, "plt.Figure"]:
    """统计「识别出的食材」在所有候选菜谱中的使用频次，绘制柱状图。

    命中规则：某食材若出现在任意一道菜的食材清单名称中，计数 +1。
    因此同一食材最多被计数 len(recipes) 次，反映它的「利用率」。

    Args:
        recipes: 候选菜谱列表（每个是 main.Recipe）。
        identified_ingredients: 识别出的食材名称列表（来自文字+图片）。

    Returns:
        (使用频次 DataFrame, 柱状图)
    """
    used_names = [ing.name for r in recipes for ing in r.ingredients]

    rows = []
    for u in identified_ingredients:
        uu = _normalize(u)
        if not uu:
            continue
        # 该食材在所有菜谱中出现的次数
        count = sum(1 for name in used_names if uu in name or name in uu)
        rows.append({"输入食材": uu, "使用次数": count})

    df = pd.DataFrame(rows)
    if df.empty:
        df = pd.DataFrame({"输入食材": ["（未识别到食材）"], "使用次数": [0]})

    fig, ax = plt.subplots(figsize=(5, 4))
    bars = ax.bar(df["输入食材"], df["使用次数"], color="#27ae60", width=0.5)
    ax.set_title("输入食材在候选菜谱中的使用频次", fontsize=13, fontweight="bold")
    ax.set_ylabel("使用次数")
    max_v = int(df["使用次数"].max()) if not df.empty else 1
    ax.set_ylim(0, max(max_v, 1) + 0.8)
    for b, v in zip(bars, df["使用次数"]):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.03, str(v), ha="center")
    fig.tight_layout()

    return df, fig


# ---------------------------------------------------------------------------
# 汇总辅助：返回一份可读的统计摘要文本
# ---------------------------------------------------------------------------
def summarize(recipe, servings: int = 2) -> str:
    """生成一份 Markdown 格式的统计摘要，便于前端直接展示。"""
    total_cal, per_cost, total_cost, _ = calories_cost_bar(recipe, servings)
    n = recipe.nutrition
    lines = [
        f"- **菜品**：{recipe.title}（难度：{recipe.difficulty}，耗时：{recipe.cooking_time}）",
        f"- **单份热量**：{n.calories:.0f} kcal；**{servings} 人份总热量**：{total_cal:.0f} kcal",
        f"- **营养构成**：蛋白质 {n.protein:.1f}g / 脂肪 {n.fat:.1f}g / 碳水 {n.carbs:.1f}g",
        f"- **预估成本**：单份 {per_cost:.2f} 元，{servings} 人份合计 {total_cost:.2f} 元",
    ]
    return "\n".join(lines)
