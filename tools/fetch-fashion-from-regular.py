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

**經典版有沒有這件，以明文目錄為準**（2026-12-21）：`reference-data/client-catalog/` 是
`snapshot-catalog.py` 從經典版目錄檔存的檔名清單，檔名就是道具編號。名稱比對只在「目錄裡有的編號」
裡面挑，同名好幾組時才不會挑到經典版沒有的那組——12/20 沒核對，高傲精靈臉型補成 20049（經典版是
21047）、月妙面具補成 1005056（經典版沒有這個編號），已換掉／拿掉。

  - `--catalog`：把目錄裡有、試衣間還沒有的點裝**一次補齊**（12/21 補了 1,584 件）。目錄只有編號，
    名稱用正式版的；拿加密前就知道名字的 8,340 件對過，約 98% 一致。同時輸出
    `client-catalog/identified-<版本>.csv`（每個新編號是什麼、查不到的也列出來）。
    收錄規則跟以前一樣只收點裝（正式版 info.cash=1），不收戒指與勳章。
  - 本體是空圖、外觀在道具特效層（Effect/ItemEff）的披風與帽子，一併從正式版烤到 fx-v1/。

用法（**要先把 MapleSalon2 打開、按「載入」，而且它讀的是正式版客戶端**）：
    python tools/snapshot-catalog.py                       # 遊戲更新後先跑，目錄才是最新的
    python tools/fetch-fashion-from-regular.py --catalog   # 目錄裡的新編號全部補齊（約幾分鐘，中斷重跑會接著補）
    python tools/fetch-fashion-from-regular.py --merchant  # 神秘商人機率表裡、試衣間還沒有的衣服、髮型、臉型（每期跑一次）
    python tools/fetch-fashion-from-regular.py --event 18945 18938  # 閃亮彗星＋皇家美容院（每期跑一次）
    python tools/fetch-fashion-from-regular.py --event 18945 --dry-run  # 只列出會補哪些，不烤
    python tools/fetch-fashion-from-regular.py             # 補預設那批（maplestory.io 都沒有的 10 件）
    python tools/fetch-fashion-from-regular.py 1002822 26090
    python tools/fetch-fashion-from-regular.py --api http://127.0.0.1:14878
之後要跑 `python tools/build-fashion-data.py` 把 preview 狀態併進 catalog，
再跑 `python tools/build-merchant-data.py`（神秘商人改用時裝縮圖）。

**限制**：正式版的圖不一定是經典版的畫法（經典版有些用的是大改版以前的舊圖，見 CLAUDE.md
「時裝與特效」），經典版加密後沒辦法比指紋驗證，看起來不對要人工確認。

找 MapleSalon2 的埠（動態）：PowerShell
    Get-NetTCPConnection -State Listen | ? {(Get-Process -Id $_.OwningProcess).Name -eq 'maplesalon2'}
"""

import argparse
import base64
import csv
import glob
import html
import http.client
import importlib.util
import io
import json
import os
import re
import sys
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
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
# 特效層的動作整理與輸出格式跟 fetch-item-effects.py 共用
fie = _load_tool("fie", "fetch-item-effects.py")

CATALOG_DIR = os.path.join(REF, "client-catalog")
WORKERS = 8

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
    1042187: ("Ma", "Ma"),  # 粉紅針織上衣（2026-12-21，圖一樣只到腰）
}

EVENT_API = "https://maplestoryclassic-event.beanfun.com/api/EventAd/GetDetail?EventADID={}"

# 官方機率表的名稱 → 正式版 itemId：兩邊寫法不同、自動比對不到，2026-12-20 逐件查過的
NAME_ALIASES = {
    "亞當的雅特里耶禮服": 1053269,  # 正式版：亞當的雅特里耶秘書機器人禮服
    "夏娃的雅特里耶禮服": 1053270,  # 正式版：夏娃的雅特里耶秘書機器人禮服
    "情人套頭T恤": 1048000,  # 正式版：情人套頭T
    "超級除雪鏟": 1702571,  # 正式版：超級的除雪鏟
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


_local = threading.local()


def api_get(api, path):
    """向 MapleSalon2 要一個節點；404 回 None，其他錯誤重試後丟出去（不能默默少一張圖）。

    每條執行緒重用同一條連線：整批補的時候有十幾萬個請求，每次都開新連線會把 Windows 的埠用光。
    """
    host = urllib.parse.urlsplit(api).netloc
    for attempt in range(3):
        conn = getattr(_local, "conn", None)
        if conn is None:
            conn = _local.conn = http.client.HTTPConnection(host, timeout=40)
        try:
            conn.request("GET", urllib.parse.quote(path, safe="/?=&"), headers=HEADERS)
            res = conn.getresponse()
            body = res.read()
        except (OSError, http.client.HTTPException):
            conn.close()
            _local.conn = None
            if attempt == 2:
                raise
            time.sleep(0.5)
            continue
        if res.status == 200:
            return body
        if res.status == 404:
            return None
        raise RuntimeError(f"{path} 回 {res.status}：{body[:80]!r}")


def get_json(api, path):
    body = api_get(api, f"/node/json/{path}?force_parse=true&simple=true")
    if body is None:
        raise LookupError(f"正式版沒有 {path}")
    return json.loads(body)


def get_image_bytes(api, path):
    return api_get(api, f"/node/image/{path}?force_parse=true")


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
            # 很多格共用同一張圖（_outlink 指到同一處），直接照連結要，同一張只抓一次
            sub = part.get("_outlink") or (
                f"{path}/{fkey}/{part_name}" if fkey is not None else f"{path}/{part_name}")
            img = get_image_b64(api, sub, cache)
            if not img:
                continue
            origin = part.get("origin") or {}
            amap = part.get("map") if isinstance(part.get("map"), dict) else None
            # 少數道具（將軍帽、鐵臂…）把 z 誤放在 map 裡面，錨點只收座標、z 拿出來用
            z = part.get("z") or (amap or {}).get("z")
            if amap is not None:
                amap = {k: v for k, v in amap.items() if isinstance(v, dict)}
            effects[part_name] = {
                "image": img,
                "origin": {"x": origin.get("x", 0), "y": origin.get("y", 0)},
                "mapOffset": amap,  # bake 會轉成 {anchor:[x,y]}；None 與 {} 行為不同，照留
                "position": z,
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


def client_catalog():
    """最新一份經典版目錄快照 → (檔名, {資料夾: [itemId]})。只收 Character 底下、檔名是編號的。"""
    files = glob.glob(os.path.join(CATALOG_DIR, "*.json"))
    if not files:
        sys.exit("沒有目錄快照，先跑 python tools/snapshot-catalog.py")
    snaps = [(load_json(p, {}), os.path.basename(p)[:-5]) for p in files]
    snap, name = max(snaps, key=lambda s: s[0]["meta"]["modified"])
    return name, {g.removeprefix("Character/"): [int(x) for x in ids if x.isdigit()]
                  for g, ids in snap["groups"].items() if g.startswith("Character/")}


def regular_names(api):
    """正式版 /string/equip → {id: 名稱}。"""
    rows = json.loads(api_get(api, "/string/equip"))
    names = {}
    for row in rows:
        try:
            names[int(row[1])] = row[2]
        except (ValueError, TypeError, IndexError):
            pass
    return names


def readable(name):
    """正式版的名字能不能直接給玩家看：沒翻譯的（"null"、韓文）不行。"""
    return bool(name) and name != "null" and not re.search("[\uac00-\ud7a3]", name)


def tidy_name(iid, reg):
    """髮型的顏色照試衣間既有的寫法（正式版有「褐色」「粽色」、紅色那件甚至沒寫顏色）。"""
    name = reg.get(iid)
    base = reg.get(iid // 10 * 10) or ""
    if iid // 10000 in (3, 4, 6, 7) and iid % 10 < 8 and base.startswith("黑色"):
        return HAIR_COLORS[iid % 10] + base[2:]
    return name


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


def _blank_png():
    buf = io.BytesIO()
    Image.new("RGBA", (1, 1)).save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


BLANK_PNG = _blank_png()


def simple_to_client(node):
    """正式版 JSON 節點 → fetch-item-effects.client_plan() 吃的形狀（圖標 _canvas、連結包成 Link）。"""
    if isinstance(node, str):
        return fie.Link(node) if node.startswith("../") else node
    if not isinstance(node, dict):
        return node
    if "width" in node and "height" in node:
        origin = node.get("origin") or {}
        return {"_canvas": True, "origin": [origin.get("x", 0), origin.get("y", 0)], "delay": node.get("delay"),
                **({"$outlink": node["_outlink"]} if node.get("_outlink") else {})}
    return {k: simple_to_client(v) for k, v in node.items()}


def bake_effect(api, iid, node, keep):
    """道具特效層（ItemEff）烤成 fx-v1/<id>.json；沒有可畫的就回 None。"""
    if not isinstance(node, dict) or "effect" not in node:
        return None  # 情侶特效那類
    books, act, canvases = fie.client_plan({str(iid): simple_to_client(node)}, iid, keep)
    if not books:
        return None
    pixels = {}
    for source in {c["_pixels"] for c in canvases.values()}:
        raw = get_image_bytes(api, source[1:] if source.startswith("/") else f"{fie.IMG}/{source}")
        if not raw:
            raise LookupError(f"特效層少一張圖 {source}")
        pixels[source] = raw
    raw = json.dumps(fie.bake(books, act, canvases, pixels), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with open(os.path.join(fie.OUT_DIR, f"{iid}.json"), "wb") as f:
        f.write(raw)
    return {"state": "ok", "src": "TWMS/local", "bytes": len(raw), "books": len(books), "frames": len(canvases)}


def process(api, iid, keep, effects):
    """烤一件。回傳 {"info", "entry"（coverage）, "fx"（特效層 coverage 或 None）}；失敗丟例外。"""
    folder = folder_for(iid)
    data, info, base = build_data(api, iid, folder, keep, {})
    if iid in SLOT_FIX:
        info["islot"], info["vslot"] = SLOT_FIX[iid]
    elif folder == "Coat/" and "Pn" in (info.get("vslot") or ""):
        print(f"  !! 上衣 {iid} 正式版標 {info['vslot']}（會把褲子蓋掉）。試穿配一件褲子看看，"
              "圖只畫到腰的話加進 SLOT_FIX 重跑")
    fx = bake_effect(api, iid, effects.get(str(iid)), keep)
    drawn = bool(data["frameBooks"] or data["frameBooksPerWeaponType"])
    if not drawn and not fx:
        raise LookupError("頁面選得到的動作都沒有圖")
    if not drawn:
        # 本體是空圖、外觀全在特效層（鳳凰假髮）：墊一張 1×1 空圖，跟森林護者帽子同一種格式。
        # 不能標 transparent——前端會當成「穿上不會顯示」，連特效層都不抓
        data["frameBooks"]["default"] = {"frames": [{"effects": {"default": {
            "image": BLANK_PNG, "origin": {"x": 0, "y": 0}, "mapOffset": {"brow": {"x": 0, "y": 0}},
            "position": eci.SLOTS[folder.rstrip("/")]}}}]}
    baked = ffa.save_baked(iid, data, keep, info, get_icon_png(api, base))
    entry = {"state": "ok", "src": "TWMS/local", "bytes": baked["bytes"], "score": 1.0}
    return {"info": info, "entry": entry, "fx": fx}


def catalog_items(api, cash, supplement, reg):
    """目錄裡有、試衣間還沒有的點裝 → {id: 名稱}，並寫出 identified-<版本>.csv。"""
    version, folders = client_catalog()
    old = {i: (n.get("name") or "").strip() for i, n in
           load_json(os.path.join(REF, "name-tables", "Item.json"), {}).items() if isinstance(n, dict)}
    before = set(cash) | set(load_json(os.path.join(REF, "equip-info.json"), {"equips": {}})["equips"])
    rows, picked = [], {}
    todo = [(f, i) for f, ids in folders.items() for i in sorted(ids) if str(i) not in before]

    def cash_of(job):
        folder, iid = job
        try:
            tree = get_json(api, f"Character/{folder}/{iid:08d}.img")
        except LookupError:
            return "none"
        return (tree.get("info") or {}).get("cash") if set(tree) - {"info"} else "empty"

    with ThreadPoolExecutor(WORKERS) as pool:
        flags = list(pool.map(cash_of, todo))
    for (folder, iid), flag in zip(todo, flags):
        done = supplement.get(str(iid))
        name = old.get(str(iid)) or (done or {}).get("name") or tidy_name(iid, reg) or ""
        wearable = eci.SLOTS.get(folder) not in (None, "ring") and not 1120000 <= iid < 1200000
        if done:
            state = "已在試衣間"
        elif not wearable:
            state = "不是試衣間的部位"
        elif flag == "none":
            state = "正式版沒有這件"
        elif flag == "empty":
            state = "正式版沒有圖"
        elif not readable(name):
            state = "正式版沒有中文名"
        elif str(flag) != "1":
            state = "不是點裝"
        else:
            state = "補進試衣間"
            picked[iid] = name
        rows.append([iid, folder, name if readable(name) else "", state])
    out = os.path.join(CATALOG_DIR, f"identified-{version}.csv")
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([["編號", "資料夾", "名稱", "狀態"], *rows])
    tally = {}
    for row in rows:
        tally[row[3]] = tally.get(row[3], 0) + 1
    print(f"目錄 {version} 裡加密前沒看過的編號 {len(rows)} 個：{tally}\n→ {out}")
    return picked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*", type=int, help="要補的 itemId（省略＝預設那 10 件）")
    ap.add_argument("--api", default="http://127.0.0.1:14878", help="MapleSalon2 本機服務網址")
    ap.add_argument("--catalog", action="store_true", help="經典版目錄裡有、試衣間還沒有的點裝全部補齊")
    ap.add_argument("--merchant", action="store_true", help="補神秘商人機率表裡、試衣間還沒有的衣服與髮型券／整形券的造型")
    ap.add_argument("--event", nargs="+", type=int, metavar="EVENT_AD_ID",
                    help="補官方機率頁裡、試衣間還沒有的時裝（閃亮彗星 18945、皇家美容院 18938）")
    ap.add_argument("--dry-run", action="store_true", help="只列出會補哪些，不烤")
    args = ap.parse_args()
    api = args.api.rstrip("/")

    # 先確認服務活著、而且客戶端已經載入
    try:
        reg_names = regular_names(api)
    except Exception as e:
        sys.exit(f"MapleSalon2 本機服務 {api} 還不能用（{e}）。請打開 MapleSalon2、選正式版的 Base.wz 按「載入」，"
                 "再用 docstring 裡的 PowerShell 找它的埠，用 --api 指定。")
    # 比名稱時只看經典版目錄裡真的有的編號（見 docstring）
    in_client = {i for ids in client_catalog()[1].values() for i in ids}
    reg_in_client = {i: n for i, n in reg_names.items() if i in in_client}

    cash = load_json(CASH_PATH, {"items": {}})["items"]
    supplement = load_json(SUPPLEMENT_PATH, {"items": {}})
    supplement.setdefault("items", {})
    known = set(cash) | set(supplement["items"])
    given_names = {}
    if args.merchant:
        found = merchant_outfits(known)
        absent = {i: n for i, n in found.items() if i not in in_client}
        if absent:
            print(f"  !! 編號不在經典版目錄裡、不補（merchant-id-overrides.json 可能認錯）：{absent}")
        found = {i: n for i, n in found.items() if i in in_client}
        print(f"神秘商人機率表裡、試衣間還沒有的衣服：{len(found)} 件")
        given_names.update(found)
        found, unresolved = resolve_event_names(merchant_coupons(), reg_in_client, known)
        print(f"神秘商人的髮型券／整形券、試衣間還沒有的：{len(found)} 件（每個顏色算一件）")
        if unresolved:
            print(f"  !! 正式版找不到、沒補的 {len(unresolved)} 個：{'、'.join(unresolved)}")
        given_names.update(found)
    if args.event:
        entries = []
        for event_id in args.event:
            got = event_names(event_id)
            print(f"機率頁 {event_id}：{len(got)} 個名稱")
            entries += got
        found, unresolved = resolve_event_names(entries, reg_in_client, known)
        found = {i: n for i, n in found.items() if str(i) not in known}
        print(f"機率頁裡、試衣間還沒有的：{len(found)} 件（髮型／臉型每個顏色算一件）")
        if unresolved:
            print(f"  正式版找不到、沒補的 {len(unresolved)} 個：{'、'.join(unresolved)}")
        given_names.update(found)
    if args.catalog:
        for iid, name in catalog_items(api, cash, supplement["items"], reg_names).items():
            given_names.setdefault(iid, name)  # 官方機率表的寫法優先
    if args.merchant or args.event or args.catalog:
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

    fx_coverage = load_json(fie.COVERAGE_PATH, {"meta": {}, "items": {}})
    os.makedirs(fie.OUT_DIR, exist_ok=True)
    effects = get_json(api, fie.IMG)
    today = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")

    def save():
        with open(ffa.COVERAGE_PATH, "w", encoding="utf-8") as f:
            json.dump(coverage, f, ensure_ascii=False, indent=1)
        fx_coverage["items"] = dict(sorted(fx_coverage["items"].items(), key=lambda kv: int(kv[0])))
        with open(fie.COVERAGE_PATH, "w", encoding="utf-8") as f:
            json.dump(fx_coverage, f, ensure_ascii=False, indent=1)
        if supplement["items"]:
            supplement["_comment"] = (
                "經典版客戶端加密後抽不到的新點裝（cash-items.json 沒有的），由 "
                "tools/fetch-fashion-from-regular.py 從正式版客戶端登記；build-fashion-data.py 會併進目錄，"
                "同 id 以 cash-items.json 為準。name 優先用經典版官方寫法（神秘商人／閃亮彗星／皇家美容院的機率表），"
                "官方頁沒列的用正式版名稱"
            )
            supplement["items"] = dict(sorted(supplement["items"].items(), key=lambda kv: int(kv[0])))
            with open(SUPPLEMENT_PATH, "w", encoding="utf-8") as f:
                json.dump(supplement, f, ensure_ascii=False, indent=1)

    ok, added, with_fx, miss, started = 0, 0, 0, [], time.time()
    with ThreadPoolExecutor(WORKERS) as pool:
        futures = {pool.submit(process, api, iid, keep, effects): iid for iid in ids}
        for n, future in enumerate(as_completed(futures), 1):
            iid = futures[future]
            try:
                done = future.result()
            except Exception as e:  # noqa: BLE001  一件壞掉不要拖垮整批
                miss.append((iid, f"{type(e).__name__}: {e}"))
                continue
            ok += 1
            info, slot = done["info"], eci.SLOTS.get(folder_for(iid).rstrip("/"))
            coverage["items"][str(iid)] = done["entry"]
            if done["fx"]:
                fx_coverage["items"][str(iid)] = done["fx"]
                with_fx += 1
            # 經典版客戶端的目錄沒有這件 → 登記進補充清單，build-fashion-data.py 才會列進試衣間
            if str(iid) not in cash:
                # 已登記過的沿用原本的名字（第一次多半是 --merchant 帶進來的官方寫法）
                name = given_names.get(iid) or (supplement["items"].get(str(iid)) or {}).get("name")
                if str(iid) not in supplement["items"]:
                    added += 1
                supplement["items"][str(iid)] = {
                    "slot": slot, "islot": info["islot"], "vslot": info["vslot"],
                    "gender": eci.guess_gender(iid), "name": name or tidy_name(iid, reg_names) or f"#{iid}",
                    "src": "正式版客戶端（MapleSalon2）", "added": today}
            if n % 200 == 0 or n == len(ids):
                save()  # 中斷的話重跑會接著補
                print(f"[{n}/{len(ids)}] {time.time() - started:.0f} 秒", flush=True)
    save()

    print(f"\n補好 {ok} 件（新登記進目錄 {added} 件、有特效層 {with_fx} 件）；coverage 已更新。缺 {len(miss)}：")
    for iid, why in miss:
        print(f"  {iid}: {why}")
    print("接著跑：python tools/build-fashion-data.py，再跑 python tools/build-merchant-data.py")


if __name__ == "__main__":
    main()
