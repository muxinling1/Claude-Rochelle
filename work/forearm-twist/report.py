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
VPK = HERE / "Claude_Rochelle_Twist.vpk"
SHA = hashlib.sha256(VPK.read_bytes()).hexdigest()
before = {n:crc for n,crc,*_ in entries(HERE.parent/"mesh-detail/Claude_Rochelle_Mesh_Detail.vpk")}
after = {n:crc for n,crc,*_ in entries(VPK)}
assert after.keys() == before.keys()
assert {n for n in before if before[n]!=after[n]} <= {"models/weapons/arms/v_arms_producer_new."+x for x in ("mdl","dx90.vtx","vvd")}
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
<h1>Claude 替换 Rochelle · 前臂扭转辅助骨实测</h1>
<p>TUMTaRA 单人测试。原版和本机自定义两组各 49 种常规手持装备，另测地图手模检查器。表格中的链接打开实际截图。每项均核对角色、当前装备和移动速度，速度单位为游戏单位／秒。</p>
<p>按 V 绑定的 +l4n_lookat 命令取样。时间标签表示发出指令后的采样点，无法保证每个模型都有对应动画或手指在画面中。五项加测单击、双击与双击长按。移动速度取自移动帧。换弹记录列出初始、减少后和动作结束时的弹量。M60 未测换弹。随身和搬运物品仅检查持握、检视取样及移动。</p>
<h2>前臂与袖口对照</h2><p>每行左侧为上次存档，右侧为本次试装。前三行是固定前臂后单独回放腕部和辅助骨的 Blender 灰模。实机图按相同延迟取样，动作进度可能略有不同。单击图片查看原图。</p>
<p>离线检查中，纵向网格边拉伸超过 35% 的比例左侧由 39.50% 降至 34.46%，右侧由 34.97% 降至 33.18%。缩短超过 35% 的比例分别增加 0.83 和 0.73 个百分点。计算基于筛选后的动作中间帧，不能代表所有实机帧。六个自定义视角模型无法离线解析，已纳入游戏测试。</p>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:6px"><a href="before-left.png"><img width="100%" src="before-left.png"></a><a href="after-left.png"><img width="100%" src="after-left.png"></a><a href="before-right.png"><img width="100%" src="before-right.png"></a><a href="after-right.png"><img width="100%" src="after-right.png"></a><a href="before-turn.png"><img width="100%" src="before-turn.png"></a><a href="after-turn.png"><img width="100%" src="after-turn.png"></a><a href="reference/stock-trial-first_aid_kit-middle.jpg"><img width="100%" src="reference/stock-trial-first_aid_kit-middle.jpg"></a><a href="all-gear/verified-stock/trial-first_aid_kit-middle.jpg"><img width="100%" src="all-gear/verified-stock/trial-first_aid_kit-middle.jpg"></a><a href="reference/custom-trial-knife-middle.jpg"><img width="100%" src="reference/custom-trial-knife-middle.jpg"></a><a href="all-gear/verified-custom/trial-knife-middle.jpg"><img width="100%" src="all-gear/verified-custom/trial-knife-middle.jpg"></a><a href="reference/custom-trial-handinspector-hold.jpg"><img width="100%" src="reference/custom-trial-handinspector-hold.jpg"></a><a href="all-gear/verified-custom/trial-handinspector-hold.jpg"><img width="100%" src="all-gear/verified-custom/trial-handinspector-hold.jpg"></a><a href="reference/custom-trial-smg-loop.jpg"><img width="100%" src="reference/custom-trial-smg-loop.jpg"></a><a href="all-gear/verified-custom/trial-smg-loop.jpg"><img width="100%" src="all-gear/verified-custom/trial-smg-loop.jpg"></a><a href="reference/stock-trial-adrenaline-hold.jpg"><img width="100%" src="reference/stock-trial-adrenaline-hold.jpg"></a><a href="all-gear/verified-stock/trial-adrenaline-hold.jpg"><img width="100%" src="all-gear/verified-stock/trial-adrenaline-hold.jpg"></a></div>''']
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
    (HERE/"Twist_Test.html").write_text(body,encoding="utf-8")
    print(SHA, "rows",body.count("<tr><td>"),"linked captures",body.count("<a href="))


if __name__=="__main__":
    make()









