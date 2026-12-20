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
`guess_gender()`（同一份規則）。**名稱以經典版官方寫法為準**：`--merchant` 用神秘商人機率表上的
名字，手動指定的 id 才退回正式版字串表。

用法（**要先把 MapleSalon2 打開、而且它設定讀的是正式版客戶端**）：
    python tools/fetch-fashion-from-regular.py --merchant  # 神秘商人機率表裡、試衣間還沒有的衣服（每期跑一次）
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
import importlib.util
import io
import json
import os
import sys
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*", type=int, help="要補的 itemId（省略＝預設那 10 件）")
    ap.add_argument("--api", default="http://127.0.0.1:14878", help="MapleSalon2 本機服務網址")
    ap.add_argument("--merchant", action="store_true", help="補神秘商人機率表裡、試衣間還沒有的衣服")
    args = ap.parse_args()
    api = args.api.rstrip("/")

    cash = load_json(CASH_PATH, {"items": {}})["items"]
    supplement = load_json(SUPPLEMENT_PATH, {"items": {}})
    supplement.setdefault("items", {})
    known = set(cash) | set(supplement["items"])
    given_names = {}
    if args.merchant:
        given_names = merchant_outfits(known)
        ids = sorted(given_names)
        print(f"神秘商人機率表裡、試衣間還沒有的衣服：{len(ids)} 件")
        if not ids:
            return
    else:
        ids = args.ids or DEFAULT_ITEMS

    # 先確認服務活著
    try:
        with urllib.request.urlopen(urllib.request.Request(api + "/", headers=HEADERS), timeout=10) as r:
            r.read()
    except Exception as e:
        sys.exit(f"連不上 MapleSalon2 本機服務 {api}（{e}）。請先打開 MapleSalon2、確認它讀的是正式版客戶端，"
                 "再用 docstring 裡的 PowerShell 找它的埠，用 --api 指定。")

    keep = ffa.keep_actions()
    os.makedirs(ffa.ITEM_DIR, exist_ok=True)
    os.makedirs(ffa.ICON_DIR, exist_ok=True)
    coverage = ffa.load(ffa.COVERAGE_PATH) if hasattr(ffa, "load") else json.load(open(ffa.COVERAGE_PATH, encoding="utf-8"))

    reg_names = None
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
            "同 id 以 cash-items.json 為準。name 是經典版官方寫法（神秘商人機率表）"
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
