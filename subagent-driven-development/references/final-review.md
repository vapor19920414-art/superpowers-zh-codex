## 最终审查

覆盖整个分支的最终审查从目标项目工作树运行 `bash "<技能目录>/scripts/review-package" PLAN_FILE MERGE_BASE HEAD`，MERGE_BASE 是分支起点。使用 requesting-code-review 的 [code-reviewer.md](../../requesting-code-review/code-reviewer.md)，逐个 Git 根填写 `{REVIEW_SCOPES}`，附上这次生成的审查包或等价的分层 diff。按「模型选择」分派审查者，并提供账本中延后的 Minor 和已搁置的问题。

如果覆盖整个分支的最终审查返回了发现，用**一个**修复子智能体带着**完整的**发现清单去分派——不要一条发现一个修复者。逐条发现各派一个修复者，每个都要重建上下文、重跑测试套件；真实会话里，一次最终审查的修复浪潮花掉的成本超过它全部任务的总和。然后对这波修复跑**恰好一次**定向复审：保留最终审查包，在目标项目工作树运行 `bash "<技能目录>/scripts/review-package" PLAN_FILE FIX_BASE HEAD`，把前后两份包都交给 [re-review-prompt.md](../re-review-prompt.md)。残留的发现按任务循环里熔断那套来裁定：带裁定搁置，或者对承重项作出裁决并把你的决定记进账本。只有上面那四类才会在这里让你停下。**没有第二波修复**——残留的承重发现会在 finishing-a-development-branch 呈现选项时浮到你人类伙伴面前。
