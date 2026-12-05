# 🍳 统计小厨房 · ai-chef-stats

基于 **LangChain + Streamlit + Pandas** 的智能食谱生成与营养数据分析应用。
输入手头食材（**文字清单或食材照片**），AI 自动识别并为你设计一道家常菜，再用**应用统计**的方法分析它的营养构成、热量、成本与食材利用率。

> 《人工智能基础与应用》课程期末大作业 —— 主题：**AI × 应用统计**交叉创新。

---

## 🌐 在线访问

- **在线应用**：https://ai-chef-stats-d9flappqvzgceprwatpy9y6.streamlit.app/
- **源码仓库**：https://github.com/waterLOVEariel/ai-chef-stats

---

## ✨ 功能特性

| 模块 | 说明 |
|------|------|
| 🧠 智能食谱生成 | 输入食材清单或上传食材照片，LangChain 调用大模型设计一道菜 |
| 📷 图片识别食材 | 上传食材照片，多模态模型自动识别食材并生成食谱 |
| 📐 结构化输出 | 用 `PydanticOutputParser` 强制 LLM 输出严格 JSON，保证可解析、可统计 |
| 🥧 营养元素统计 | 计算蛋白质 / 脂肪 / 碳水化合物的供能占比，生成饼图 |
| 🔥 卡路里与成本 | Pandas 汇总单餐总热量，按预设单价估算成本，生成对比柱状图 |
| 🧾 食材利用率分析 | 统计输入食材在食谱中的使用频次，生成柱状图 |
| 🖥️ Streamlit 前端 | 输入框 + 生成按钮 + 图表，开箱即用 |

---

## 📁 项目结构

```
ai-chef-stats/
├── app/
│   ├── __init__.py
│   ├── main.py            # LangChain Agent：Prompt + Pydantic 结构化输出
│   ├── web.py             # Streamlit 前端入口
│   └── utils/
│       ├── __init__.py
│       └── stats.py       # Pandas 统计分析 + Matplotlib 绘图
├── .env.example           # 环境变量模板（复制为 .env 使用）
├── .gitignore
├── .python-version
├── pyproject.toml         # uv 项目配置
└── README.md
```

---

## 🚀 本地运行

### 0. 前置条件

- 已安装 [uv](https://docs.astral.sh/uv/)（Python 包管理器）
- 拥有一个 OpenAI 兼容的 API Key（DeepSeek / 通义千问 / OpenAI 均可）

### 1. 初始化与安装依赖

```bash
# 进入项目目录
cd ai-chef-stats

# 同步依赖（uv 会自动创建虚拟环境并安装所有包）
uv sync
```

### 2. 配置 API Key

```bash
# 复制环境变量模板
cp .env.example .env
```

编辑 `.env`，填入你自己的密钥：

```ini
OPENAI_API_KEY=sk-你的密钥
OPENAI_BASE_URL=https://api.deepseek.com
OPENAI_MODEL=deepseek-chat
```

> ⚠️ `.env` 已被 `.gitignore` 排除，**绝不会**随代码提交，请放心使用。

> 📷 **图片识别功能说明**：若要使用「上传食材照片自动识别」，需换用支持视觉的多模态模型。把 `.env` 改为：
> ```ini
> OPENAI_API_KEY=sk-你的密钥
> OPENAI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
> OPENAI_MODEL=qwen-vl-plus
> ```
> 纯文字生成食谱用 `deepseek-chat` 即可（不支持图片）。

### 3. 启动应用

```bash
uv run streamlit run app/web.py
```

浏览器会自动打开 `http://localhost:8501`，在左侧输入食材（如 `鸡蛋, 番茄, 米饭`）或上传一张食材照片，点击「生成食谱」即可。

---

## 🔐 API Key 安全说明

- **本地运行**：密钥存放在 `.env` 中，通过 `python-dotenv` 的 `load_dotenv()` 读入，代码里**没有任何硬编码密钥**。
- **Streamlit Cloud 部署**：无需 `.env`，在 Streamlit Cloud 的 **Settings → Secrets** 中配置同名变量：

  ```toml
  OPENAI_API_KEY = "sk-你的密钥"
  OPENAI_BASE_URL = "https://api.deepseek.com"
  OPENAI_MODEL = "deepseek-chat"
  ```

  代码统一用 `os.getenv("OPENAI_API_KEY")` 读取——`.env` 与 `st.secrets` 最终都以环境变量形式注入，因此**同一套代码两处通用**。

---

## ☁️ 部署到 Streamlit Community Cloud

1. 将本项目推送到 GitHub 仓库。
2. 打开 [streamlit.io/cloud](https://streamlit.io/cloud)，用 GitHub 登录。
3. 点击 **New app** → 选择该仓库 → 主文件路径填 `app/web.py`。
4. 在 **Advanced settings → Secrets** 中填入上文 `OPENAI_API_KEY` 等配置。
5. 点击 **Deploy**，稍等片刻即可获得公开访问链接。

> 说明：本作业要求网页项目部署到 GitHub Pages 并能访问。Streamlit 是交互式应用、依赖后端 Python 运行时，无法用纯静态的 GitHub Pages 承载，因此推荐部署到 **Streamlit Community Cloud**（免费）。如课程要求必须提供 GitHub Pages 链接，可在仓库根放一个静态介绍页 `index.html` 作为项目说明入口，实际应用运行在 Streamlit Cloud。

### ⚠️ 公开访问会消耗你的额度

部署到 Streamlit Cloud 后，链接是**公开可访问**的。此时所有访客的每次「生成食谱」请求，都由**你**配置在 Secrets 里的 API Key 计费——访客无需登录、也看不到你的 Key，但**费用/额度记在你账上**。

请务必注意：

- **控制传播范围**：作业链接尽量只在需要时分享，避免被大量转发导致额度被刷爆。
- **设置用量限额**：在阿里云 MaaS / DeepSeek / OpenAI 等控制台为你的 API Key 设置**单日调用上限或额度告警**，防止异常消耗。
- **定期轮换密钥**：一旦 Key 意外泄露（如截图、日志、前端报错），立即在服务商控制台**重置 Key**，并在 Streamlit Cloud 的 Secrets 中同步更新。
- **随时可停用**：不再需要对外提供时，可在 Streamlit Cloud 删除应用，或在服务商侧停用/删除对应 Key，立即切断访问。

---

## 🧪 技术栈

| 工具 | 用途 |
|------|------|
| [uv](https://docs.astral.sh/uv/) | Python 包与虚拟环境管理 |
| [LangChain](https://www.langchain.com/) | LLM 编排、Prompt 模板、结构化输出 |
| [Pydantic](https://docs.pydantic.dev/) | 数据模型与输出校验 |
| [Streamlit](https://streamlit.io/) | Web 前端 |
| [Pandas](https://pandas.pydata.org/) | 数据分析与统计 |
| [Matplotlib](https://matplotlib.org/) | 图表绘制 |

---

## 📄 许可

本项目仅用于课程学习与作业提交。
