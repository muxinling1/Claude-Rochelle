# Claude 替换 Rochelle

当前正式版为 **v1.0.0 HUD 头像版**（验收存档 `9e68ae7`）。它包含 Claude 的第三人称角色、第一人称手模、选人头像和游戏内 HUD／计分板头像。倒地时显示 Rochelle 原版图像。素材署名见 [CREDITS.md](CREDITS.md)。

## 安装与卸载

1. 退出游戏。使用验收存档中的 [GitHub Release 中的 Claude_Rochelle_HUD_Portrait.vpk](https://github.com/muxinling1/Claude-Rochelle/releases/download/v1.0.0/Claude_Rochelle_HUD_Portrait.vpk)。
2. 手动安装时，把 VPK 放进游戏目录的 `left4dead2/addons`。使用 FireAxe 管理时，导入这个 VPK 并启用 HUD 头像版。
3. 在「附加内容」或 FireAxe 中只启用一个 Rochelle 替换包。若此前装了 `Claude_Rochelle_Incap_Portrait.vpk`，请先停用它，再启用 HUD 头像版。
4. 在本地单人模式选择 Rochelle，确认选人和 HUD 头像。卸载时先退出游戏，再停用或移走该 VPK。

[HUD 验收清单](release/checkpoints/2026-12-14-hud-portrait/manifest.json) · [v1.0.0 发布说明与校验文件](https://github.com/muxinling1/Claude-Rochelle/releases/tag/v1.0.0)

## 许可

项目原创代码和文档采用 [MIT](LICENSE)。VPK 中的角色原案、模型、贴图和头像插图按各自权利人的条款使用，详见 [素材署名](CREDITS.md)。正式 VPK 供非商业用途。

## 历史存档与重建

- `final/` 保留已实机验收的 VPK、第一人称 Blender 工程、编译用网格与 VTF，以及验收记录。
- `release/` 保存最终 QC、VRD、VMT、插件说明和 SHA-256 清单。
- `final/清理清单.md` 和 `final/清理清单.csv` 记录本次盘点中可手动清理的项目文件和游戏截图。

若本地已有早期握姿校准版的完整归档，可在项目根目录运行下面的命令，核验对应 VPK、Blender 工程和构建输入。

```powershell
python tools/rebuild_final.py
```

需要重编译时，使用 Blender 调用系统中已安装的 Left 4 Dead 2 Authoring Tools。修改两条安装路径可在其他机器上使用。编译后的包输出到新位置。

```powershell
$blender = 'D:\steam\steamapps\common\Blender\blender.exe'
$game = 'D:\steam\steamapps\common\Left 4 Dead 2'
& $blender --background --factory-startup --python-exit-code 1 --python 'tools/rebuild_final.py' -- --game $game --output 'dist/Claude_Rochelle_rebuilt.vpk'
```

制作过程记录见 [第一人称手模制作与修复流程.md](第一人称手模制作与修复流程.md)。该命令只重建早期握姿校准版。
