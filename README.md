# Claude 替换 Rochelle

已确认的第三人称存档为 `dist/Claude_Rochelle_hand_fix.vpk`。它包含 Claude 的比例适配、颈部姿势及持械手指修正。第一人称手臂与选人、HUD、倒地头像在后续阶段验收。

## 本地试装与卸载

1. 退出《求生之路 2》，将试装 VPK 放入游戏目录下的 `left4dead2/addons`。
2. 在游戏的「附加内容」中启用 Claude 试装包。当前安装中的 **Cheyanne [Girls' Frontline 2] : Rochelle** 占用同一个模型路径，测试时请只启用其中一个 Rochelle 替换包。
3. 进入使用二代求生者的单人战役，检查至少一个待机、跑步、持械、蹲姿和倒地场景。
4. 退出游戏后移走试装 VPK，并根据需要重新启用此前使用的 Rochelle 模组。重新启动游戏即可验证恢复结果。

## 第三人称重建

手动下载的依赖放在 `D:/59651/Downloads`。Blender 使用本机安装的 5.3 版，插件在项目的 `work/dependencies` 下使用。

| 目录 | 内容 |
| --- | --- |
| `work/source/Claude` | 用户提供的 PMX、贴图和原包署名 |
| `work/dependencies/mmd-release/mmd_tools` | MMD Tools 4.5.11 |
| `work/dependencies/sourceio/SourceIO` | SourceIO 6.1.0，用于转换 VTF |
| `work/decompiled` | 从本机游戏 VPK 提取并用 Crowbar 0.68 反编译的 Rochelle 模型参考 |

用 `tools/vpk.py` 从本机游戏的 `left4dead2/pak01_dir.vpk` 提取 `models/survivors/survivor_producer.*`。用 Crowbar 将这些模型参考反编译到 `work/decompiled`。在 Blender 后台依次运行 `tools/import_claude.py`、`tools/fit_claude.py`、`tools/build_materials.py` 和 `tools/compile_body.py`。运行编译脚本时，在 Blender 参数末尾加入 `-- --valve-game "D:/steam/steamapps/common/Left 4 Dead 2"` 以指定官方 Authoring Tools 所在的游戏目录。随后用 Python 运行 `tools/package_body.py`，并用 `tools/vpk.py <VPK> '*' --verify` 校验包。

编译输出和日志位于 `work`。独立模型与贴图、截图及打包产物由本地工作目录管理。素材来源见 [CREDITS.md](CREDITS.md)。

## 颈部微调存档重建

用 Crowbar 将本机的 `models/survivors/anim_producer.mdl`（同目录需要 `anim_producer.ani`）反编译到 `work/reference-animations`，将 `models/survivors/anim_gestures.mdl` 反编译到 `work/proportion-repair/gesture-reference`。准备上节的 PMX 导入文件、材质和 Rochelle 原版模型参考后，在 Blender 后台运行 `work/proportion-repair/prototype.py`，再运行 `work/neck-adjustment/build_neck.py`。后者输出包含颈部微调的 VPK。存档 VPK 和用于原模对照的 Blender 工程另存于 `snapshots/neck-approved`。

## 持械手指修复存档重建

完成颈部微调版后，在 Blender 后台运行 `work/hand-repair/build_hands.py`。脚本以游戏持械动作的指节位移为参考，并验证原有模型几何及比例修正。已确认的 VPK 和抽样结果另存于 `snapshots/hand-approved`。
