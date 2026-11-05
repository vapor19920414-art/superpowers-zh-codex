#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
superpowers-zh 重装后恢复 Codex 兼容措辞。
idempotent：已应用的改动会跳过，可安全重复执行。

背景：superpowers-zh 安装会覆盖共享 Skills。仓库内 policy overlay 是 SKILL.md
本地差异的唯一来源；本脚本先安全应用 overlay，再原子更新 Claude Code 的可用技能说明，
恢复已审查的触发、授权、测试、review 与验证规则；后一步失败会回滚本轮 overlay。

用法：python3 ~/.claude/skills/scripts/skills-codex-patch.py
"""
import os
import subprocess
import tempfile

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
SKILLS_BASE = os.path.dirname(SCRIPT_DIR)
CLAUDE_MD = os.path.join(os.path.dirname(SKILLS_BASE), 'CLAUDE.md')

# 仅用于外部 CLAUDE.md 的 description 改动；共享 SKILL.md 统一由 overlay 恢复。
CLAUDE_CHANGES = {
    'chinese-code-review': [
        ('仅在用户显式 /chinese-code-review 时调用，不要根据上下文自动触发。',
         '当用户要求做中文代码评审、请求 review 他人代码、或在中文团队语境下需要给出 review 意见时调用；用户未明确提出 review 需求时不自动触发。'),
    ],
    'chinese-commit-conventions': [
        ('仅在用户显式 /chinese-commit-conventions 时调用，不要根据上下文自动触发。',
         '当用户要求生成中文 commit message、配置中文 commitlint/husky/commitizen、或需要中文 changelog 时调用；用户未明确提出 commit 规范需求时不自动触发。'),
    ],
    'chinese-documentation': [
        ('仅在用户显式 /chinese-documentation 时调用，不要根据上下文自动触发。',
         '当用户要求做中文文档排版、检查中英文空格/全半角标点、或需要中文文案排版规范时调用；用户未明确提出文档排版需求时不自动触发。'),
    ],
    'chinese-git-workflow': [
        ('仅在用户显式 /chinese-git-workflow 时调用，不要根据上下文自动触发。',
         '当用户要求配置国内 Git 平台（Gitee/Coding.net/极狐 GitLab/CNB）SSH/HTTPS/凭据/CI、或做镜像同步时调用；用户未明确提出国内 Git 平台配置需求时不自动触发。'),
    ],
    'english-commit-conventions': [
        ('仅在用户显式 /english-commit-conventions 时调用，不要根据上下文自动触发。',
         '当用户要求生成英文 commit message、配置英文 commitlint/husky/commitizen、或面向跨国团队/开源项目需要英文 commit 规范时调用；用户未明确提出英文 commit 规范需求时不自动触发。'),
    ],
    'test-driven-development': [
        ('在实现任何功能或修复 bug 时使用，在编写实现代码之前',
         '仅当用户明确要求编写单元测试、补充测试用例、完善测试覆盖时使用；功能开发与代码改造流程中不自动触发，不编写失败测试或 TDD 前置测试'),
    ],
    'using-superpowers': [
        ('调用 Skill 工具', '调用相关技能'),
    ],
}

# CLAUDE.md "可用 Skills" 一节里无对应行的 skill
CLAUDE_MD_SKIP = {'english-commit-conventions'}


def plan_file(path, replacements):
    """在内存中规划替换，返回 (新内容, 应用数, 未匹配列表)。"""
    with open(path, encoding='utf-8') as f:
        s = f.read()
    hit = 0
    missed = []
    for old, new in replacements:
        if old in s:
            s = s.replace(old, new, 1)
            hit += 1
        elif new not in s:
            missed.append(old)
    return s, hit, missed


def preflight_overlay(overlay):
    """在临时目录验证 overlay 对当前共享 Skills 可应用或已应用。"""
    result = subprocess.run(
        ['git', 'apply', '--numstat', overlay],
        check=True, capture_output=True, text=True)
    targets = [line.rsplit('\t', 1)[-1] for line in result.stdout.splitlines()]

    with tempfile.TemporaryDirectory(prefix='codex-skill-overlay-') as temp_dir:
        for rel_path in targets:
            source = os.path.join(SKILLS_BASE, rel_path)
            if not os.path.exists(source):
                raise RuntimeError(f'overlay 目标不存在: {source}')
            target = os.path.join(temp_dir, rel_path)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(source, encoding='utf-8') as f:
                content = f.read()
            with open(target, 'w', encoding='utf-8') as f:
                f.write(content)

        reverse = subprocess.run(
            ['git', 'apply', '--reverse', '--check', overlay],
            cwd=temp_dir, capture_output=True, text=True)
        forward = subprocess.run(
            ['git', 'apply', '--check', overlay],
            cwd=temp_dir, capture_output=True, text=True)
        if reverse.returncode != 0 and forward.returncode != 0:
            detail = forward.stderr.strip() or reverse.stderr.strip()
            raise RuntimeError(f'overlay 无法安全应用: {detail}')
        return reverse.returncode == 0


def atomic_write(path, content):
    """在同目录写临时文件并原子替换，失败时保留原文件。"""
    directory = os.path.dirname(path)
    mode = os.stat(path).st_mode & 0o777
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
                mode='w', encoding='utf-8', dir=directory,
                prefix='.skills-codex-patch-', delete=False) as temp_file:
            temp_path = temp_file.name
            temp_file.write(content)
            temp_file.flush()
            os.fsync(temp_file.fileno())
        os.chmod(temp_path, mode)
        os.replace(temp_path, path)
        temp_path = None
    finally:
        if temp_path is not None and os.path.exists(temp_path):
            os.unlink(temp_path)


def main():
    planned_contents = {}
    errors = []

    # ---- Preflight 1: plan CLAUDE.md changes without writing ----
    claude_result = None
    if not os.path.exists(CLAUDE_MD):
        errors.append(f'CLAUDE.md 不存在: {CLAUDE_MD}')
    else:
        all_reps = []
        for name in sorted(CLAUDE_CHANGES):
            if name not in CLAUDE_MD_SKIP:
                all_reps.extend(CLAUDE_CHANGES[name])
        content, hit, missed = plan_file(CLAUDE_MD, all_reps)
        if missed:
            errors.append(f'CLAUDE.md 未匹配: {missed}')
        planned_contents[CLAUDE_MD] = content
        claude_result = hit

    # ---- Preflight 2: verify overlay against current shared Skills ----
    overlay_script = os.path.join(SKILLS_BASE, 'scripts', 'apply-local-skill-overlays')
    overlay = os.path.join(SKILLS_BASE, 'overlays', 'codex-local-policy.patch')
    if not os.path.isfile(overlay_script):
        errors.append(f'overlay 脚本不存在: {overlay_script}')
    if not os.path.isfile(overlay):
        errors.append(f'overlay 不存在: {overlay}')

    if errors:
        print('=== 预检失败，未修改任何文件 ===')
        for error in errors:
            print(f'  !! {error}')
        raise SystemExit(65)

    try:
        overlay_applied = preflight_overlay(overlay)
    except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:
        print('=== 预检失败，未修改任何文件 ===')
        print(f'  !! {exc}')
        raise SystemExit(65) from exc

    # ---- Apply only after every preflight passes ----
    print('=== 恢复共享 Skill policy overlay ===')
    subprocess.run(['bash', overlay_script, '--apply'], check=True)

    try:
        print('\n=== 恢复 CLAUDE.md "可用 Skills" 对应行 ===')
        print(f'  计划应用 {claude_result} 处')
        for path, content in planned_contents.items():
            with open(path, encoding='utf-8') as f:
                current = f.read()
            if current != content:
                atomic_write(path, content)
    except OSError:
        if not overlay_applied:
            subprocess.run(
                ['git', '-C', SKILLS_BASE, 'apply', '--reverse', overlay],
                check=True)
        raise

    print('\n完成。')


if __name__ == '__main__':
    main()
