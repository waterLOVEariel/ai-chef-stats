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
    """统计蛋白质 / 脂肪 / 碳水化合物的供能占比并绘制饼图。

    营养学口径：三大宏量营养素的热量系数固定为
    蛋白质 4 kcal/g、脂肪 9 kcal/g、碳水 4 kcal/g，
    因此「占比」按各自提供的热量计算，而非质量克数。
    """
    n = recipe.nutrition
    kcal = {
        "蛋白质": n.protein * 4,
        "脂肪": n.fat * 9,
        "碳水化合物": n.carbs * 4,
    }
    total = sum(kcal.values())

    # 用 Pandas 组织数据，便于后续扩展（例如输出成表）
    df = pd.DataFrame(
        {"营养素": list(kcal.keys()), "供能(kcal)": list(kcal.values())}
    )
    df["占比"] = df["供能(kcal)"] / total * 100

    fig, ax = plt.subplots(figsize=(5, 4))
    colors = ["#e74c3c", "#f1c40f", "#2ecc71"]
    wedges, _texts, autotexts = ax.pie(
        df["供能(kcal)"],
        labels=df["营养素"],
        autopct="%1.1f%%",
        startangle=90,
        colors=colors,
        wedgeprops={"edgecolor": "white", "linewidth": 1.5},
    )
    for at in autotexts:
        at.set_color("white")
        at.set_fontsize(11)
    ax.set_title("三大宏量营养素供能占比", fontsize=13, fontweight="bold")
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
def _tokenize(text: str) -> list[str]:
    """把中文食材清单拆成单个食材名。

    简单策略：按常见分隔符切分，再去除空白与标点噪声。
    不追求 NLP 级分词，足够用于频次统计演示。
    """
    import re

    parts = re.split(r"[,，、\s;；/]+", text.strip())
    return [p for p in parts if p]


def ingredient_usage_bar(recipe, user_input: str) -> tuple[pd.DataFrame, "plt.Figure"]:
    """统计用户输入食材在食谱中的使用频次，绘制柱状图。

    命中规则：用户输入的某个食材，若其名称出现在食谱食材清单的任意条目名中，
    记为「已使用」；否则记为「未使用」。返回命中明细 DataFrame 与柱状图。
    """
    user_ingredients = _tokenize(user_input)
    used_names = {ing.name for ing in recipe.ingredients}

    rows = []
    for u in user_ingredients:
        hit = any(u in name or name in u for name in used_names)
        rows.append({"输入食材": u, "使用次数": int(hit)})

    df = pd.DataFrame(rows)
    if df.empty:
        df = pd.DataFrame({"输入食材": ["（未识别到食材）"], "使用次数": [0]})

    fig, ax = plt.subplots(figsize=(5, 4))
    bars = ax.bar(df["输入食材"], df["使用次数"], color="#27ae60", width=0.5)
    ax.set_title("输入食材利用率", fontsize=13, fontweight="bold")
    ax.set_ylabel("是否使用（1=已用）")
    ax.set_ylim(0, 1.5)
    ax.set_yticks([0, 1])
    for b, v in zip(bars, df["使用次数"]):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.03, str(v), ha="center")
    fig.tight_layout()

    return df, fig


# ---------------------------------------------------------------------------
# 汇总辅助：返回一份可读的统计摘要文本
# ---------------------------------------------------------------------------
def summarize(recipe, user_input: str, servings: int = 2) -> str:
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
