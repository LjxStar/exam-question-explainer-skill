#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验题目汇总 Markdown 的结构、排版与一致性。

用法:
    python validate_markdown.py <输出.md>
    python validate_markdown.py <输出.md> --questions-only

支持两种分组结构：
1. 按题型：## 一、单选题 -> ### 1. 题干
2. 按来源分组：## 一、第一单元 -> ### 一、单选题 -> #### 1. 题干

仅依赖 Python 标准库。退出码 0 表示无错误，1 表示存在错误。
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote

CORE_ORDER = {
    "判断题": 0,
    "单选题": 1,
    "多选题": 2,
    "填空题": 3,
    "简答题": 4,
    "编程题": 5,
}
CHOICE_TYPES = {"单选题", "多选题"}
LABELS = ("答案", "解析", "选项辨析", "备注")

OPEN_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
CLOSE_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")
H_TOKEN_RE = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*$")
HEADING_NO_SPACE_RE = re.compile(r"^#{1,6}\S")
SECTION_TITLE_RE = re.compile(r"^([一二三四五六七八九十两]+)、[ \t]*(.+?)$")
QUESTION_TITLE_RE = re.compile(r"^(\d+)\.[ \t]+(.+?)$")
OPTION_RE = re.compile(r"^([A-Z])\.[ \t]+(.+?)[ \t]*$")
BAD_OPTION_RE = re.compile(r"^([A-Z])[、．。)）][ \t]*")
LABEL_RE = re.compile(r"^\*\*(答案|解析|选项辨析|备注)：\*\*[ \t]*(.*)$")
IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
CN_DIGITS = {
    "零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
    "五": 5, "六": 6, "七": 7, "八": 8, "九": 9,
}


@dataclass
class Fence:
    start: int
    end: int
    lang: str
    closed: bool


@dataclass
class Token:
    line: int
    level: int
    text: str


@dataclass
class Question:
    number: int
    line: int
    title: str
    end: int = 0
    labels: dict = field(default_factory=dict)
    options: list = field(default_factory=list)


@dataclass
class TypeSection:
    title: str
    line: int
    ordinal: int
    questions: list = field(default_factory=list)


@dataclass
class SourceGroup:
    title: str
    line: int
    ordinal: int
    sections: list = field(default_factory=list)


@dataclass
class Model:
    mode: str
    sections: list = field(default_factory=list)
    groups: list = field(default_factory=list)

    @property
    def all_sections(self):
        if self.mode == "type":
            return self.sections
        return [section for group in self.groups for section in group.sections]


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, line_no, message):
        prefix = f"第 {line_no} 行：" if line_no else ""
        self.errors.append(prefix + message)

    def warn(self, line_no, message):
        prefix = f"第 {line_no} 行：" if line_no else ""
        self.warnings.append(prefix + message)


def configure_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def scan_fences(lines):
    """标记代码围栏区域并返回围栏列表。"""
    n = len(lines)
    code_mask = [False] * n
    fences = []
    i = 0
    while i < n:
        match = OPEN_FENCE_RE.match(lines[i])
        if not match:
            i += 1
            continue
        marker, info = match.group(1), match.group(2)
        char = marker[0]
        if char == "`" and "`" in info:
            i += 1
            continue
        j = i + 1
        closed = False
        while j < n:
            close_match = CLOSE_FENCE_RE.match(lines[j])
            if (
                close_match
                and close_match.group(1)[0] == char
                and len(close_match.group(1)) >= len(marker)
            ):
                closed = True
                break
            j += 1
        end = j if closed else n - 1
        for k in range(i, end + 1):
            code_mask[k] = True
        lang = info.strip().split()[0] if info.strip() else ""
        fences.append(Fence(start=i, end=j if closed else -1, lang=lang, closed=closed))
        i = j + 1 if closed else n
    return code_mask, fences


def chinese_number(text):
    if not text:
        return None
    if len(text) == 1 and text in CN_DIGITS and text not in ("零", "〇"):
        return CN_DIGITS[text]
    if "十" in text:
        left, right = text.split("十", 1)
        if "十" in right or len(left) > 1 or len(right) > 1:
            return None
        tens = 1 if left == "" else CN_DIGITS.get(left)
        ones = 0 if right == "" else CN_DIGITS.get(right)
        if tens is None or ones is None or tens == 0:
            return None
        return tens * 10 + ones
    return None


def collect_lines(text, report):
    lines = text.splitlines()
    code_mask, fences = scan_fences(lines)
    for fence in fences:
        if not fence.closed:
            report.error(fence.start + 1, "代码围栏未闭合")
        elif not fence.lang:
            report.error(fence.start + 1, "代码围栏缺少语言标签，如 ```java 或 ```text")
    return lines, code_mask, fences


def tokenize_headings(lines, code_mask, report):
    tokens = []
    for idx, raw in enumerate(lines):
        if code_mask[idx]:
            continue
        text = raw.rstrip()
        match = H_TOKEN_RE.match(text)
        if match:
            tokens.append(Token(line=idx, level=len(match.group(1)), text=match.group(2).strip()))
        elif HEADING_NO_SPACE_RE.match(text):
            report.error(idx + 1, "标题的 # 与文字之间缺少空格")
    return tokens


def meta_value(lines, code_mask, label):
    plain = re.compile(r"^\*\*" + re.escape(label) + r"\*\*[：:]\s*(.*)$")
    bold_colon = re.compile(r"^\*\*" + re.escape(label) + r"[：:]\*\*\s*(.*)$")
    for idx, raw in enumerate(lines):
        if code_mask[idx]:
            continue
        text = raw.strip()
        if text.startswith(">"):
            text = text[1:].strip()
        match = plain.match(text) or bold_colon.match(text)
        if match:
            return match.group(1).strip(), idx + 1
    return None, None


def parse_meta(lines, code_mask, report):
    source, _ = meta_value(lines, code_mask, "来源")
    if source is None:
        report.error(None, "缺少元数据：> **来源**：...")
    elif not source:
        report.error(None, "元数据 **来源** 不能为空")

    date_text, date_line = meta_value(lines, code_mask, "整理日期")
    if date_text is None:
        report.error(None, "缺少元数据：> **整理日期**：YYYY-MM-DD")
    elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_text):
        report.error(date_line, "整理日期格式应为 YYYY-MM-DD")
    else:
        try:
            datetime.strptime(date_text, "%Y-%m-%d")
        except ValueError:
            report.error(date_line, "整理日期不是有效日期")

    stats_text, stats_line = meta_value(lines, code_mask, "题目统计")
    total = None
    counts = None
    if stats_text is None:
        report.error(None, "缺少元数据：> **题目统计**：共 N 题 ｜ 题型 数量 ...")
    else:
        parts = [part.strip() for part in re.split(r"[｜|]", stats_text) if part.strip()]
        if not parts:
            report.error(stats_line, "题目统计不能为空")
        else:
            head = re.fullmatch(r"共\s*(\d+)\s*题", parts[0])
            if not head:
                report.error(stats_line, "题目统计应以“共 N 题”开头，如：共 5 题 ｜ 单选题 3 ｜ 判断题 2")
            else:
                total = int(head.group(1))
                counts = {}
                for part in parts[1:]:
                    item = re.fullmatch(r"(.+?)\s+(\d+)", part)
                    if not item:
                        report.error(stats_line, f"题目统计项格式错误：“{part}”，应写作“题型 数量”")
                        continue
                    name, count = item.group(1).strip(), int(item.group(2))
                    if count <= 0:
                        report.error(stats_line, f"题目统计中“{name}”的数量必须大于 0")
                    if name in counts:
                        report.error(stats_line, f"题目统计中“{name}”重复出现")
                    counts[name] = count
                if not parts[1:]:
                    report.error(stats_line, "题目统计至少列出一个题型，如：共 1 题 ｜ 填空题 1")
    return total, counts, stats_line


def validate_h1(tokens, report):
    h1_tokens = [token for token in tokens if token.level == 1]
    if not h1_tokens:
        report.error(1, "缺少文档一级标题：# 标题")
        return
    for token in h1_tokens[1:]:
        report.error(token.line + 1, "文档只能有一个一级标题（#）")
    h2_tokens = [token for token in tokens if token.level == 2]
    if h2_tokens and h1_tokens[0].line > h2_tokens[0].line:
        report.error(h1_tokens[0].line + 1, "一级标题（#）必须位于题型节或来源分组之前")


def parse_type_mode(tokens, line_count, report):
    model = Model(mode="type")
    current_section = None
    current_question = None

    def close_question(end_idx):
        nonlocal current_question
        if current_question is not None:
            current_question.end = end_idx
            current_question = None

    for token in tokens:
        line_no = token.line + 1
        if token.level == 1:
            continue
        if token.level == 2:
            close_question(token.line)
            if current_section is not None and not current_section.questions:
                report.error(current_section.line + 1, f"题型节“{current_section.title}”下没有题目")
            current_section = None
            match = SECTION_TITLE_RE.match(token.text)
            if not match:
                report.error(line_no, "题型标题应写作：## 一、判断题")
                continue
            ordinal_text, title = match.group(1), match.group(2).strip()
            expected = len(model.sections) + 1
            ordinal = chinese_number(ordinal_text)
            if ordinal != expected:
                report.error(line_no, f"题型序号应为“{expected}”，当前为“{ordinal_text}”")
            current_section = TypeSection(
                title=title, line=token.line, ordinal=ordinal if ordinal is not None else expected
            )
            model.sections.append(current_section)
            continue

        if token.level == 3:
            close_question(token.line)
            if current_section is None:
                report.error(line_no, "题目必须位于题型节（##）之下")
                continue
            match = QUESTION_TITLE_RE.match(token.text)
            if not match:
                report.error(line_no, "题目标题应写作：### 1. 题干")
                continue
            number, title = int(match.group(1)), match.group(2).strip()
            expected = len(current_section.questions) + 1
            if number != expected:
                report.error(
                    line_no,
                    f"题号不连续：“{current_section.title}”第 {expected} 题应编号为 {expected}，当前为 {number}",
                )
            current_question = Question(number=number, line=token.line, title=title)
            current_section.questions.append(current_question)
            continue

        close_question(token.line)
        report.error(line_no, "按题型分组时只使用 ## 题型和 ### N. 题干；按单元等分组请改用 #### N. 题干")

    close_question(line_count)
    if current_section is not None and not current_section.questions:
        report.error(current_section.line + 1, f"题型节“{current_section.title}”下没有题目")
    if not model.sections:
        report.error(None, "没有任何题型节（## 一、题型）")
    return model


def parse_group_mode(tokens, line_count, report):
    model = Model(mode="group")
    current_group = None
    current_section = None
    current_question = None

    def close_question(end_idx):
        nonlocal current_question
        if current_question is not None:
            current_question.end = end_idx
            current_question = None

    def close_section():
        nonlocal current_section
        if current_section is not None and not current_section.questions:
            report.error(
                current_section.line + 1,
                f"来源分组“{current_group.title}”下的题型小节“{current_section.title}”没有题目",
            )
        current_section = None

    for token in tokens:
        line_no = token.line + 1
        if token.level == 1:
            continue

        if token.level == 2:
            close_question(token.line)
            close_section()
            if current_group is not None and not current_group.sections:
                report.error(current_group.line + 1, f"来源分组“{current_group.title}”下没有题型小节")
            current_group = None
            match = SECTION_TITLE_RE.match(token.text)
            if not match:
                report.error(line_no, "来源分组标题应写作：## 一、第一单元")
                continue
            ordinal_text, title = match.group(1), match.group(2).strip()
            expected = len(model.groups) + 1
            ordinal = chinese_number(ordinal_text)
            if ordinal != expected:
                report.error(line_no, f"来源分组序号应为“{expected}”，当前为“{ordinal_text}”")
            current_group = SourceGroup(
                title=title, line=token.line, ordinal=ordinal if ordinal is not None else expected
            )
            model.groups.append(current_group)
            continue

        if token.level == 3:
            close_question(token.line)
            close_section()
            if current_group is None:
                report.error(line_no, "题型小节（### 一、单选题）必须位于来源分组（##）之下")
                continue
            match = SECTION_TITLE_RE.match(token.text)
            if not match:
                report.error(line_no, "组内题型标题应写作：### 一、单选题")
                continue
            ordinal_text, title = match.group(1), match.group(2).strip()
            expected = len(current_group.sections) + 1
            ordinal = chinese_number(ordinal_text)
            if ordinal != expected:
                report.error(line_no, f"题型序号应为“{expected}”，当前为“{ordinal_text}”")
            current_section = TypeSection(
                title=title, line=token.line, ordinal=ordinal if ordinal is not None else expected
            )
            current_group.sections.append(current_section)
            continue

        if token.level == 4:
            close_question(token.line)
            if current_section is None:
                report.error(line_no, "题目必须位于题型小节（### 一、题型）之下")
                continue
            match = QUESTION_TITLE_RE.match(token.text)
            if not match:
                report.error(line_no, "题目标题应写作：#### 1. 题干")
                continue
            number, title = int(match.group(1)), match.group(2).strip()
            expected = len(current_section.questions) + 1
            if number != expected:
                report.error(
                    line_no,
                    f"题号不连续：“{current_section.title}”第 {expected} 题应编号为 {expected}，当前为 {number}",
                )
            current_question = Question(number=number, line=token.line, title=title)
            current_section.questions.append(current_question)
            continue

        close_question(token.line)
        report.error(line_no, "标题层级不要超过四级")

    close_question(line_count)
    close_section()
    if current_group is not None and not current_group.sections:
        report.error(current_group.line + 1, f"来源分组“{current_group.title}”下没有题型小节")
    if not model.groups:
        report.error(None, "没有任何来源分组（## 一、单元名）")
    return model


def parse_model(tokens, line_count, report):
    validate_h1(tokens, report)
    has_h4_question = any(
        token.level == 4 and QUESTION_TITLE_RE.match(token.text) for token in tokens
    )
    has_h3_type = any(
        token.level == 3 and SECTION_TITLE_RE.match(token.text) for token in tokens
    )
    if has_h4_question or has_h3_type:
        return parse_group_mode(tokens, line_count, report)
    return parse_type_mode(tokens, line_count, report)


def validate_type_scope(sections, scope_label, report):
    seen_titles = set()
    seen_noncore = False
    last_core = -1
    for section in sections:
        title = section.title
        line_no = section.line + 1
        if title in seen_titles:
            report.error(line_no, f"{scope_label}题型节“{title}”重复，同一题型只保留一节")
        seen_titles.add(title)

        if title in CORE_ORDER:
            order = CORE_ORDER[title]
            if seen_noncore:
                report.error(line_no, f"{scope_label}核心题型“{title}”应排在其他题型之前")
            if order <= last_core:
                report.error(line_no, f"{scope_label}核心题型顺序应为：判断题 → 单选题 → 多选题 → 填空题 → 简答题 → 编程题")
            last_core = max(last_core, order)
        else:
            seen_noncore = True


def validate_model_and_stats(model, total, stats_counts, stats_line, report):
    if model.mode == "type":
        validate_type_scope(model.sections, "", report)
    else:
        seen_groups = set()
        for group in model.groups:
            if group.title in seen_groups:
                report.error(group.line + 1, f"来源分组“{group.title}”重复")
            seen_groups.add(group.title)
            validate_type_scope(group.sections, f"来源分组“{group.title}”内", report)

    actual_counts = {}
    for section in model.all_sections:
        actual_counts[section.title] = actual_counts.get(section.title, 0) + len(section.questions)

    if total is None or stats_counts is None:
        return
    actual_total = sum(actual_counts.values())
    if total != actual_total:
        report.error(stats_line, f"题目统计总数写为 {total}，正文实际为 {actual_total} 题")
    for title, count in actual_counts.items():
        if title not in stats_counts:
            report.error(stats_line, f"题目统计缺少题型“{title}”（实际 {count} 题）")
        elif stats_counts[title] != count:
            report.error(stats_line, f"题目统计中“{title}”写为 {stats_counts[title]} 题，正文实际为 {count} 题")
    for title, count in stats_counts.items():
        if title not in actual_counts:
            report.error(stats_line, f"题目统计列出了正文不存在的题型“{title}”（写为 {count} 题）")


def split_table_cells(line):
    """拆分 Markdown 表格行，支持反斜杠转义的竖线。"""
    text = line.strip()
    if len(text) < 2 or not (text.startswith("|") and text.endswith("|")):
        return None
    inner = text[1:-1]
    cells, current = [], []
    escaped = False
    for char in inner:
        if escaped:
            current.append(char)
            escaped = False
        elif char == "\\":
            current.append(char)
            escaped = True
        elif char == "|":
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(char)
    cells.append("".join(current).strip())
    return cells


def index_labels(question, lines, code_mask):
    labels = {name: [] for name in LABELS}
    for idx in range(question.line + 1, question.end):
        if code_mask[idx]:
            continue
        match = LABEL_RE.match(lines[idx].rstrip())
        if match:
            labels[match.group(1)].append((idx, match.group(2).strip()))
    question.labels = labels


def label_region(entry_idx, all_entries, question_end):
    starts = sorted({idx for idx, _ in all_entries if entry_idx < idx < question_end})
    stop = starts[0] if starts else question_end
    return entry_idx + 1, stop


def region_has_payload(lines, start, stop, inline_remainder=""):
    if inline_remainder.strip():
        return True
    return any(lines[idx].strip() for idx in range(start, stop))


def parse_options(question, lines, code_mask, first_label_idx, report, section_title):
    options = []
    for idx in range(question.line + 1, first_label_idx):
        if code_mask[idx]:
            continue
        raw = lines[idx]
        match = OPTION_RE.match(raw)
        if match:
            letter, content = match.group(1), match.group(2).strip()
            expected = chr(ord("A") + len(options))
            if letter != expected:
                report.error(idx + 1, f"选项字母应从 A 连续排列：此处应为 {expected}，当前为 {letter}")
            if not content:
                report.error(idx + 1, "选项内容不能为空")
            options.append((letter, content, idx))
            if not raw.endswith("  "):
                report.warn(idx + 1, "选项行尾缺少两个空格，部分 Markdown 渲染器可能不会换行")
            continue
        bad = BAD_OPTION_RE.match(raw)
        if bad:
            report.error(idx + 1, f"选项格式应为“{bad.group(1)}. 内容”（半角句点加空格）")
    question.options = options

    if section_title in CHOICE_TYPES:
        if len(options) < 2:
            report.error(question.line + 1, f"{section_title}至少需要两个选项，当前识别到 {len(options)} 个")
        else:
            letters = [item[0] for item in options]
            expected_letters = [chr(ord("A") + i) for i in range(len(options))]
            if letters != expected_letters:
                report.error(question.line + 1, "选项字母必须从 A 开始连续且不重复排列")
    return options


def validate_option_table(question, labels, lines, code_mask, answer_letters, report):
    entries = labels["选项辨析"]
    if len(entries) != 1:
        report.error(
            question.line + 1,
            f"选择题必须有且仅有一个 **选项辨析：** 标签，当前有 {len(entries)} 个",
        )
        return
    entry_idx, remainder = entries[0]
    if remainder:
        report.error(entry_idx + 1, "**选项辨析：** 标签行应单独占行，表格写在下一行")
    all_entries = [item for name in LABELS for item in labels[name]]
    start, stop = label_region(entry_idx, all_entries, question.end)

    rows = {}
    for idx in range(start, stop):
        if code_mask[idx]:
            continue
        cells = split_table_cells(lines[idx])
        if cells is None:
            continue
        first = cells[0] if cells else ""
        looks_like_row = bool(re.fullmatch(r"[A-Z]", first)) or (
            len(cells) > 1 and cells[1] in ("正确", "错误")
        )
        if not looks_like_row:
            continue
        if len(cells) != 3:
            report.error(idx + 1, "选项辨析表应为三列：| 选项 | 正误 | 说明 |")
            continue
        letter, verdict, explanation = cells
        if not re.fullmatch(r"[A-Z]", letter):
            report.error(idx + 1, f"选项辨析表的选项列格式错误：“{letter}”")
            continue
        if verdict not in ("正确", "错误"):
            report.error(idx + 1, f"选项 {letter} 的正误列只能写“正确”或“错误”")
            continue
        if not explanation:
            report.error(idx + 1, f"选项 {letter} 的说明不能为空")
            continue
        if letter in rows:
            report.error(idx + 1, f"选项 {letter} 在选项辨析表中重复出现")
            continue
        rows[letter] = (verdict, idx + 1, explanation)

    option_letters = {item[0] for item in question.options}
    row_letters = set(rows)
    for letter in sorted(option_letters - row_letters):
        report.error(entry_idx + 1, f"**选项辨析：** 表格缺少选项 {letter} 的说明行")
    for letter in sorted(row_letters - option_letters):
        report.error(rows[letter][1], f"**选项辨析：** 表格包含不存在于题干的选项 {letter}")

    if answer_letters is not None and row_letters:
        marked_correct = {letter for letter, (verdict, _, _) in rows.items() if verdict == "正确"}
        if marked_correct != answer_letters:
            report.error(
                entry_idx + 1,
                "选项辨析表的“正确”集合为 "
                + ("".join(sorted(marked_correct)) or "空")
                + "，与答案 "
                + ("".join(sorted(answer_letters)) or "空")
                + " 不一致",
            )


def validate_question(question, section_title, lines, code_mask, fences, report, questions_only):
    question_end = question.end
    line_no = question.line + 1

    index_labels(question, lines, code_mask)
    labels = question.labels
    all_entries = [item for name in LABELS for item in labels[name]]
    first_label_idx = min((idx for idx, _ in all_entries), default=question_end)

    options = parse_options(question, lines, code_mask, first_label_idx, report, section_title)
    if questions_only:
        return

    for required in ("答案", "解析"):
        entries = labels[required]
        if not entries:
            report.error(line_no, f"缺少行首标签：**{required}：**")
        elif len(entries) > 1:
            for idx, _ in entries[1:]:
                report.error(idx + 1, f"**{required}：** 在同一题中只能出现一次")
    entries = labels["备注"]
    if len(entries) > 1:
        for idx, _ in entries[1:]:
            report.error(idx + 1, "**备注：** 在同一题中最多出现一次")

    for name in LABELS:
        for entry_idx, remainder in labels[name]:
            start, stop = label_region(entry_idx, all_entries, question_end)
            if not region_has_payload(lines, start, stop, remainder):
                report.error(entry_idx + 1, f"**{name}：** 后缺少内容")

    if section_title not in CHOICE_TYPES:
        for entry_idx, _ in labels["选项辨析"]:
            report.error(entry_idx + 1, "**选项辨析：** 只能用于单选题和多选题")

    answer_letters = None
    if labels["答案"]:
        entry_idx, remainder = labels["答案"][0]
        start, stop = label_region(entry_idx, all_entries, question_end)
        raw_parts = [remainder] if remainder else []
        for idx in range(start, stop):
            if lines[idx].strip():
                raw_parts.append(lines[idx].strip())
        answer_text = "\n".join(raw_parts).strip()
        if section_title == "单选题":
            if not re.fullmatch(r"[A-Z]", answer_text):
                report.error(entry_idx + 1, f"单选题答案应为单个大写字母，当前为“{answer_text}”")
            else:
                answer_letters = {answer_text}
                if answer_text not in {item[0] for item in options}:
                    report.error(entry_idx + 1, f"答案 {answer_text} 不在题干选项中")
        elif section_title == "多选题":
            if not re.fullmatch(r"[A-Z]+", answer_text):
                report.error(entry_idx + 1, f"多选题答案应为连续大写字母（如 ABCD），当前为“{answer_text}”")
            else:
                expected = "".join(sorted(set(answer_text)))
                if answer_text != expected:
                    report.error(entry_idx + 1, f"多选题答案字母应去重并按字母表升序书写，应写作 {expected}")
                answer_letters = set(answer_text)
                invalid = sorted(answer_letters - {item[0] for item in options})
                if invalid:
                    report.error(entry_idx + 1, f"答案包含题干中不存在的选项：{''.join(invalid)}")
                if len(answer_text) < 2:
                    report.warn(entry_idx + 1, "多选题答案只包含 1 个选项，请确认是否应归入单选题，或在 **备注：** 中说明")

    if section_title in CHOICE_TYPES:
        validate_option_table(question, labels, lines, code_mask, answer_letters, report)

    if section_title == "编程题" and labels["答案"] and labels["解析"]:
        answer_idx = labels["答案"][0][0]
        parse_idx = labels["解析"][0][0]
        has_code = any(
            fence.closed and answer_idx < fence.start < parse_idx for fence in fences
        )
        if not has_code:
            report.error(
                answer_idx + 1,
                "编程题的 **答案：** 与 **解析：** 之间必须至少有一个带语言标签的代码块",
            )


def validate_images(lines, code_mask, md_path, report):
    if md_path is None:
        return
    base = md_path.parent
    for idx, raw in enumerate(lines):
        if code_mask[idx]:
            continue
        for match in IMAGE_RE.finditer(raw):
            alt, raw_dest = match.group(1).strip(), match.group(2).strip()
            if not alt:
                report.error(idx + 1, "图片链接缺少有意义的替代文字（alt）")
            dest = raw_dest
            if dest.startswith("<") and dest.endswith(">"):
                dest = dest[1:-1].strip()
            if not dest:
                report.error(idx + 1, "图片链接地址为空")
                continue
            if re.match(r"^(?:https?://|data:)", dest, re.IGNORECASE):
                continue
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", dest) or dest.startswith(("/", "\\")):
                report.error(idx + 1, f"图片必须使用输出目录内的相对路径，不能使用绝对路径或临时路径：{raw_dest}")
                continue
            target = (base / unquote(dest)).resolve()
            try:
                target.relative_to(base.resolve())
            except ValueError:
                report.error(idx + 1, f"图片路径不能指向输出目录之外：{raw_dest}")
                continue
            if not target.is_file():
                report.error(idx + 1, f"图片文件不存在：{raw_dest}（解析为 {target}）")


def validate(text, md_path=None, questions_only=False):
    report = Report()
    lines, code_mask, fences = collect_lines(text, report)
    total, stats_counts, stats_line = parse_meta(lines, code_mask, report)
    tokens = tokenize_headings(lines, code_mask, report)
    model = parse_model(tokens, len(lines), report)
    validate_model_and_stats(model, total, stats_counts, stats_line, report)

    for section in model.all_sections:
        for question in section.questions:
            validate_question(
                question, section.title, lines, code_mask, fences, report, questions_only
            )

    validate_images(lines, code_mask, md_path, report)
    return report, model


def main():
    configure_stdout()
    parser = argparse.ArgumentParser(description="校验题目汇总 Markdown 的结构与一致性")
    parser.add_argument("markdown", help="待校验的 .md 文件路径")
    parser.add_argument(
        "--questions-only",
        action="store_true",
        help="仅提取题目模式：不检查答案、解析、选项辨析表和编程题代码块",
    )
    args = parser.parse_args()

    md_path = Path(args.markdown).expanduser()
    if not md_path.is_file():
        print(f"校验失败：找不到文件 {md_path}")
        sys.exit(2)
    try:
        text = md_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        print(f"校验失败：{md_path} 不是有效的 UTF-8 文件")
        sys.exit(2)
    except OSError as exc:
        print(f"校验失败：无法读取 {md_path}：{exc}")
        sys.exit(2)

    report, model = validate(text, md_path=md_path.resolve(), questions_only=args.questions_only)

    if report.errors:
        print(f"校验未通过：{len(report.errors)} 个错误，{len(report.warnings)} 个警告。")
        for message in report.errors:
            print(f"  [错误] {message}")
        for message in report.warnings:
            print(f"  [警告] {message}")
        sys.exit(1)

    sections = model.all_sections
    total_questions = sum(len(section.questions) for section in sections)
    type_count = len({section.title for section in sections})
    if model.mode == "group":
        summary = f"{len(model.groups)} 个来源分组，{type_count} 个题型"
        mode_text = "按来源分组"
    else:
        summary = f"{type_count} 个题型"
        mode_text = "按题型"
    print(
        f"校验通过（{mode_text}）：共 {total_questions} 题，{summary}；"
        f"0 个错误，{len(report.warnings)} 个警告。"
    )
    for message in report.warnings:
        print(f"  [警告] {message}")
    sys.exit(0)


if __name__ == "__main__":
    main()
