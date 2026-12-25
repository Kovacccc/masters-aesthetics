#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把 skill 合成一个 Markdown 文件，给不支持 skill 的模型使用
（system prompt、项目规则文件、AGENTS.md、知识库上传等）。

用法（在插件根目录运行）：
    python tools/build_portable.py

输出：portable/masters-aesthetics.full.md（完整）
      portable/masters-aesthetics.core.md（不含风格词典和各种查错用的卡，给上下文较小的模型）
只读取 skills/masters-aesthetics/ 下的文件，只写这两个输出文件。
"""

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "masters-aesthetics")
OUT = os.path.join(ROOT, "portable", "masters-aesthetics.full.md")
CORE = os.path.join(ROOT, "portable", "masters-aesthetics.core.md")

APPENDICES = [
    ("一", "references/intent-lexicon.md"),
    ("二", "references/craft.md"),
    ("三", "references/page-patterns.md"),
    ("四", "references/review.md"),
    ("五", "references/guardrails.md"),
    ("六", "references/canon.md"),
    ("七", "assets/intent-brief.md"),
    ("八", "references/style-index.md"),
    ("九", "references/poem-to-scene.md"),
    ("十", "references/painting-to-page.md"),
    ("十一", "references/water.md"),
    ("十二", "references/masters-east.md"),
    ("十三", "references/masters-west.md"),
    ("十四", "references/writings.md"),
    ("十五", "references/writers.md"),
    ("十六", "references/reading.md"),
    ("十七", "references/american-poetry.md"),
    ("十八", "references/photographers.md"),
    ("十九", "references/walkthrough.md"),
    ("二十", "references/currents.md"),
    ("二十一", "references/tang-poems.md"),
    ("二十二", "references/screen-and-sound.md"),
    ("二十三", "references/places-and-things.md"),
    ("二十四", "references/signs-and-days.md"),
    ("二十五", "references/poetry-books.md"),
]
# 精简上下文的版本不收这几份
CORE_SKIP = ("references/style-index.md", "references/masters-east.md", "references/masters-west.md", "references/writings.md", "references/writers.md", "references/american-poetry.md", "references/photographers.md", "references/currents.md", "references/tang-poems.md", "references/screen-and-sound.md", "references/places-and-things.md", "references/signs-and-days.md", "references/poetry-books.md")
CSS_APPENDIX = ("二十六", "assets/tokens.css", "基础设计变量")

HEADER = """<!-- 本文件由 tools/build_portable.py 生成。请修改 skills/masters-aesthetics/ 下的源文件，再重新生成。 -->

# 意在笔先 · 单文件版

本文件合并了 SKILL.md 与全部参考文件，可以作为 system prompt、项目规则文件或知识库文件使用。

阅读说明：正文里提到的 references/xxx.md 与 assets/xxx，就是下方同名的附录。scripts/ 里的工具在单文件版中不可用，
需要色板、字阶或对比度时，按附录二"手艺与数值"里的数值和公式手工完成；查工单时，对着每步末尾的"过关"自己逐条答。
第一次用，先看"怎么走"那一节和附录十九"走一遍"，再动手；其余附录走到哪一步才翻哪一份。
"""


CORE_NOTE = """**这是精简上下文的版本**：没有收入"听意与风格联想词典"（references/style-index.md，即附录八）、"大师人名卡"（references/masters-east.md、references/masters-west.md，即附录十二、十三）、"诗文名篇卡"（references/writings.md，即附录十四）、"诗人作家卡"（references/writers.md，即附录十五）、"美国诗集卡"（references/american-poetry.md，即附录十七）、"读照片与摄影师卡"（references/photographers.md，即附录十八）、"读潮流与潮流卡"（references/currents.md，即附录二十）、"唐诗三百首"（references/tang-poems.md，即附录二十一）、"电影、动画、音乐、游戏"（references/screen-and-sound.md，即附录二十二）、"建筑、园林、器物、日用设计"（references/places-and-things.md，即附录二十三）、"字体海报与符号、节日习俗、神话传说"（references/signs-and-days.md，即附录二十四）和"诗词集卡"（references/poetry-books.md，即附录二十五）。这些都是用来查错的；读懂需求靠的是"两头一转"（references/reading.md，即附录十六），没有它们也照样能读。
用户提到某位作者、作品或流派时，按你自己的了解，用明暗、浓淡、疏密、曲直、动静五个维度说出你的理解，请他确认后再动手；不了解就直说，请他给一张图或一个链接。说到某幅具体作品时，左右、数量、颜色、有没有人这类细节，没有把握就不要说死。
用户提到一个年代、一个地方、一股潮流时，先答四问再动手：那几年日子怎么了（缺什么，不许什么，忽然有了什么）；谁先开始，手边有什么；一眼认得出什么，做给谁看；后来怎样。只学样子，得到的是一层滤镜。
"""


def read(rel):
    with open(os.path.join(SKILL, rel), encoding="utf-8") as fh:
        return fh.read().replace("\r\n", "\n")


def strip_frontmatter(text):
    return re.sub(r"\A---\n.*?\n---\n", "", text, count=1, flags=re.S)


def demote(text):
    """去掉第一个一级标题，其余标题降一级；代码块里的内容不动。返回 (标题, 正文)。"""
    out, title, in_fence = [], None, False
    for line in text.split("\n"):
        if line.startswith("```"):
            in_fence = not in_fence
            out.append(line)
            continue
        if not in_fence:
            m = re.match(r"^(#{1,5}) (.*)$", line)
            if m:
                if title is None and m.group(1) == "#":
                    title = m.group(2).strip()
                    continue
                line = "#" + line
        out.append(line)
    return title, "\n".join(out).strip()


def build(out, header, skip=()):
    parts = [header]
    parts.append(strip_frontmatter(read("SKILL.md")).strip())
    for num, rel in APPENDICES:
        if rel in skip:
            continue
        title, body = demote(read(rel))
        parts.append("## 附录%s · %s（%s）\n\n%s" % (num, title or rel, rel, body))
    num, rel, title = CSS_APPENDIX
    parts.append("## 附录%s · %s（%s）\n\n```css\n%s\n```" % (num, title, rel, read(rel).strip()))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n\n---\n\n".join(parts) + "\n")
    print("已生成：%s" % os.path.relpath(out, ROOT))


def main():
    build(OUT, HEADER.strip())
    build(CORE, HEADER.strip() + "\n\n" + CORE_NOTE.strip(), skip=CORE_SKIP)


if __name__ == "__main__":
    main()
