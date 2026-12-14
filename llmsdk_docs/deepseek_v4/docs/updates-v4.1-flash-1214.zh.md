Source: https://api-docs.deepseek.com/zh-cn/updates (retrieved 2026-12-14; the 2026-12-14 entry, DeepSeek-V4.1-Flash-1214)

更新日志

时间: 2026-12-14​

DeepSeek-V4.1-Flash-1214 更新​

DeepSeek V4.1 Flash 通过英伟达和昇腾 950DT GPU 联合训练，现已迭代至最新版本 DeepSeek-V4.1-Flash-1214，官方网页端、APP 与 API 模型已同步变更为新模型。API 调用方式与价格保持不变，仍使用 deepseek-flash 即可访问最新模型。

性能–耗时帕累托改进
相比 DeepSeek-V4.1-Flash-1017，新模型在各基准测试中取得了显著提升：

Terminal Bench 4.1: 61.1

Terminal Bench Science 0.1: 46.5

SWE-sweep: 13.1

OSWorld V2.1: 83.3

THU-ResearchMath: 65.7

说明：v4.1-flash-1214 的 coding agent 分数通过 Claude Code 框架测试得到；THU-ResearchMath 为来自清华大学的 65 道研究级数学问题的私有测试集。

在总输出长度与前代相近的情况下，新模型借助并行工具调用显著减少等待工具返回的次数与时间，大幅缩短端到端任务耗时。

自动电脑操作（Computer Use）
DeepSeek-V4.1-Flash-1214 重点强化了自主使用电脑执行长程复杂任务的能力。借助 Agent 框架，用户只需授予相应权限并给出明确指令，模型即可在后台操作电脑、读取屏幕信息并完成一系列操作，达成任务目标。新模型的 CUA 能力可在 DeepSeek Harness、Codex、Claude Code、OpenCode 等框架中调用，并适配 DSH CUA、Trycua、Codex CUA 等 Computer Use 后端组合。配置方法见自动电脑操作。

项目构建与自我改进能力增强
以较少的提示和素材参考从零构建完整项目的能力持续提升，包括 3D 建模与视频动态场景重建；模型自我训练所需的算子编写、基础设施与框架设计等能力也得到增强。

