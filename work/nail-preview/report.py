"""Link verified hand-view evidence to the exact item class and VPK revision."""
from pathlib import Path
import html
import json
import hashlib
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/"tools"))
from vpk import entries
ITEMS = {
    "枪械": ("pistol dual_pistol pistol_magnum smg smg_silenced smg_mp5 pumpshotgun shotgun_chrome autoshotgun shotgun_spas rifle rifle_ak47 rifle_desert rifle_sg552 hunting_rifle sniper_military sniper_scout sniper_awp rifle_m60 grenade_launcher",
           "单手枪 双枪 马格南 Uzi 消音冲锋枪 MP5 泵动霰弹枪 铬合金霰弹枪 自动霰弹枪 SPAS-12 M16 AK-47 SCAR SG552 猎枪 军用狙击枪 Scout AWP M60 榴弹发射器"),
    "近战": ("fireaxe electric_guitar knife tonfa machete crowbar katana baseball_bat cricket_bat frying_pan golfclub pitchfork shovel chainsaw",
           "消防斧 电吉他 小刀 警棍 砍刀 撬棍 武士刀 棒球棒 板球拍 平底锅 高尔夫球杆 草叉 铁铲 电锯"),
    "物品": ("adrenaline pain_pills first_aid_kit defibrillator upgradepack_incendiary upgradepack_explosive molotov pipe_bomb vomitjar",
           "肾上腺素 止痛药 医疗包 除颤器 燃烧弹药包 高爆弹药包 燃烧瓶 土制炸弹 胆汁瓶"),
    "搬运": ("gnome cola_bottles gascan propanetank oxygentank fireworkcrate","地精 可乐 汽油桶 丙烷罐 氧气瓶 烟花箱"),
    "地图附加": ("handinspector","手模检查器"),
}
VPK = HERE / "Claude_Rochelle_Rose_Pearl.vpk"
SHA = hashlib.sha256(VPK.read_bytes()).hexdigest()
before = {n:crc for n,crc,*_ in entries(HERE.parent/"forearm-twist/Claude_Rochelle_Twist.vpk")}
after = {n:crc for n,crc,*_ in entries(VPK)}
assert after.keys() == before.keys()
assert {n for n in before if before[n]!=after[n]} == set(json.loads((HERE/"validation.json").read_text())["changed"])
assert SHA==json.loads((HERE/"validation.json").read_text())["sha256"]


def check_log(flavor):
    states={}
    folder=HERE/"all-gear"/("verified-"+flavor)
    for log in sorted(HERE.glob("verified-"+flavor+"*.log")):
        content=log.read_text(encoding="utf-8-sig")
        assert SHA.upper() in content and "Original game configuration restored." in content,log
        for line in content.splitlines():
            if line.startswith("CLAUDE_TC5B5 "):
                tokens=line.split()
                assert tokens[2]=="1" and tokens[3].endswith("survivor_producer.mdl")
                states[tokens[1]]=tokens
    return folder,states


def evidence(item,kind,folder,states):
    hold=states[item+"-hold"]
    move=states[item+"-move"]
    assert hold[4]==move[4] and int(move[-4])>20,(item,hold,move)
    if kind=="近战" and item!="chainsaw" or item=="handinspector":
        expected={"knife":"knife_t","baseball_bat":"bat","handinspector":"hand_inspect"}.get(item,item)
        assert hold[4]=="weapon_melee" and hold[7].lower().endswith("/v_"+expected+".mdl"),hold
    else:
        assert hold[4]=="weapon_"+("pistol" if item=="dual_pistol" else item),hold
    if item in {"pistol","dual_pistol"}:
        assert ("dual_pistola" in hold[7].lower())==(item=="dual_pistol")
    shots=[("持握","hold"),("起始","extend"),("中段①","loop"),("中段②","middle"),("检视中移动","walkinspect"),("松键后","return"),("移动","move")]
    if item in ('rifle','smg','pistol_magnum','fireaxe','electric_guitar'):
        shots += [("单击","tap"),("双击","double"),("双击长按","doublehold")]
    shots.append(("持续移动","stride"))
    for i in range(1,7):
        if (folder/f"trial-{item}-step{i}.jpg").exists(): shots.append((f"连拍{i}",f"step{i}"))
    if kind=="近战":shots.extend([("挥击","swing"),("收势","recover")])
    note=""
    if kind=="枪械" and item!="rifle_m60":
        shots.extend([("换弹①","early"),("换弹②","reload")])
        x,y,z=[int(states[item+"-"+suffix][5]) for suffix in ("hold","low","restored")]
        note=f" · 弹量 {x} → {y} → {z}"
        if not y<x<=z:
            note+="（未确认完整换弹）"
            print("CHECK",folder.name,item,x,y,z)
    links=[]
    for caption,tag in shots:
        file=folder/f"trial-{item}-{tag}.jpg"
        assert file.stat().st_size>5000,file
        path=file.relative_to(HERE).as_posix()
        links.append(f'<a href="{path}" target="_blank">{caption}</a>')
    return " ".join(links),move[-4]+note


def make():
    sets=[check_log(flavor) for flavor in ("stock","custom")]
    output=['''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Claude 手模实机验收</title>
<style>body{font:16px/1.6 "Microsoft YaHei UI",sans-serif;color:#192d36;max-width:1280px;margin:2em auto;padding:0 18px}p{max-width:970px}code{overflow-wrap:anywhere}h1{font-size:27px}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:9px;text-align:left;border-bottom:1px solid #d6e1e5;vertical-align:top}th{background:#e4eef2;position:sticky;top:0}a{color:#006981;margin-right:5px;white-space:nowrap}tr:hover{background:#f3f8fb}small{color:#536c76}th:first-child{min-width:80px}</style>
<h1>Claude 替换 Rochelle · 裸粉水晶与贝母珠光指甲</h1>
<p>TUMTaRA 单人测试。原版和本机自定义两组各 49 种常规手持装备，另测地图手模检查器。表格中的链接打开实际截图。每项均核对角色、当前装备和移动速度，速度单位为游戏单位／秒。</p>
<p>按 V 绑定的 +l4n_lookat 命令取样。时间标签表示发出指令后的采样点，无法保证每个模型都有对应动画或手指在画面中。五项加测单击、双击与双击长按。移动速度取自移动帧。换弹记录列出初始、减少后和动作结束时的弹量。M60 未测换弹。随身和搬运物品仅检查持握、检视取样及移动。</p>
<p>自定义组第 9 项自动霰弹枪首次测试时截图中断，已重新启动单人地图，从该项起补测。原版高尔夫球杆首次移动速度为 6，补测为 196。下表展示补测后的记录。手指被物品或袖口挡住的画面仅能观察露出的部分。</p><h2>材质与光照</h2><p>第一张是 Blender 设计预览，其余为本次本地单人实机截图。游戏内使用甲床渐变、法线和局部高光模拟珠光，未使用透明网格。高光随角度和亮度变化，实际效果以游戏截图为准。</p>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:10px"><a href="rose-pearl.png">Blender 设计预览<br><img width="100%" src="rose-pearl.png"></a><a href="rose-tumtara/material-nails.jpg">实机 · 双手近景<br><img width="100%" src="rose-tumtara/material-nails.jpg"></a><a href="rose-tumtara/material-open.jpg">实机 · 拇指甲面<br><img width="100%" src="rose-tumtara/material-open.jpg"></a><a href="rose-tumtara/material-spread.jpg">实机 · 双手展开<br><img width="100%" src="rose-tumtara/material-spread.jpg"></a><a href="rose-tumtara/material-hands-180.jpg">实机 · 朝向 180°<br><img width="100%" src="rose-tumtara/material-hands-180.jpg"></a><a href="rose-tumtara/material-hands-0.jpg">实机 · 朝向 0°<br><img width="100%" src="rose-tumtara/material-hands-0.jpg"></a><a href="rose-tumtara/material-hands-90.jpg">实机 · 朝向 90°<br><img width="100%" src="rose-tumtara/material-hands-90.jpg"></a><a href="rose-tumtara/material-medkit.jpg">实机 · 医疗包<br><img width="100%" src="rose-tumtara/material-medkit.jpg"></a><a href="rose-tumtara/material-adrenaline.jpg">实机 · 肾上腺素<br><img width="100%" src="rose-tumtara/material-adrenaline.jpg"></a><a href="rose-c1m2_streets/material-indoor.jpg">室内 · 手电筒开启<br><img width="100%" src="rose-c1m2_streets/material-indoor.jpg"></a><a href="rose-c1m2_streets/material-flashlight.jpg">室内 · 手电筒关闭<br><img width="100%" src="rose-c1m2_streets/material-flashlight.jpg"></a></div>''']
    output.append(f'<p><code>{VPK.name}<br>SHA-256 {SHA}</code></p>')
    for group,(items,labels) in ITEMS.items():
        output.append(f"<h2>{group} · {len(items.split())}</h2><table><thead><tr><th>游戏栏位</th><th>原版</th><th>本机自定义</th></tr></thead><tbody>")
        for item,label in zip(items.split(),labels.split(),strict=True):
            output.append(f"<tr><td>{label}<br><small>{item}</small></td>")
            for folder,states in sets:
                links,speed=evidence(item,group,folder,states)
                output.append(f"<td>{links}<br><small>移动速度 {speed}</small></td>")
            output.append("</tr>")
        output.append("</tbody></table>")
    output.append("<h2>附加效果取样</h2>")
    for title,(folder,states) in zip(("原版","自定义"),sets):
        output.append("<p>"+title+"　")
        for key,label in [("LASER_SIGHT","激光"),("INCENDIARY_AMMO","燃烧"),("EXPLOSIVE_AMMO","高爆")]:
            file=folder/f"trial-{key}-equipped.jpg"
            assert file.is_file() and states[key+"-equipped"][4]=="weapon_rifle"
            output.append(f'<a href="{file.relative_to(HERE).as_posix()}">{label}</a>')
        output.append("</p>")
    output.append("</html>")
    body="\n".join(output)
    (HERE/"Rose_Pearl_Test.html").write_text(body,encoding="utf-8")
    print(SHA, "rows",body.count("<tr><td>"),"linked captures",body.count("<a href="))


if __name__=="__main__":
    make()













