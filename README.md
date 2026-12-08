# Claude 替换 Rochelle

当前验收版是握姿校准版。它包含已确认的第三人称角色与第一人称双手，沿用 Rochelle 的名字、语音和动作。选人、HUD 和倒地头像沿用游戏资源。素材署名见 [CREDITS.md](CREDITS.md)。

## 安装与卸载

1. 退出游戏，将 `final/Claude_Rochelle_calibrated_grip.vpk` 放入游戏目录的 `left4dead2/addons`。
2. 启动游戏，在「附加内容」中启用 Claude，并只启用一个 Rochelle 替换包。
3. 卸载时退出游戏，移走该 VPK，再重新启动。

## 最终存档

- `final/` 保留已实机验收的 VPK、第一人称 Blender 工程、编译用网格与 VTF，以及验收记录。
- `release/` 保存最终 QC、VRD、VMT、插件说明和 SHA-256 清单。
- `final/清理清单.md` 和 `final/清理清单.csv` 记录本次盘点中可手动清理的项目文件和游戏截图。

在项目根目录运行下面的命令，核验已验收的包、Blender 工程和归档输入。

```powershell
python tools/rebuild_final.py
```

需要重编译时，使用 Blender 调用系统中已安装的 Left 4 Dead 2 Authoring Tools。修改两条安装路径可在其他机器上使用。编译后的包输出到新位置。

```powershell
$blender = 'D:\steam\steamapps\common\Blender\blender.exe'
$game = 'D:\steam\steamapps\common\Left 4 Dead 2'
& $blender --background --factory-startup --python-exit-code 1 --python 'tools/rebuild_final.py' -- --game $game --output 'dist/Claude_Rochelle_rebuilt.vpk'
```

制作过程记录见 [第一人称手模制作与修复流程.md](第一人称手模制作与修复流程.md)。当前版的重建所用输入已纳入最终存档。
