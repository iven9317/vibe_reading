"""
学习笔记生成器 - 生成结构化的 summary.md
"""
import logging
from typing import Optional

from ..utils.llm_client import get_llm_client

logger = logging.getLogger(__name__)

# 学习笔记模板提示词
SUMMARY_TEMPLATE_PROMPT = """你是一位专业的学习笔记整理专家。请根据以下资料内容，生成一份结构化的学习笔记。

资料标题：{title}
资料摘要：
{summary}

章节内容摘要：
{section_summaries}

请严格按照以下模板格式生成学习笔记（所有内容必须使用简体中文）：

# {title}

## TL;DR｜要点速览
- （提供 10-15 条高密度要点，概括整份资料的核心思想）

## 核心框架与思维模型
（针对资料中出现的重要框架/方法论，逐一说明：）
### [框架/模型名称]
- **解决什么问题**：
- **运作逻辑**：
- **示例或应用场景**：

## 按章节/按主题学习笔记
### [章节/主题 1]
- **核心观点**：
- **关键概念/重要区分**：
- **原则/公式**（如有）：
- **例子/案例**：

（对所有章节或主题重复上述结构）

## 常见误解与澄清
- （列出容易被误解或误用的观点，并进行澄清）

## 自我检验问题（理解向）
1. （提供 8-12 个用于检验"是否真正理解"的问题）

## 可执行行动清单（Marketing Manager 视角）
【重要：这是强制章节，请认真完成】

假设读者是一位品牌与市场负责人（Marketing Manager），请将资料中的思想转译为品牌构建与市场营销中可付诸实践的行动。

每条行动建议需包含：
- **行动名称**
- **适用场景**（品牌阶段/市场环境/渠道背景）
- **具体步骤**（1-3 步）
- **预期作用**（对品牌认知/增长/转化的影响）

行动类型需覆盖（视资料内容而定）：
- 品牌定位与叙事
- 内容策略
- 渠道策略（品牌独立站/SEO/社媒运营/电商平台运营/广告/PR等）
- 用户心智与认知
- 增长实验/市场验证
- 营销流程或 SOP 优化

请提供至少 6 条行动建议，建议 8-12 条。每条建议必须基于原资料内容推导，如果是"原理迁移到营销场景"，需明确说明。

---

输出要求：
1. 所有内容使用简体中文
2. 保持专业性和准确性
3. 不要编造原资料中不存在的内容
4. 如有引用，使用正确的引用格式{ref_format}
5. 确保可执行行动清单章节内容充实、具体、可落地"""


class SummaryGenerator:
    """学习笔记生成器"""

    def __init__(self):
        self.llm = get_llm_client()

    async def generate(
        self,
        title: str,
        summary_data: dict,
        source_type: str = "file",
    ) -> str:
        """
        生成学习笔记

        Args:
            title: 资料标题
            summary_data: 摘要数据（来自 HierarchicalSummarizer）
            source_type: 来源类型（file/youtube）

        Returns:
            生成的 Markdown 学习笔记
        """
        # 确定引用格式
        if source_type == "youtube":
            ref_format = "（使用时间戳格式如 00:13:20）"
        else:
            ref_format = "（PDF 使用页码格式如 p.12）"

        # 构建章节摘要文本
        section_summaries = ""
        for section in summary_data.get("section_summaries", []):
            section_name = section.get("section_name", "未知章节")
            section_summary = section.get("summary", "")
            section_summaries += f"\n### {section_name}\n{section_summary}\n"

        # 构建提示词
        prompt = SUMMARY_TEMPLATE_PROMPT.format(
            title=title,
            summary=summary_data.get("global_summary", ""),
            section_summaries=section_summaries,
            ref_format=ref_format,
        )

        try:
            # 调用 LLM 生成
            result = await self.llm.generate(
                prompt,
                system_prompt=(
                    "你是一位专业的学习笔记整理专家。"
                    "你的任务是将复杂的学习资料整理成结构清晰、便于学习和回顾的笔记。"
                    "所有输出必须使用简体中文。"
                ),
                temperature=0.7,
                max_tokens=8000,
            )

            # 验证输出包含必要章节
            result = self._validate_and_fix(result, title)

            return result

        except Exception as e:
            logger.error(f"学习笔记生成失败: {str(e)}")
            # 返回基础模板作为后备
            return self._generate_fallback(title, summary_data)

    def _validate_and_fix(self, content: str, title: str) -> str:
        """
        验证并修复输出内容

        Args:
            content: 生成的内容
            title: 资料标题

        Returns:
            修复后的内容
        """
        required_sections = [
            "TL;DR｜要点速览",
            "核心框架与思维模型",
            "按章节/按主题学习笔记",
            "常见误解与澄清",
            "自我检验问题",
            "可执行行动清单",
        ]

        # 检查缺失的章节
        missing_sections = []
        for section in required_sections:
            # 使用更宽松的匹配
            section_patterns = [
                f"## {section}",
                f"## {section.split('｜')[0]}",
                f"## {section.split('（')[0]}",
            ]
            found = any(pattern in content for pattern in section_patterns)
            if not found:
                missing_sections.append(section)

        if missing_sections:
            logger.warning(f"学习笔记缺少以下章节: {missing_sections}")
            # 可以在这里添加补充逻辑

        # 确保标题正确
        if not content.startswith(f"# {title}") and not content.startswith("# "):
            content = f"# {title}\n\n{content}"

        return content

    def _generate_fallback(self, title: str, summary_data: dict) -> str:
        """
        生成后备学习笔记

        Args:
            title: 资料标题
            summary_data: 摘要数据

        Returns:
            基础学习笔记
        """
        global_summary = summary_data.get("global_summary", "暂无摘要")
        section_summaries = summary_data.get("section_summaries", [])

        sections_text = ""
        for section in section_summaries:
            section_name = section.get("section_name", "章节")
            section_summary = section.get("summary", "")
            sections_text += f"""
### {section_name}
- **核心内容**：{section_summary[:500]}...

"""

        return f"""# {title}

## TL;DR｜要点速览
- 资料处理过程中出现问题，以下为自动生成的基础摘要
- {global_summary[:200]}

## 核心框架与思维模型
（自动生成失败，请手动补充）

## 按章节/按主题学习笔记
{sections_text}

## 常见误解与澄清
（自动生成失败，请手动补充）

## 自我检验问题（理解向）
1. 这份资料的核心观点是什么？
2. 资料中提到了哪些关键概念？
3. 如何将这些内容应用到实际工作中？

## 可执行行动清单（Marketing Manager 视角）
（自动生成失败，请根据资料内容手动补充以下内容：）
- 品牌定位与叙事相关行动
- 内容策略相关行动
- 渠道策略相关行动
- 用户心智与认知相关行动
- 增长实验相关行动

---
*注：本笔记为自动生成的基础版本，建议人工补充完善。*
"""
