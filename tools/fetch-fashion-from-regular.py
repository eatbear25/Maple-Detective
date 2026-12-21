"""從『正式版新楓之谷』客戶端（沒加密的舊 .wz）補烤經典版缺的時裝。

**為什麼有這支**：2026-12-17「薪火」改版後經典版客戶端被 GUPS AddressableShield 加密，
`fetch-fashion-assets.py`（要讀經典版客戶端算指紋＋拿 islot/vslot）整支跑不動了。但站長電腦
另外裝了 Gamania 的**正式版**新楓之谷 `C:\\Program Files\\gamania Games\\MapleStory`，它還是
**沒加密的舊 .wz**，而且經典版的點裝／聯名品多半跟正式版共用同一個 itemId——所以兩邊共用的
時裝可以從正式版補。這**不是繞過加密**（正式版本來就沒鎖，跟 maplestory.io 同性質）。

**資料怎麼拿**：不自己解 .wz，借站長裝的 **MapleSalon2**（它用 `wz_reader` 讀這個 client）執行時
開的本機 axum 服務：
  - `/node/json/Character/<folder>/<id>.img?force_parse=true&simple=true` → 結構（每個動作/影格/
    部件的 origin、map 錨點、z、_outlink）
  - `/node/image/<同路徑>/<part>?force_parse=true` → 該部件的像素（webp；會自動跟著 _outlink 到
    _Canvas）。**一定要 /node/image＋force_parse**；/node/icon 不會 parse、也不跟 _outlink，一律 404。
  - 消耗品沒有，但本工具只處理裝備/臉/髮類時裝。

把這些組成 maplestory.io 單件 JSON 的形狀（frameBooks→frames→effects{image,origin,mapOffset,
position}），再呼叫 `fetch-fashion-assets.py` 原本的 `bake()`／`save_baked()`——**輸出格式完全沿用**
（v1/<id>.json ＋ icons/fashion/<id>.png），所以 renderer 不用動。coverage 補一筆 state=ok。
縮圖用正式版的 `info/icon`（臉／髮沒有 icon，照舊用 default 那格拼）。

**點裝武器**（170xxxx）在 wz 裡不是直接掛動作，而是「每種武器類型一份」（`30`、`49`…底下才是
stand1、walk1…），組成 maplestory.io 的 `frameBooksPerWeaponType`；每個動作只抓 `pick_books()`
會挑中的那一型（30 優先），其他型不抓，省請求。

**新衣服怎麼進試衣間目錄**：目錄的來源 `cash-items.json` 是從經典版客戶端抽的，加密後抽不到新的。
所以這支遇到 `cash-items.json` 沒有的道具，會把部位／佔格／性別／名稱寫進
`reference-data/cash-items-supplement.json`，`build-fashion-data.py` 把兩份併起來（同 id 以
cash-items.json 為準）。部位照資料夾、佔格照正式版 info、性別照 `extract-cash-items.py` 的
`guess_gender()`（同一份規則）。**名稱以經典版官方寫法為準**：`--merchant`／`--event` 用機率表上的
名字，手動指定的 id 才退回正式版字串表（髮型與臉型每個顏色的名字不在機率表上，一律用正式版的）。

**新衣服的清單從哪來**（經典版客戶端讀不到，2026-12-20 查過）：
  - `--merchant`：神秘商人，讀 `merchant.json`（`fetch-gacha-odds.py` 抓的官方機率表）。髮型與臉型
    在表上是**券**（「蘿米髮型券」「蘿米整形券」，分類是 utility 不是 outfit），`merchant_coupons()`
    換成「黑色蘿米髮型」「蘿米臉型」再照下面機率頁的規則比對、展開 8 色。
  - `--event <eventAdId>`：直接讀官方機率頁（`/api/EventAd/GetDetail`）。**閃亮／璀璨彗星是 18945、
    皇家美容院是 18938**（入口在神秘商人機率頁的 links，網址每期沿用、換內容）。只服務當期，
    **每期換期都要跑**，過期就撈不到了。
  - 商城公告的商品列表是圖片，維護公告只寫主題名，都不能直接當清單用。
  - **經典版客戶端會提前放好之後才賣的東西**：10/29 抽的那份已經含 11/05～12/03 的閃亮彗星與
    皇家美容院（逐件跟公告圖核對過），所以加密以前的期數不用補，缺的是 12/17 改版加的。

**機率頁的名稱怎麼對到 itemId**（`resolve_event_names()`）：
  - 裝備：名稱完全相同；對不到就拿掉「(男)／(女)」再找，多個時照性別碼挑；再不行查 `NAME_ALIASES`
    （兩邊寫法不同、人工查過的）。
  - 髮型：機率表只寫黑色（「黑色守護髮型」），尾巴的「造型／髮型」兩邊會寫不一樣，忽略後比對。
    同名有好幾組時取**編號最小的那組**，再展開 8 色（個位數 0–7）。依據：已在試衣間的同名髮型，
    經典版收的都是最小那組（藍迪 36920 不收 47210、浪漫編織 31370 不收 34340…）。
  - 臉型：只取 2 開頭的（5 開頭是正式版後來的延伸版，經典版一個都沒收），同名有好幾組時取編號最小
    的一組；男、女兩邊都列的（泉水、開朗）取最小的兩組，再展開 8 色（百位數 0–7）。

用法（**要先把 MapleSalon2 打開、而且它設定讀的是正式版客戶端**）：
    python tools/fetch-fashion-from-regular.py --merchant  # 神秘商人機率表裡、試衣間還沒有的衣服、髮型、臉型（每期跑一次）
    python tools/fetch-fashion-from-regular.py --event 18945 18938  # 閃亮彗星＋皇家美容院（每期跑一次）
    python tools/fetch-fashion-from-regular.py --event 18945 --dry-run  # 只列出會補哪些，不烤
    python tools/fetch-fashion-from-regular.py             # 補預設那批（maplestory.io 都沒有的 10 件）
    python tools/fetch-fashion-from-regular.py 1002822 26090
    python tools/fetch-fashion-from-regular.py --api http://127.0.0.1:14878
之後要跑 `python tools/build-fashion-data.py` 把 preview 狀態併進 catalog，
再跑 `python tools/build-merchant-data.py`（神秘商人改用時裝縮圖）。

**限制**：正式版的圖不一定是經典版的畫法（經典版有些用的是大改版以前的舊圖，見 CLAUDE.md
「時裝與特效」），經典版加密後沒辦法比指紋驗證，看起來不對要人工確認。道具特效層（ItemEff）
也還沒從正式版抽。

找 MapleSalon2 的埠（動態）：PowerShell
    Get-NetTCPConnection -State Listen | ? {(Get-Process -Id $_.OwningProcess).Name -eq 'maplesalon2'}
"""

import argparse
import base64
import html
import importlib.util
import io
import json
import os
import re
import sys
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone

from PIL import Image

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(PROJECT, "tools")
REF = os.path.join(PROJECT, "reference-data")
CASH_PATH = os.path.join(REF, "cash-items.json")
SUPPLEMENT_PATH = os.path.join(REF, "cash-items-supplement.json")
MERCHANT_PATH = os.path.join(PROJECT, "src", "data", "generated", "merchant.json")


def _load_tool(name, filename):
    """載入檔名有連字號的工具腳本（不會執行它的 main）。"""
    spec = importlib.util.spec_from_file_location(name, os.path.join(TOOLS, filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# 沿用 fetch-fashion-assets.py 的烤圖與輸出、extract-cash-items.py 的部位對照與性別規則
ffa = _load_tool("ffa", "fetch-fashion-assets.py")
eci = _load_tool("eci", "extract-cash-items.py")

# maplestory.io 都查無、長期畫不出來的經典版時裝（CLAUDE.md 記的那 10 件）
DEFAULT_ITEMS = [1002822, 26090] + list(range(57068, 57769, 100))

HEADERS = {"User-Agent": "maple-detective/1.0 (fan site asset fetch)"}

# 正式版佔格寫錯、要蓋掉的：{itemId: (islot, vslot)}。烤進 v1/<id>.json 的 info 與補充清單。
# 網球上衣（男／女）正式版標 MaPn（上衣＋褲子），但圖只畫到腰，照抄的話一起賣的網球短褲／
# 短裙穿上去會整件不見（2026-12-20 試穿確認）。跟 10/30 修的 92 件上衣同一個坑：遊戲裡上衣
# 不會因為這個欄位把褲子藏起來（玩家在商城實測過），見 CLAUDE.md「佔格資料」。
# 只能直接改烤好的檔案，是因為這幾件是新烤的、還沒上 CDN；已經發布的要走 catalog 的 sl。
SLOT_FIX = {
    1042383: ("Ma", "Ma"),  # 網球上衣(男)
    1042384: ("Ma", "Ma"),  # 網球上衣(女)
}

EVENT_API = "https://maplestoryclassic-event.beanfun.com/api/EventAd/GetDetail?EventADID={}"

# 官方機率表的名稱 → 正式版 itemId：兩邊寫法不同、自動比對不到，2026-12-20 逐件查過的
NAME_ALIASES = {
    "亞當的雅特里耶禮服": 1053269,  # 正式版：亞當的雅特里耶秘書機器人禮服
    "夏娃的雅特里耶禮服": 1053270,  # 正式版：夏娃的雅特里耶秘書機器人禮服
    "情人套頭T恤": 1048000,  # 正式版：情人套頭T
    "超級除雪鏟": 1702571,  # 正式版：超級的除雪鏟
    "月妙面具": 1005056,  # 正式版：影展月妙面具（正式版裡唯一叫「月妙面具」的帽子）
}


def folder_for(iid):
    """itemId → Character 子資料夾（同 MapleSalon2 src/utils/itemFolder.ts）。"""
    part = iid // 10000
    if part in (0, 1):
        return ""  # body/head
    if part in (2, 5):
        return "Face/"
    if part in (3, 4, 6, 7):
        return "Hair/"
    fixed = {100: "Cap/", 104: "Coat/", 105: "Longcoat/", 106: "Pants/", 107: "Shoes/",
             108: "Glove/", 109: "Shield/", 110: "Cape/", 111: "Ring/", 120: "Totem/"}
    if part in fixed:
        return fixed[part]
    if part in (101, 102, 103) or 112 <= part <= 119:
        return "Accessory/"
    if 121 <= part <= 170:
        return "Weapon/"
    return ""


def get_json(api, path):
    url = f"{api}/node/json/{path}?force_parse=true&simple=true"
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=40) as r:
        return json.load(r)


def get_image_bytes(api, path):
    url = f"{api}/node/image/{path}?force_parse=true"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=40) as r:
            return r.read()
    except Exception:
        return None


def get_image_b64(api, path, cache):
    if path not in cache:
        raw = get_image_bytes(api, path)
        cache[path] = base64.b64encode(raw).decode("ascii") if raw else None
    return cache[path]


def get_icon_png(api, base):
    """正式版的 info/icon（webp）轉 png；臉／髮沒有 icon，回 None 讓 save_baked 自己拼。"""
    raw = get_image_bytes(api, f"{base}/info/icon")
    if not raw:
        return None
    try:
        image = Image.open(io.BytesIO(raw)).convert("RGBA")
    except Exception:
        return None
    buf = io.BytesIO()
    image.save(buf, "PNG")
    return buf.getvalue()


def is_part(v):
    """frame 底下的子節點是不是「部件」（有 origin 或 _outlink），而不是 delay/a0 這種屬性。"""
    return isinstance(v, dict) and ("origin" in v or "_outlink" in v)


def frames_of(action_node):
    """動作節點 → [(frame_key, effects_dict), ...]。

    兩種版面：數字鍵＝多影格（stand1/0,1,2）；非數字＝單影格（default 直接掛部件）。
    """
    keys = list(action_node.keys())
    if keys and all(k.isdigit() for k in keys):
        return [(k, action_node[k]) for k in sorted(keys, key=int)]
    return [(None, action_node)]  # 整個節點就是一格


def build_book(api, path, node, cache):
    """一個動作節點 → {"frames": [...]}；一張圖都沒有就回 None。path 是這個動作在 wz 裡的路徑。"""
    frames = []
    for fkey, frame in frames_of(node):
        effects = {}
        for part_name, part in (frame or {}).items():
            if not is_part(part):
                continue
            sub = f"{path}/{fkey}/{part_name}" if fkey is not None else f"{path}/{part_name}"
            img = get_image_b64(api, sub, cache)
            if not img:
                continue
            origin = part.get("origin") or {}
            amap = part.get("map") if isinstance(part.get("map"), dict) else None
            effects[part_name] = {
                "image": img,
                "origin": {"x": origin.get("x", 0), "y": origin.get("y", 0)},
                "mapOffset": amap,  # bake 會轉成 {anchor:[x,y]}；None 與 {} 行為不同，照留
                "position": part.get("z"),
            }
        frames.append({"effects": effects})
    return {"frames": frames} if any(f["effects"] for f in frames) else None


def build_data(api, iid, folder, keep, cache):
    """組成 maplestory.io 單件 JSON 的形狀給 ffa.bake 吃。回傳 (data, info, base)。"""
    base = f"Character/{folder}{iid:08d}.img"
    tree = get_json(api, base)
    frame_books, per_type = {}, {}
    weapon_types = [k for k in tree if k != "info" and k.isdigit()]
    if weapon_types:
        # 點裝武器：每種武器類型一份動作。順序同 ffa.pick_books（30 優先），每個動作只抓挑中的那一型
        order = sorted(weapon_types, key=lambda k: (k != "30", int(k)))
        for action in keep:
            for wt in order:
                node = (tree.get(wt) or {}).get(action)
                if not isinstance(node, dict):
                    continue
                book = build_book(api, f"{base}/{wt}/{action}", node, cache)
                if book:
                    per_type.setdefault(wt, {})[action] = book
                    break
    else:
        for action in keep:
            node = tree.get(action)
            if isinstance(node, dict):
                book = build_book(api, f"{base}/{action}", node, cache)
                if book:
                    frame_books[action] = book
    info_node = tree.get("info") or {}
    info = {"islot": info_node.get("islot"), "vslot": info_node.get("vslot"),
            "cash": info_node.get("cash", 1)}
    return {"frameBooks": frame_books, "frameBooksPerWeaponType": per_type}, info, base


def load_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def merchant_outfits(known):
    """神秘商人機率表（全部期數）裡分類是服裝、試衣間目錄還沒有的道具 → {id: 官方名稱}。

    戒指不收（試衣間不畫戒指，見 build-fashion-data.py 的 EXCLUDE_SLOTS）。
    """
    merchant = load_json(MERCHANT_PATH, {"pools": []})
    picked = {}
    for pool in merchant["pools"]:
        for prize in pool["prizes"]:
            iid = prize.get("itemId")
            if prize.get("category") != "outfit" or not iid or str(iid) in known:
                continue
            slot = eci.SLOTS.get(folder_for(iid).rstrip("/"))
            if slot and slot not in ("ring",):
                picked.setdefault(iid, prize["name"])
    return picked


def merchant_coupons():
    """神秘商人賣的髮型券／整形券 → [(髮型或臉型名稱, None)]，給 resolve_event_names() 用。

    只認「○○髮型券」「○○整形券」這種指定單一造型的券；沒有名字的（「髮型券」）不知道是哪款，不算。
    """
    merchant = load_json(MERCHANT_PATH, {"pools": []})
    entries = []
    for pool in merchant["pools"]:
        for prize in pool["prizes"]:
            coupon = re.fullmatch(r"(.+)(髮型|整形)券", norm_name(prize["name"]))
            if coupon:
                style, kind = coupon.groups()
                entries.append((f"黑色{style}髮型" if kind == "髮型" else f"{style}臉型", None))
    return entries


def regular_names(api):
    """正式版 /string/equip → {id: 名稱}（手動指定 id、又不是神秘商人商品時才用）。"""
    with urllib.request.urlopen(urllib.request.Request(api + "/string/equip", headers=HEADERS), timeout=60) as r:
        rows = json.load(r)
    names = {}
    for row in rows:
        try:
            names[int(row[1])] = row[2]
        except (ValueError, TypeError, IndexError):
            pass
    return names


def norm_name(s):
    # NFKC：正式版字串表混了 CJK 相容字（「黑色流浪少年造型」的「流」是 U+F9CA），不正規化就比對不到
    s = unicodedata.normalize("NFKC", str(s))
    return re.sub(r"\s", "", s).replace("（", "(").replace("）", ")")


# 髮型顏色＝編號個位數。名稱照試衣間既有的寫法拼，不用正式版的（它有「粽色」「褐色」這種寫法不一的）
HAIR_COLORS = ["黑色", "紅色", "橘色", "黃色", "綠色", "藍色", "紫色", "棕色"]


def event_names(event_id):
    """官方機率頁 → [(名稱, 區段)]。區段是皇家美容院的「男」「女」，其他頁是 None。"""
    req = urllib.request.Request(EVENT_API.format(event_id), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    out, section = [], None
    for topic in (payload.get("data") or {}).get("topics") or []:
        for raw in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", topic.get("topicContent") or "", re.S):
            cell = norm_name(html.unescape(re.sub(r"<[^>]+>", "", raw)))
            gender = re.fullmatch(r"(皇家\S*)?\((男|女)\)", cell)
            if gender:
                section = gender.group(2)
                continue
            if (not cell or cell.endswith("%") or cell.startswith("*") or re.fullmatch(r"[SABC]", cell)
                    or cell in ("等級", "道具名稱", "名稱", "機率", "裝備等級", "彗星碎片數量")
                    or re.search(r"\d{4}/\d", cell) or cell.isdigit()):
                continue
            out.append((cell, section))
    return out


def resolve_event_names(entries, reg, known):
    """[(官方名稱, 區段)] → ({itemId: 名稱}, [對不到的名稱])。規則見模組 docstring。

    known＝試衣間目錄已有的 id（字串）。同名的任何一組已經在目錄裡就整個跳過：經典版收的
    不一定是最小那組（很搶眼臉型收 21031 不收 20033），照規則再挑會多補一組經典版沒有的。
    """
    byname = {}
    for iid, name in reg.items():
        byname.setdefault(norm_name(name), []).append(iid)
    hair_base = lambda n: re.sub(r"(造型|髮型)$", "", n)  # noqa: E731
    by_hair_base = {}
    for iid, name in reg.items():
        if iid < 100000 and iid // 10000 in (3, 4, 6, 7):
            by_hair_base.setdefault(hair_base(norm_name(name)), []).append(iid)
    sections = {}
    for name, sec in entries:
        sections.setdefault(name, set()).add(sec)

    def is_equip(i):
        slot = eci.SLOTS.get(folder_for(i).rstrip("/"))
        return 1000000 <= i < 1800000 and slot not in (None, "ring")

    picked, unresolved = {}, []
    for name in sections:
        if name in NAME_ALIASES:
            picked[NAME_ALIASES[name]] = name
            continue
        cands = byname.get(name, [])
        equips = [i for i in cands if is_equip(i)]
        if not cands:
            # 戒指之類不是時裝的，正式版有但不收，不算對不到
            stripped = re.sub(r"\((男|女)\)$", "", name)
            if stripped != name:
                want = 0 if name.endswith("(男)") else 1
                pool = [i for i in byname.get(stripped, []) if is_equip(i)]
                pool = [i for i in pool if eci.guess_gender(i) == want] or pool
                if pool:
                    if str(min(pool)) not in known:
                        picked[min(pool)] = name
                    continue
            if name.startswith("黑色"):
                cands = by_hair_base.get(hair_base(name), [])
        if any(str(i) in known for i in cands):
            continue  # 試衣間已經有這款（哪一組都算）
        if any(1000000 <= i < 1200000 and i // 10000 == 111 for i in cands) and not equips:
            continue  # 戒指，試衣間不收
        hairs = [i for i in cands if i < 100000 and i // 10000 in (3, 4, 6, 7)]
        faces = [i for i in cands if 20000 <= i < 30000]
        if equips:
            picked[min(equips)] = name
        elif hairs:
            family = min(i // 10 * 10 for i in hairs)
            style = name[2:] if name.startswith("黑色") else name
            for color in range(8):
                if family + color in reg:
                    picked[family + color] = HAIR_COLORS[color] + style
        elif faces:
            # 一組＝黑色那一號（百位數 0）本身也叫這個名字的；落單的同名臉（開朗臉型 22528）推回去
            # 的 22028 是別款臉（愚樣臉型），不能算
            families = sorted({i for i in faces if i // 100 % 10 == 0})
            take = 2 if {"男", "女"} <= sections[name] else 1
            for family in families[:take]:
                for color in range(8):
                    if family + color * 100 in reg:
                        picked[family + color * 100] = name  # 臉型每個顏色同名（試衣間既有的寫法）
        elif not cands:
            unresolved.append(name)
    return picked, unresolved


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*", type=int, help="要補的 itemId（省略＝預設那 10 件）")
    ap.add_argument("--api", default="http://127.0.0.1:14878", help="MapleSalon2 本機服務網址")
    ap.add_argument("--merchant", action="store_true", help="補神秘商人機率表裡、試衣間還沒有的衣服與髮型券／整形券的造型")
    ap.add_argument("--event", nargs="+", type=int, metavar="EVENT_AD_ID",
                    help="補官方機率頁裡、試衣間還沒有的時裝（閃亮彗星 18945、皇家美容院 18938）")
    ap.add_argument("--dry-run", action="store_true", help="只列出會補哪些，不烤也不寫檔")
    args = ap.parse_args()
    api = args.api.rstrip("/")

    # 先確認服務活著
    try:
        with urllib.request.urlopen(urllib.request.Request(api + "/", headers=HEADERS), timeout=10) as r:
            r.read()
    except Exception as e:
        sys.exit(f"連不上 MapleSalon2 本機服務 {api}（{e}）。請先打開 MapleSalon2、確認它讀的是正式版客戶端，"
                 "再用 docstring 裡的 PowerShell 找它的埠，用 --api 指定。")

    cash = load_json(CASH_PATH, {"items": {}})["items"]
    supplement = load_json(SUPPLEMENT_PATH, {"items": {}})
    supplement.setdefault("items", {})
    known = set(cash) | set(supplement["items"])
    given_names, reg_names = {}, None
    if args.merchant:
        found = merchant_outfits(known)
        print(f"神秘商人機率表裡、試衣間還沒有的衣服：{len(found)} 件")
        given_names.update(found)
        reg_names = regular_names(api)
        found, unresolved = resolve_event_names(merchant_coupons(), reg_names, known)
        print(f"神秘商人的髮型券／整形券、試衣間還沒有的：{len(found)} 件（每個顏色算一件）")
        if unresolved:
            print(f"  !! 正式版找不到、沒補的 {len(unresolved)} 個：{'、'.join(unresolved)}")
        given_names.update(found)
    if args.event:
        reg_names = reg_names or regular_names(api)
        entries = []
        for event_id in args.event:
            got = event_names(event_id)
            print(f"機率頁 {event_id}：{len(got)} 個名稱")
            entries += got
        found, unresolved = resolve_event_names(entries, reg_names, known)
        found = {i: n for i, n in found.items() if str(i) not in known}
        print(f"機率頁裡、試衣間還沒有的：{len(found)} 件（髮型／臉型每個顏色算一件）")
        if unresolved:
            print(f"  正式版找不到、沒補的 {len(unresolved)} 個：{'、'.join(unresolved)}")
        given_names.update(found)
    if args.merchant or args.event:
        ids = sorted(given_names)
        if args.dry_run:
            for iid in ids:
                print(f"  {iid}  {folder_for(iid):<10} {given_names[iid]}")
            return
        if not ids:
            return
    else:
        ids = args.ids or DEFAULT_ITEMS

    keep = ffa.keep_actions()
    os.makedirs(ffa.ITEM_DIR, exist_ok=True)
    os.makedirs(ffa.ICON_DIR, exist_ok=True)
    coverage = ffa.load(ffa.COVERAGE_PATH) if hasattr(ffa, "load") else json.load(open(ffa.COVERAGE_PATH, encoding="utf-8"))

    today = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
    ok, added, miss = 0, 0, []
    for iid in ids:
        folder = folder_for(iid)
        cache = {}
        try:
            data, info, base = build_data(api, iid, folder, keep, cache)
        except Exception as e:
            miss.append((iid, f"讀取失敗 {e}"))
            continue
        if not data["frameBooks"] and not data["frameBooksPerWeaponType"]:
            miss.append((iid, "正式版沒有這件（或動作都空）"))
            continue
        if iid in SLOT_FIX:
            info["islot"], info["vslot"] = SLOT_FIX[iid]
        elif folder == "Coat/" and "Pn" in (info.get("vslot") or ""):
            print(f"  !! 上衣 {iid} 正式版標 {info['vslot']}（會把褲子蓋掉）。試穿配一件褲子看看，"
                  "圖只畫到腰的話加進 SLOT_FIX 重跑")
        entry = ffa.save_baked(iid, data, keep, info, get_icon_png(api, base))
        coverage["items"][str(iid)] = {"state": "ok", "src": "TWMS/local",
                                       "bytes": entry["bytes"], "score": 1.0}
        acts = len(data["frameBooks"]) or len({a for b in data["frameBooksPerWeaponType"].values() for a in b})
        ok += 1
        print(f"OK  {iid}  {folder:<10} 動作 {acts:<2} info={info}  -> v1/{iid}.json")

        # 經典版客戶端的目錄沒有這件 → 登記進補充清單，build-fashion-data.py 才會列進試衣間
        if str(iid) not in cash:
            slot = eci.SLOTS.get(folder.rstrip("/"))
            if not slot:
                miss.append((iid, f"資料夾 {folder} 不是試衣間的部位，沒登記進目錄"))
                continue
            # 已登記過的沿用原本的名字（第一次多半是 --merchant 帶進來的官方寫法）
            name = given_names.get(iid) or (supplement["items"].get(str(iid)) or {}).get("name")
            if not name:
                if reg_names is None:
                    reg_names = regular_names(api)
                name = reg_names.get(iid) or f"#{iid}"
            row = {"slot": slot, "islot": info["islot"], "vslot": info["vslot"],
                   "gender": eci.guess_gender(iid), "name": name,
                   "src": "正式版客戶端（MapleSalon2）", "added": today}
            if str(iid) not in supplement["items"]:
                added += 1
            supplement["items"][str(iid)] = row

    with open(ffa.COVERAGE_PATH, "w", encoding="utf-8") as f:
        json.dump(coverage, f, ensure_ascii=False, indent=1)
    if supplement["items"]:
        supplement["_comment"] = (
            "經典版客戶端加密後抽不到的新點裝（cash-items.json 沒有的），由 "
            "tools/fetch-fashion-from-regular.py 從正式版客戶端登記；build-fashion-data.py 會併進目錄，"
            "同 id 以 cash-items.json 為準。name 是經典版官方寫法（神秘商人／閃亮彗星／皇家美容院的機率表）"
        )
        supplement["items"] = dict(sorted(supplement["items"].items(), key=lambda kv: int(kv[0])))
        with open(SUPPLEMENT_PATH, "w", encoding="utf-8") as f:
            json.dump(supplement, f, ensure_ascii=False, indent=1)

    print(f"\n補好 {ok} 件（新登記進目錄 {added} 件）；coverage 已更新。缺 {len(miss)}：")
    for iid, why in miss:
        print(f"  {iid}: {why}")
    print("接著跑：python tools/build-fashion-data.py，再跑 python tools/build-merchant-data.py")


if __name__ == "__main__":
    main()
