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

用法（**要先把 MapleSalon2 打開、而且它設定讀的是正式版客戶端**）：
    python tools/fetch-fashion-from-regular.py            # 補預設那批（maplestory.io 都沒有的 10 件）
    python tools/fetch-fashion-from-regular.py 1002822 26090
    python tools/fetch-fashion-from-regular.py --api http://127.0.0.1:14878
之後要跑 `python tools/build-fashion-data.py` 把 preview 狀態併進 catalog。

找 MapleSalon2 的埠（動態）：PowerShell
    Get-NetTCPConnection -State Listen | ? {(Get-Process -Id $_.OwningProcess).Name -eq 'maplesalon2'}
"""

import argparse
import base64
import importlib.util
import json
import os
import sys
import urllib.request

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(PROJECT, "tools")

# 載入 fetch-fashion-assets.py（檔名有連字號，用 importlib），沿用它的烤圖與輸出
_spec = importlib.util.spec_from_file_location("ffa", os.path.join(TOOLS, "fetch-fashion-assets.py"))
ffa = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ffa)

# maplestory.io 都查無、長期畫不出來的經典版時裝（CLAUDE.md 記的那 10 件）
DEFAULT_ITEMS = [1002822, 26090] + list(range(57068, 57769, 100))

HEADERS = {"User-Agent": "maple-detective/1.0 (fan site asset fetch)"}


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


def get_image_b64(api, path, cache):
    if path in cache:
        return cache[path]
    url = f"{api}/node/image/{path}?force_parse=true"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=40) as r:
            cache[path] = base64.b64encode(r.read()).decode("ascii")
    except Exception:
        cache[path] = None
    return cache[path]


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


def build_data(api, iid, folder, keep, cache):
    """組成 maplestory.io 單件 JSON 的形狀給 ffa.bake 吃。"""
    base = f"Character/{folder}{iid:08d}.img"
    tree = get_json(api, base)
    frame_books = {}
    for action in keep:
        node = tree.get(action)
        if not isinstance(node, dict):
            continue
        frames = []
        for fkey, frame in frames_of(node):
            effects = {}
            for part_name, part in (frame or {}).items():
                if not is_part(part):
                    continue
                sub = f"{action}/{fkey}/{part_name}" if fkey is not None else f"{action}/{part_name}"
                img = get_image_b64(api, f"{base}/{sub}", cache)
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
            frames.append({"effects": effects} if effects else {"effects": {}})
        if any(f["effects"] for f in frames):
            frame_books[action] = {"frames": frames}
    info_node = tree.get("info") or {}
    info = {"islot": info_node.get("islot"), "vslot": info_node.get("vslot"),
            "cash": info_node.get("cash", 1)}
    return {"frameBooks": frame_books, "frameBooksPerWeaponType": {}}, info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*", type=int, help="要補的 itemId（省略＝預設那 10 件）")
    ap.add_argument("--api", default="http://127.0.0.1:14878", help="MapleSalon2 本機服務網址")
    args = ap.parse_args()
    ids = args.ids or DEFAULT_ITEMS
    api = args.api.rstrip("/")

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

    ok, miss = 0, []
    for iid in ids:
        folder = folder_for(iid)
        cache = {}
        try:
            data, info = build_data(api, iid, folder, keep, cache)
        except Exception as e:
            miss.append((iid, f"讀取失敗 {e}"))
            continue
        if not data["frameBooks"]:
            miss.append((iid, "正式版沒有這件（或動作都空）"))
            continue
        entry = ffa.save_baked(iid, data, keep, info, None)
        coverage["items"][str(iid)] = {"state": "ok", "src": "TWMS/local",
                                       "bytes": entry["bytes"], "score": 1.0}
        acts = len(data["frameBooks"])
        ok += 1
        print(f"OK  {iid}  {folder:<10} 動作 {acts:<2} info={info}  -> v1/{iid}.json")

    with open(ffa.COVERAGE_PATH, "w", encoding="utf-8") as f:
        json.dump(coverage, f, ensure_ascii=False, indent=1)

    print(f"\n補好 {ok} 件；coverage 已更新。缺 {len(miss)}：")
    for iid, why in miss:
        print(f"  {iid}: {why}")
    print("接著跑：python tools/build-fashion-data.py")


if __name__ == "__main__":
    main()
