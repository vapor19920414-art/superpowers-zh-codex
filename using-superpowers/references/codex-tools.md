# Codex 工具映射

> 🇨🇳 **本节的工具映射表是 superpowers-zh 的增量内容，上游 obra/superpowers 没有。** 其余章节为上游内容的翻译。

Skills 使用 Claude Code 的工具名称。在 Codex 中遇到这些名称时，请使用对应的平台等价工具：

| Skill 中的引用 | Codex 等价工具 |
|---------------|---------------|
| `Task` 工具（派遣子 agent） | `spawn_agent` |
| 多个 `Task` 调用（并行） | 多个 `spawn_agent` 调用 |
| Task 返回结果 | `wait_agent` |
| Task 自动完成 | V2 无需处理（用完自动回收）；仅 V1 需要 `close_agent` 释放槽位 |
| `TodoWrite`（任务跟踪） | `update_plan` |
| `Skill` 工具（调用 skill） | Skills 原生加载——直接按说明操作 |
| `Read`、`Write`、`Edit`（文件） | 使用原生文件工具 |
| `Bash`（执行命令） | 使用原生 shell 工具 |

## 子 Agent 派遣需要多 Agent 支持

在 Codex 配置文件（`~/.codex/config.toml`）中添加：

```toml
[features]
multi_agent = true
```

启用后，`dispatching-parallel-agents` 和 `subagent-driven-development` 这类 skill 所用的多智能体工具就可用了。**你拿到哪些工具，取决于你的模型预设选中的多智能体版本**（当前的预设跑 V2，较老的跑 V1）。当你的实际工具列表与任何表格（**包括本文这张**）不一致时，以实际工具列表为准。

- **派生（Spawning）：** 用 `spawn_agent {fork_turns: "none"}` 给子代理一个干净的上下文；默认值 `"all"` 会把你的**整份对话记录**复制进子代理。在 Codex 0.145+ 上，`~/.codex/agents/` 下的角色文件通过 `agent_type` 挂到隔离 fork 上。全历史 fork 继承父模型和推理强度，不接受 `model` 或 `reasoning_effort` 覆盖；只有隔离 fork 才能按当前工具允许列表覆盖这些参数。
- **修复轮次（Fix rounds）：** 用 `followup_task` 唤回实现者 —— 它会送达你的消息、触发一个回合，并在 harness 已经回收该子代理时透明地把它重新装载回来。绝不要因为「派生出去的 agent 不能再被发消息」这种想当然而重新派一个新的实现者；在 V2 上它**总是**可以。
- **生命周期（Lifecycle）：** **V2 没有 `close_agent`。** 完成的子代理会在需要槽位时被自动回收，放着不管不产生任何成本。只有 V1 会话才有 `close_agent` —— 在那里，审查者返回审查结果后就关掉它，每个实现者在其任务的审查通过后关掉。
- **模型名：** 绝不要把 skill、表格或旧会话里的模型名直接抄进 `spawn_agent` 而不先对照你**当前**的 spawn 允许列表 —— V2 只接受具备 V2 能力的预设，其余会直接硬报错。

## 等待子代理

遵循 [子代理等待与结果核对](../SKILL.md#子代理等待与结果核对)。还有本地工作时继续推进。需要等待时，若当前会话提供 `wait_agent`，在工具允许的 `timeout_ms` 范围内选择同时满足交互上限和任务剩余时间的值。

收到结果后核对回报与任务范围。超时且状态未知时，若当前会话提供 `list_agents`，用它核对原任务是否仍在运行、已完成或已失败。仍在运行的任务继续使用原句柄。缺少可用等待接口时，沿用通用规则标明未返回的结果。

## 派生时的模型路由

默认省略 `model` 和 `reasoning_effort`，让子代理继承当前会话。只有用户或正在执行的 skill 明确要求角色路由时，才使用 `fork_turns: "none"`，并在当前工具允许列表内同时设置 `model` 和 `reasoning_effort`。不要给全历史 fork 传覆盖参数。

## MCP 排障与验收

排查 MCP 时，先只读核对目标宿主的注册项和启动入口，再按需发起有时限的 `initialize` 握手。验收当前会话时，核对实际暴露的工具，并执行一次已授权的真实调用。记录证据覆盖到哪个阶段，以及工具未暴露、受策略限制或调用失败的实际状态。

使用 CLI 等替代入口前，确认用户授权和宿主策略均允许。单独记录替代入口的调用结果，保留原 MCP 路径的验收状态。

> 提炼自 iCode `references/environment_diagnostics.md` 和 `references/mcp_per_step.md`。

## 环境检测

创建 worktree 或收尾分支的 skill，应当在动手之前用**只读**的 git 命令检测环境：

```bash
GIT_DIR=$(cd "$(git rev-parse --git-dir)" 2>/dev/null && pwd -P)
GIT_COMMON=$(cd "$(git rev-parse --git-common-dir)" 2>/dev/null && pwd -P)
BRANCH=$(git branch --show-current)
```

- `GIT_DIR != GIT_COMMON` → 已经在一个链接的 worktree 里（跳过创建）
- `BRANCH` 为空 → detached HEAD（无法从沙箱里建分支/推送/开 PR）

各 skill 如何使用这些信号，见 `using-git-worktrees` 的第 0 步与 `finishing-a-development-branch` 的第 1 步。

## Codex App 的收尾

当沙箱阻止建分支/推送操作时（在外部托管的 worktree 里处于 detached HEAD），agent 应保留工作区改动，并告知用户改用 App 的原生控件：

- **"Create branch"** —— 命名分支，然后通过 App UI 完成 commit/push/PR
- **"Hand off to local"** —— 把工作转交到用户的本地检出

agent 仍然可以运行已授权的验证，并输出建议的分支名、commit message 和 PR 描述供用户复制。只有用户明确授权后才精确暂存和提交任务范围内的文件；不得用 `git add -A` 收入无关改动。
