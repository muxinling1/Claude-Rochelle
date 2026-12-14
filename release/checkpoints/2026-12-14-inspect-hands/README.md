# Claude 第一人称检视手模试装版

2026-12-14 本地存档。正式版、游戏安装和创意工坊条目保持原状。

本地快照位于 `snapshots/2026-12-14-inspect-hands/`。回退时先用 manifest.json 核对 SHA-256，再从快照取用 Claude_Rochelle_Inspect.vpk。同一时间只启用一个 Rochelle 替换包。可编辑源文件是 Claude_Inspect.blend。Inspect_Motion_Review.blend 用于对比动作，不能作为编译源。

本轮在上一版指节细化手模上加入指骨平移采样，调整 4060 个顶点的权重。仅第一人称手模的三个编译文件发生变化。检视样本中超过原长 1.5 倍的边占比从 0.208% 降至 0.180%，折角改善有限。部分动作的小指外展也出现在原版 Rochelle 上。

在本地单人模式使用 -insecure 测试。原版和自定义两组各 49 件装备及手模检查器。打开快照中的 Inspect_Test.html 查看 730 张测试截图和额外的对照图。截图为定时采样，无法保证所有帧都无变形。

脚本保存在 work/inspect-hands。重新构建还需要本机已有的 finger-detail、hand-shape-review、hand-material、tc5b5-view-arms、tpose-reference 等工作目录以及游戏和 Blender。直接恢复 VPK 无需重新编译。
