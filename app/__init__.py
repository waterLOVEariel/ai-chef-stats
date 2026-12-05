"""统计小厨房核心模块。

将 LangChain 的结构化输出食谱、统计分析与 Streamlit 前端拆分为三个职责单元：
- app/main.py        —— LangChain Agent / Pydantic 结构化输出
- app/utils/stats.py —— Pandas 统计分析 + Matplotlib 绘图
- app/web.py         —— Streamlit 前端入口
"""

__all__ = ["main", "utils", "web"]
