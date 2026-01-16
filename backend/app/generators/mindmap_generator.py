"""
思维导图生成器 - 生成 Mermaid mindmap 格式的思维导图
"""
import logging
import re
from typing import Optional

from ..utils.llm_client import get_llm_client

logger = logging.getLogger(__name__)

MINDMAP_PROMPT = """请根据以下资料内容，生成一个 Mermaid mindmap 格式的思维导图。

资料标题：{title}

资料摘要：
{summary}

章节结构：
{sections}

要求：
1. 使用 Mermaid mindmap 语法
2. 根节点为资料的核心主题
3. 一级分支为章节/主题（3-6个）
4. 二级分支为关键概念（每个一级分支下2-5个）
5. 三级分支为重要细节（可选，每个二级分支下1-3个）
6. 所有文字使用简体中文
7. 节点文字简洁，每个节点不超过15个字
8. 只输出 mindmap 代码，不要任何解释或 markdown 代码块标记

示例格式：
mindmap
  root((核心主题))
    一级分支1
      二级概念A
        细节点
      二级概念B
    一级分支2
      二级概念C
      二级概念D

注意：
- root 节点使用双圆括号 (())
- 缩进使用2个空格
- 不要使用任何特殊字符如 [] () {{}} 在非根节点中
- 每行只有一个节点"""


class MindmapGenerator:
    """思维导图生成器"""

    def __init__(self):
        self.llm = get_llm_client()

    async def generate(
        self,
        title: str,
        summary_data: dict,
    ) -> str:
        """
        生成思维导图

        Args:
            title: 资料标题
            summary_data: 摘要数据

        Returns:
            Mermaid mindmap 代码
        """
        # 构建章节信息
        sections = ""
        for i, section in enumerate(summary_data.get("section_summaries", []), 1):
            section_name = section.get("section_name", f"章节{i}")
            section_summary = section.get("summary", "")[:300]
            sections += f"\n{i}. {section_name}\n   {section_summary}\n"

        prompt = MINDMAP_PROMPT.format(
            title=title,
            summary=summary_data.get("global_summary", "")[:1000],
            sections=sections,
        )

        try:
            result = await self.llm.generate(
                prompt,
                system_prompt=(
                    "你是一位专业的思维导图设计师。"
                    "你的任务是将复杂的内容结构化为清晰的思维导图。"
                    "只输出 Mermaid mindmap 代码，不要任何其他内容。"
                ),
                temperature=0.5,
                max_tokens=2000,
            )

            # 清理和验证输出
            result = self._clean_and_validate(result, title)

            return result

        except Exception as e:
            logger.error(f"思维导图生成失败: {str(e)}")
            return self._generate_fallback(title, summary_data)

    def _clean_and_validate(self, content: str, title: str) -> str:
        """
        清理和验证 mindmap 代码

        Args:
            content: 生成的内容
            title: 资料标题

        Returns:
            清理后的 mindmap 代码
        """
        # 移除 markdown 代码块标记
        content = re.sub(r'```mermaid\s*', '', content)
        content = re.sub(r'```\s*', '', content)
        content = content.strip()

        # 确保以 mindmap 开头
        if not content.startswith('mindmap'):
            content = 'mindmap\n' + content

        # 检查是否有根节点
        if 'root((' not in content:
            # 尝试修复
            lines = content.split('\n')
            new_lines = ['mindmap']
            root_added = False

            for line in lines[1:]:
                if not root_added and line.strip():
                    # 将第一个非空行转换为根节点
                    indent = len(line) - len(line.lstrip())
                    text = line.strip()
                    new_lines.append(f"  root(({self._clean_node_text(title)}))")
                    if text and text != title:
                        new_lines.append(f"    {self._clean_node_text(text)}")
                    root_added = True
                else:
                    # 调整缩进
                    if line.strip():
                        new_lines.append(f"    {self._clean_node_text(line.strip())}")

            content = '\n'.join(new_lines)

        # 清理每行的特殊字符
        lines = content.split('\n')
        cleaned_lines = []
        for i, line in enumerate(lines):
            if i == 0:  # mindmap 行
                cleaned_lines.append(line)
            elif 'root((' in line:  # 根节点行
                cleaned_lines.append(line)
            else:
                # 提取缩进和内容
                indent_match = re.match(r'^(\s*)', line)
                indent = indent_match.group(1) if indent_match else ''
                text = line.strip()
                if text:
                    cleaned_text = self._clean_node_text(text)
                    cleaned_lines.append(f"{indent}{cleaned_text}")

        return '\n'.join(cleaned_lines)

    def _clean_node_text(self, text: str) -> str:
        """
        清理节点文本

        Args:
            text: 原始文本

        Returns:
            清理后的文本
        """
        # 移除可能导致解析问题的字符
        text = re.sub(r'[\[\]{}()<>]', '', text)
        text = re.sub(r'["\']', '', text)
        # 限制长度
        if len(text) > 20:
            text = text[:17] + '...'
        return text.strip()

    def _generate_fallback(self, title: str, summary_data: dict) -> str:
        """
        生成后备思维导图

        Args:
            title: 资料标题
            summary_data: 摘要数据

        Returns:
            基础思维导图代码
        """
        clean_title = self._clean_node_text(title)
        sections = summary_data.get("section_summaries", [])

        lines = [
            "mindmap",
            f"  root(({clean_title}))",
        ]

        for i, section in enumerate(sections[:6], 1):
            section_name = section.get("section_name", f"章节{i}")
            clean_name = self._clean_node_text(section_name)
            lines.append(f"    {clean_name}")

            # 从摘要中提取关键词作为子节点
            summary = section.get("summary", "")
            keywords = self._extract_keywords(summary)
            for keyword in keywords[:3]:
                lines.append(f"      {self._clean_node_text(keyword)}")

        # 如果没有章节，添加默认结构
        if len(sections) == 0:
            lines.extend([
                "    核心概念",
                "      待补充",
                "    关键要点",
                "      待补充",
                "    实践应用",
                "      待补充",
            ])

        return '\n'.join(lines)

    def _extract_keywords(self, text: str, count: int = 3) -> list[str]:
        """
        从文本中提取关键词

        Args:
            text: 文本
            count: 提取数量

        Returns:
            关键词列表
        """
        # 简单的关键词提取：查找引号中的内容或较短的短语
        keywords = []

        # 查找引号中的内容
        quoted = re.findall(r'[「『""]([^」』""]+)[」』""]', text)
        keywords.extend(quoted[:count])

        if len(keywords) < count:
            # 查找可能的术语（2-6个字的词组）
            terms = re.findall(r'[\u4e00-\u9fa5]{2,6}', text)
            # 过滤常见词
            common_words = {'这个', '那个', '什么', '如何', '为什么', '通过', '进行', '可以', '需要', '应该'}
            for term in terms:
                if term not in common_words and term not in keywords:
                    keywords.append(term)
                    if len(keywords) >= count:
                        break

        return keywords[:count]
