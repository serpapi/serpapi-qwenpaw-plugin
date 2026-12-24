"""Keep the Chinese README in step with the English one.

The Plugin Market shows README_zh.md to readers using its Chinese site and
README.md to everyone else, so the two must describe the same plugin.
"""

from __future__ import annotations

import re
from pathlib import Path

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
ENGLISH = (ROOT / "README.md").read_text(encoding="utf-8")
CHINESE = (ROOT / "README_zh.md").read_text(encoding="utf-8")

# Links that differ on purpose: each README points at the other, and at
# QwenPaw's plugin documentation in its own language.
LANGUAGE_LINKS = {
    "https://github.com/serpapi/serpapi-qwenpaw-plugin/blob/master/README.md",
    "https://github.com/serpapi/serpapi-qwenpaw-plugin/blob/master/README_zh.md",
    "https://github.com/agentscope-ai/QwenPaw/blob/main/website/public/docs/plugins.en.md",
    "https://github.com/agentscope-ai/QwenPaw/blob/main/website/public/docs/plugins.zh.md",
}


def _code_blocks(text: str) -> list[str]:
    return re.findall(r"^```.*?^```", text, flags=re.MULTILINE | re.DOTALL)


def _inline_code(text: str) -> set[str]:
    without_blocks = re.sub(r"^```.*?^```", "", text, flags=re.MULTILINE | re.DOTALL)
    return set(re.findall(r"`([^`\n]+)`", without_blocks))


def _links(text: str) -> set[str]:
    return set(re.findall(r"\]\((https?://[^)\s]+)\)", text)) - LANGUAGE_LINKS


def _shape(text: str) -> dict[str, int]:
    lines = text.splitlines()
    return {
        "h2": sum(line.startswith("## ") for line in lines),
        "h3": sum(line.startswith("### ") for line in lines),
        "table rows": sum(line.startswith("|") for line in lines),
        "bullets": sum(line.startswith("- ") for line in lines),
        "numbered steps": sum(bool(re.match(r"\d+\. ", line)) for line in lines),
    }


def test_both_readmes_give_the_same_commands_names_and_links() -> None:
    # Commands, tool names, error messages, and links are never translated.
    assert _code_blocks(CHINESE) == _code_blocks(ENGLISH)
    assert _inline_code(CHINESE) == _inline_code(ENGLISH)
    assert _links(CHINESE) == _links(ENGLISH)


def test_both_readmes_have_the_same_sections() -> None:
    assert _shape(CHINESE) == _shape(ENGLISH)


def test_the_chinese_readme_renders_without_stray_markup() -> None:
    # Bold text next to Chinese punctuation can fail to parse and show its asterisks.
    html = MarkdownIt("commonmark").enable("table").render(CHINESE)

    assert "**" not in html
    assert html.count("<strong>") == CHINESE.count("**") // 2


def test_each_readme_links_to_the_other() -> None:
    assert "blob/master/README_zh.md" in ENGLISH
    assert "blob/master/README.md" in CHINESE
