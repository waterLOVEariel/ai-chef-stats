"""统计小厨房 —— Streamlit 前端入口。

运行方式（在项目根目录）：
    uv run streamlit run app/web.py

交互流程：
1. 用户在侧边栏输入食材文字、上传食材照片、选择用餐人数
2. 点击「生成食谱」调用 main.generate_recipe 拿到结构化食谱
3. 主区域展示食谱文本 + 统计分析图表（营养饼图 / 热量成本柱状图 / 食材利用率柱状图）
"""

from __future__ import annotations

import os
import sys

# 把仓库根目录加入 sys.path，保证 `from app import ...` 在任意运行方式下都能解析。
# 本地（uv run streamlit run app/web.py）与 Streamlit Cloud 均生效。
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

from app import main
from app.utils import stats

# ---------------------------------------------------------------------------
# 页面基础配置
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="统计小厨房 · 智能食谱与营养分析",
    page_icon="🍳",
    layout="wide",
)

st.title("🍳 统计小厨房 —— 智能食谱生成与营养统计分析")
st.caption("基于 LangChain 结构化输出 + Pandas 应用统计，输入食材（文字或照片）即可得到一道菜及其营养/成本分析。")

# ---------------------------------------------------------------------------
# 侧边栏：输入区
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("🧺 输入食材")

    ingredients = st.text_area(
        "食材清单（可选，用逗号或空格分隔）",
        value="鸡蛋, 番茄, 米饭",
        height=100,
        help="可留空，仅上传食材照片。",
    )

    uploaded = st.file_uploader(
        "📷 上传食材照片（可选，自动识别食材）",
        type=["jpg", "jpeg", "png", "webp", "bmp"],
        help="上传后 AI 会先识别图片中的食材，再生成食谱。需要多模态模型支持。",
    )

    if uploaded is not None:
        # 缓存图片字节与 MIME 类型，供生成时使用
        image_bytes = uploaded.getvalue()
        image_mime = uploaded.type or "image/jpeg"
        st.image(image_bytes, caption="已上传的食材照片", use_container_width=True)
    else:
        image_bytes = None
        image_mime = "image/jpeg"

    servings = st.number_input(
        "用餐人数（份数）",
        min_value=1,
        max_value=20,
        value=2,
        step=1,
    )
    generate_btn = st.button("✨ 生成食谱", type="primary", use_container_width=True)

    st.divider()
    st.markdown("**当前 API 配置**")
    try:
        cfg = main._load_config()
        st.write(f"- 模型：`{cfg['model']}`")
        st.write(f"- Base URL：`{cfg.get('base_url', 'OpenAI 默认')}`")
        if image_bytes is not None:
            st.caption("💡 已上传图片，请确保模型支持视觉（多模态）。")
    except ValueError as e:
        st.warning("⚠️ 未配置 API Key，请先创建 .env 文件。")

# ---------------------------------------------------------------------------
# 单道菜详情渲染
# ---------------------------------------------------------------------------
def _render_recipe_detail(recipe, servings: int):
    """渲染单道菜的完整详情：基本信息、食材、步骤、营养与成本图表。"""
    st.markdown(f"### 🍳 {recipe.title}")
    col1, col2, col3 = st.columns(3)
    col1.metric("制作难度", recipe.difficulty)
    col2.metric("烹饪时长", recipe.cooking_time)
    col3.metric("单份热量", f"{recipe.nutrition.calories:.0f} kcal")

    st.markdown("#### 所需食材")
    st.table(
        {
            "食材": [i.name for i in recipe.ingredients],
            "用量": [i.amount for i in recipe.ingredients],
            "参考单价(元)": [f"{i.unit_price:.2f}" for i in recipe.ingredients],
        }
    )

    st.markdown("#### 烹饪步骤")
    for idx, step in enumerate(recipe.steps, start=1):
        st.write(f"{idx}. {step}")

    if recipe.tips:
        st.info(f"💡 小贴士：{recipe.tips}")

    # ---- 统计摘要 ----
    st.divider()
    st.markdown("#### 📊 统计摘要")
    st.markdown(stats.summarize(recipe, servings))

    # ---- 图表区 ----
    st.markdown("#### 📈 营养与成本分析")
    chart_col1, chart_col2 = st.columns(2)
    with chart_col1:
        st.pyplot(stats.nutrition_ratio_pie(recipe))
    with chart_col2:
        _total_cal, _per_cost, _total_cost, fig = stats.calories_cost_bar(recipe, servings)
        st.pyplot(fig)


# ---------------------------------------------------------------------------
# 主区域：结果展示
# ---------------------------------------------------------------------------
if generate_btn:
    if not ingredients.strip() and image_bytes is None:
        st.error("请至少输入一种食材，或上传一张食材照片。")
    else:
        # 流式生成：边输出边显示（先看原始 JSON 流式滚动，结束后解析为结构化食谱）
        raw_placeholder = st.empty()
        raw_text = ""
        try:
            with st.spinner("AI 正在识别食材并为你设计食谱……"):
                # 逐 token 流式接收
                for token in main.stream_recipe(
                    ingredients=ingredients,
                    image_bytes=image_bytes,
                    image_mime=image_mime,
                ):
                    raw_text += token
                    raw_placeholder.markdown(
                        "```json\n" + raw_text + "\n```"
                    )
        except ValueError as e:
            st.error(str(e))
            st.stop()
        except Exception as e:  # noqa: BLE001 —— 网络/服务/模型不支持图片等统一兜底
            msg = str(e)
            if image_bytes is not None and (
                "image" in msg.lower() or "视觉" in msg or "multimodal" in msg.lower()
            ):
                st.error(
                    "生成失败，可能是当前模型不支持图片识别。"
                    "请在 Secrets 中把 OPENAI_MODEL 换成支持视觉的多模态模型"
                    "（如 qwen3.5-plus / qwen-vl-max）。\n\n原始错误：" + msg
                )
            else:
                st.error(f"生成失败：{msg}")
            st.stop()

        # 流式结束后，把原始 JSON 解析成结构化结果对象
        try:
            result = main._output_parser.parse(raw_text)
        except Exception as e:  # noqa: BLE001
            st.error(f"输出解析失败：{e}\n\n模型原始输出：\n```\n{raw_text}\n```")
            st.stop()

        # 隐藏原始 JSON，转为正式展示
        raw_placeholder.empty()

        recipes = result.recipes
        identified = result.identified_ingredients

        # ---- 识别到的食材 ----
        if identified:
            st.subheader("🧺 识别到的可用食材")
            st.write("、".join(identified))

        # ---- 全局：食材利用率分析（跨所有候选菜）----
        st.subheader("🧾 食材利用率分析")
        usage_df, usage_fig = stats.ingredient_usage_bar(recipes, identified)
        c3, c4 = st.columns([1, 2])
        with c3:
            st.dataframe(usage_df, use_container_width=True)
        with c4:
            st.pyplot(usage_fig)

        st.divider()

        # ---- 候选菜谱列表 ----
        st.subheader(f"🍽️ 为你推荐 {len(recipes)} 道菜（点开查看详情）")
        recipe_titles = [r.title for r in recipes]

        # 用 selectbox 让用户选择要看哪道菜
        selected_title = st.selectbox("选择菜品", recipe_titles, key="recipe_selector")

        # 找到选中的菜
        for recipe in recipes:
            if recipe.title == selected_title:
                _render_recipe_detail(recipe, servings)
                break

else:
    st.info("👈 在左侧输入食材文字或上传食材照片，点击「生成食谱」开始。")
