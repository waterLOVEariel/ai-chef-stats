"""统计小厨房 —— LangChain Agent 核心逻辑。

职责：
1. 加载 API 密钥（.env 优先，Streamlit Cloud 下回退到 st.secrets）
2. 用 Pydantic 定义食谱的结构化输出模型
3. 用 PydanticOutputParser 强制 LLM 输出可解析的 JSON
4. 封装 LLM 调用，支持「食材文本」与「食材图片」两种输入

安全约定：API Key 绝不硬编码，统一从环境变量读取。

图片识别说明：
- 图片以 base64 data URI 形式内联进消息，调用支持视觉的多模态模型
  （如 qwen-vl / gpt-4o / glm-4v），让模型先识别图片中的食材再生成食谱。
- 若所用模型不支持图片（如纯文本 deepseek-chat），会在调用时被下游报错，
  前端会捕获并提示用户换用多模态模型。
"""

from __future__ import annotations

import base64
import os
from typing import Callable, Iterator, Optional

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.output_parsers import PydanticOutputParser
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

# 加载 .env（本地运行时生效；Streamlit Cloud 上无 .env，会自动跳过）
load_dotenv()


# ---------------------------------------------------------------------------
# 1. 结构化输出模型（Pydantic）
# ---------------------------------------------------------------------------
class Ingredient(BaseModel):
    """单个食材条目。"""

    name: str = Field(description="食材名称")
    amount: str = Field(description="用量，如 '200克'、'2个'")
    unit_price: float = Field(description="该食材的参考单价，单位：元/克或元/个", ge=0)


class Nutrition(BaseModel):
    """单份食谱的三大宏量营养素（单位：克）。"""

    protein: float = Field(description="蛋白质含量（克）", ge=0)
    fat: float = Field(description="脂肪含量（克）", ge=0)
    carbs: float = Field(description="碳水化合物含量（克）", ge=0)
    calories: float = Field(description="单份总热量（千卡）", ge=0)


class Recipe(BaseModel):
    """一份完整的结构化食谱。"""

    title: str = Field(description="菜品名称")
    difficulty: str = Field(description="制作难度：简单 / 中等 / 困难")
    cooking_time: str = Field(description="预计烹饪时长，如 '30分钟'")
    ingredients: list[Ingredient] = Field(description="所需食材清单")
    steps: list[str] = Field(description="烹饪步骤，按顺序排列")
    nutrition: Nutrition = Field(description="单份营养与热量信息")
    tips: Optional[str] = Field(default=None, description="烹饪小贴士（可选）")


class RecipeResult(BaseModel):
    """LLM 返回的完整结果：识别到的食材 + 多道候选菜谱。"""

    identified_ingredients: list[str] = Field(
        description="从用户输入（文字和/或图片）中识别出的可用食材名称列表"
    )
    recipes: list[Recipe] = Field(description="推荐的 3 道候选菜谱，各不相同")


# ---------------------------------------------------------------------------
# 2. Prompt 设计 + 输出解析器
# ---------------------------------------------------------------------------
_output_parser = PydanticOutputParser(pydantic_object=RecipeResult)

_SYSTEM_TEMPLATE = """你是一名专业的私人厨师兼营养师。用户会给出他们手头有的食材（可能是文字清单，也可能是食材照片，或两者都有），请据此设计多道不同的家常菜。

要求：
1. 如果用户提供了食材照片，请先仔细识别图片中所有可见的食材；如果同时还有文字清单，把两者合并作为可用食材。
2. 在 identified_ingredients 字段中，列出识别出的全部可用食材名称（合并文字与图片）。
3. 基于这些食材，设计 3 道【各不相同的】家常菜，每道菜尽量用到不同组合的食材，体现多样性。
4. 优先使用用户提供的食材，可合理补充必要的调味料和少量配菜。
5. 营养数据尽量贴近真实（按常见食材每 100 克的营养成分估算）。
6. 严格按照下面给出的 JSON 格式输出，不要输出任何多余文字、解释或 Markdown 代码块。

{format_instructions}
"""


def _build_messages(
    ingredients: str,
    format_instructions: str,
    image_bytes: Optional[bytes],
    image_mime: str,
) -> list:
    """构造发给 LLM 的消息列表（system + human）。

    图片以 base64 data URI 内联进 HumanMessage，调用支持视觉的多模态模型。
    """
    system = SystemMessage(content=_SYSTEM_TEMPLATE.format(
        format_instructions=format_instructions
    ))

    if image_bytes:
        image_url = _image_to_data_uri(image_bytes, image_mime)
        text = ingredients.strip() or "请识别图片中的食材，并据此设计几道不同的菜。"
        human = HumanMessage(
            content=[
                {"type": "text", "text": text},
                {"type": "image_url", "image_url": {"url": image_url}},
            ]
        )
    else:
        text = ingredients.strip() or "请根据常见家常食材设计几道不同的菜。"
        human = HumanMessage(content=text)

    return [system, human]


# ---------------------------------------------------------------------------
# 3. 安全加载 API 配置
# ---------------------------------------------------------------------------
def _load_config() -> dict[str, str]:
    """从环境变量读取 API 配置。

    本地：从 .env 加载（load_dotenv 已完成）。
    Streamlit Cloud：把密钥填到 st.secrets 后，同样会以环境变量形式暴露，
    因此这里的 os.getenv 对两种场景都通用。
    """
    api_key = os.getenv("OPENAI_API_KEY", "")
    base_url = os.getenv("OPENAI_BASE_URL", "")
    model = os.getenv("OPENAI_MODEL", "deepseek-chat")

    if not api_key:
        raise ValueError(
            "未找到 OPENAI_API_KEY。请先在项目根目录创建 .env 文件并填入密钥，"
            "或（部署到 Streamlit Cloud 时）在 st.secrets 中配置 OPENAI_API_KEY。"
        )

    config: dict[str, str] = {"model": model, "api_key": api_key}
    if base_url:
        config["base_url"] = base_url
    return config


def _build_llm() -> ChatOpenAI:
    """构建 ChatOpenAI 客户端（OpenAI 兼容，可指向 DeepSeek / 通义等）。"""
    config = _load_config()
    return ChatOpenAI(
        model=config["model"],
        api_key=config["api_key"],
        base_url=config.get("base_url"),
        temperature=0.7,
    )


# 惰性初始化：首次调用时才创建 LLM，避免导入时因缺密钥报错
_llm: Optional[ChatOpenAI] = None


def _get_llm() -> ChatOpenAI:
    global _llm
    if _llm is None:
        _llm = _build_llm()
    return _llm


# ---------------------------------------------------------------------------
# 4. 图片编码工具
# ---------------------------------------------------------------------------
def _image_to_data_uri(image_bytes: bytes, mime_type: str = "image/jpeg") -> str:
    """把图片字节转成 base64 data URI，供多模态模型内联读取。"""
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    return f"data:{mime_type};base64,{b64}"


# ---------------------------------------------------------------------------
# 5. 对外接口
# ---------------------------------------------------------------------------
def generate_recipe(
    ingredients: str = "",
    image_bytes: Optional[bytes] = None,
    image_mime: str = "image/jpeg",
) -> RecipeResult:
    """接收食材清单文本和/或食材图片，调用 LLM 返回结构化结果（非流式）。

    Returns:
        结构化的 RecipeResult 对象（含识别食材 + 多道候选菜谱）。
    """
    llm = _get_llm()
    format_instructions = _output_parser.get_format_instructions()
    messages = _build_messages(ingredients, format_instructions, image_bytes, image_mime)

    response = llm.invoke(messages)
    result: RecipeResult = _output_parser.parse(response.content)
    return result


def stream_recipe(
    ingredients: str = "",
    image_bytes: Optional[bytes] = None,
    image_mime: str = "image/jpeg",
) -> Iterator[str]:
    """流式版本：逐 token 返回 LLM 的原始输出文本。

    调用方用 st.write_stream 边生成边展示；生成结束后自行用
    main._output_parser.parse() 解析成 Recipe。
    """
    llm = _get_llm()
    format_instructions = _output_parser.get_format_instructions()
    messages = _build_messages(ingredients, format_instructions, image_bytes, image_mime)

    for chunk in llm.stream(messages):
        if chunk.content:
            yield chunk.content
