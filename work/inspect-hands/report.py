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
VPK = HERE / "Claude_Rochelle_Inspect.vpk"
SHA = hashlib.sha256(VPK.read_bytes()).hexdigest()
before = {n:crc for n,crc,*_ in entries(HERE.parent/"finger-detail/Claude_Rochelle_Finger_Detail.vpk")}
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
    links=[]
    for caption,tag in shots:
        file=folder/f"trial-{item}-{tag}.jpg"
        assert file.stat().st_size>5000,file
        path=file.relative_to(HERE).as_posix()
        links.append(f'<a href="{path}" target="_blank">{caption}</a>')
    return " ".join(links),move[-4]


def make():
    sets=[check_log(flavor) for flavor in ("stock","custom")]
    output=['''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Claude 手模实机验收</title>
<style>body{font:16px/1.6 "Microsoft YaHei UI",sans-serif;color:#192d36;max-width:1280px;margin:2em auto;padding:0 18px}p{max-width:970px}code{overflow-wrap:anywhere}h1{font-size:27px}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:9px;text-align:left;border-bottom:1px solid #d6e1e5;vertical-align:top}th{background:#e4eef2;position:sticky;top:0}a{color:#006981;margin-right:5px;white-space:nowrap}tr:hover{background:#f3f8fb}small{color:#536c76}th:first-child{min-width:80px}</style>
<h1>Claude 替换 Rochelle · V 键检视测试</h1>
<p>TUMTaRA 单人测试。原版和本机自定义两组各 49 种常规手持装备，另测地图手模检查器。表格中的链接打开实际截图。每项均核对角色、当前装备和移动速度，速度单位为游戏单位／秒。</p>
<p>按 V 绑定的 +l4n_lookat 命令取样。时间标签表示发出指令后的采样点，无法保证每个模型都有对应动画或手指在画面中。五项加测单击、双击与双击长按。移动速度取自最后一列移动截图附近。</p>
<h2>三组对照</h2><p>从左至右为原版 Rochelle、修改前 Claude、试装版 Claude。点击可放大。各次实测按相同延时采样，动画进度可能略有差异。</p>
<div id="compare"></div><script>for(const item of ["pistol_magnum-middle","smg-loop","rifle-middle","fireaxe-middle","electric_guitar-middle"]){const section=document.createElement("div"); section.innerHTML="<strong>"+item+"</strong><br>";for(const run of ["rochelle","before","verified"]){const path="all-gear/"+run+"-custom/trial-"+item+".jpg"; section.innerHTML+='<a style="margin:0" target="_blank" href="'+path+'"><img width="33%" src="'+path+'"></a>'}document.getElementById("compare").append(section)}</script>''']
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
    output.append("</html>")
    body="\n".join(output)
    (HERE/"Inspect_Test.html").write_text(body,encoding="utf-8")
    print(SHA, "rows",body.count("<tr><td>"),"linked captures",body.count("<a href="))


if __name__=="__main__":
    make()





