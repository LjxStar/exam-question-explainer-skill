# exam-question-explainer-skill

在学习中，老师经常要求在指定的 App 上练习，为了方便复习只能截图并丢给 AI 生成一份汇总文档，输出格式往往不统一、不美观，格式也可能不为 Markdown；每次都带上全套提示词太过繁琐。因此我用 AI 生成了这份试题汇总 Skill：把题目提取、独立作答、答案核对和统一排版固化下来，每次调用即可得到格式规范的 Markdown。

Agent Skill：从截图或文本中提取题目，按原材料分组或题型整理，逐题给出答案与解析，导出为统一排版的 Markdown（`.md`）。

## 快速开始

把本仓库地址直接发给 AI，例如在 dsh 中：

```text
请把 https://github.com/LjxStar/exam-question-explainer-skill 安装为 dsh 技能。
```

AI 应将仓库内容放到技能目录，**目录名必须为 `exam-question-explainer-skill`**：

- 用户级：`~/.dsh/skills/exam-question-explainer-skill`（Windows：`%USERPROFILE%\.dsh\skills\exam-question-explainer-skill`）
- 项目级：`<项目>/.dsh/skills/exam-question-explainer-skill` 或 `<项目>/.agents/skills/exam-question-explainer-skill`

手动安装：

```bash
git clone https://github.com/LjxStar/exam-question-explainer-skill.git \
  ~/.dsh/skills/exam-question-explainer-skill
```

> 将 `<your-name>` 替换为你的 GitHub 用户名。仓库根目录就是技能目录，包含 `SKILL.md`。

安装后，直接发送题目截图/文本并提出整理要求即可触发：

- `把这 3 张截图整理成题目汇总，冲突不用问我，直接给正确答案。`
- `按单元整理这份题库，导出 Markdown，只要题目不要答案。`
- `把截图里的题按题型整理为 操作系统-题目汇总-2026-12-15.md。`

## 功能

- **题型**：判断题、单选题、多选题、填空题、简答题、编程题，以及名词解释、计算题、论述题、材料/案例分析题、改错题、排序/连线题、翻译/写作题。
- **保留原分组**：原材料按单元、章节、试卷等组织时沿用原分组；按题型组织时按题型分节。
- **统一格式**：固定元数据、题号、答案/解析标签、选项辨析表、代码围栏与语言标签、本地配图相对路径。
- **答案冲突**：先独立作答再核对材料答案；冲突时询问保留原答案还是新答案。提示词明确要求不询问时，直接给正确答案并在 `**备注：**` 说明原答案错在哪里。
- **按需加载**：主 `SKILL.md` 只含工作流与格式；处理时仅读取实际出现题型的 `references/` 文件。
- **自带脚本**：`validate_markdown.py` 校验结构、统计、题号、标签、表格与图片；`prepare_assets.py` 复制去重配图。
- **默认文件名**：`{主题}-题目汇总-{YYYY-MM-DD}.md`；主题不明时用 `题目汇总-{YYYY-MM-DD}.md`。

## 输出约定

- 按题型：`## 一、单选题` → `### 1. 题干`。
- 按来源分组：`## 一、第一单元` → `### 一、单选题` → `#### 1. 题干`。
- 每题固定 `**答案：**`、`**解析：**`；选择题增加 `**选项辨析：**` 三列表格；每道题只出现一次答案和解析。

## 目录结构

```text
exam-question-explainer-skill/
├── README.md
├── SKILL.md
├── references/
│   ├── true-false.md
│   ├── single-choice.md
│   ├── multiple-choice.md
│   ├── fill-blank.md
│   ├── short-answer.md
│   ├── programming.md
│   └── other-types.md
└── scripts/
    ├── prepare_assets.py
    └── validate_markdown.py
```
