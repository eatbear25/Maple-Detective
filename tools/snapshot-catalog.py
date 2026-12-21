"""把客戶端「這版有哪些檔案」的清單存檔，並列出跟上一份差了什麼。

用法：python tools/snapshot-catalog.py          每次遊戲更新後跑一次
      python tools/snapshot-catalog.py --check  只印差異，不寫檔
輸出：reference-data/client-catalog/<版本>-<目錄檔日期>.json
    { "meta": {...}, "groups": { "Mob": ["0100100", ...], "Map/Map/Map1": [...] } }

2026-12-17（V003）起客戶端的 *.bundle 全部加密，但 Addressables 的目錄檔
json_catalog_*.bin 是明文，裡面有每個檔案的路徑（Assets/WzAssets/Json/Mob/0100100.wzjson）。
檔名就是遊戲 id，所以看得到**有哪些**怪／地圖／NPC／裝備，但看不到名稱與數值。
**有編號不代表已開放**：官方會提前把還沒開放的東西放進客戶端。

遊戲更新時目錄檔會被蓋掉，沒先存的話就比不出這次多了什麼。

## 目錄檔的字串怎麼存

- 字串：4 bytes 長度 ＋ 內容；別處用「內容起點的位址」參照它。
- 路徑拆成一段一段共用：每段是 {u32 字串位址, u32 下一段位址}，從檔名開始往回接
  資料夾，0xFFFFFFFF 結束。
- 位址的最高兩個 bit 是旗標要遮掉；這些結構**沒有對齊 4 bytes**，四種起點都要掃
  （只掃對齊的會漏掉六成）。
"""

import argparse
import glob
import json
import os
import re
import struct
import sys
from collections import defaultdict
from datetime import datetime

import numpy as np

CLIENT = r"C:\Program Files\Gamania\maplestory_classic\Maplestory_Classic_Data\StreamingAssets\aa\w"
OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "reference-data", "client-catalog")
PREFIX, EXT = "Assets/WzAssets/Json/", ".wzjson"
MASK, END = 0x3FFFFFFF, 0xFFFFFFFF


def read_paths(path):
    """還原目錄檔裡所有 .wzjson 的完整路徑；有檔名接不出路徑就直接報錯。"""
    with open(path, "rb") as f:
        b = f.read()
    n = len(b)

    def u32(o):
        return struct.unpack_from("<I", b, o)[0]

    def text(o):
        if not 4 <= o < n:
            return None
        size = u32(o - 4)
        if not 0 < size < 300 or o + size > n:
            return None
        s = b[o:o + size].decode("latin-1")
        return s if s.isascii() and s.isprintable() else None

    names = {}
    for m in re.finditer(re.escape(EXT).encode(), b):
        for size in range(len(EXT), 200):
            o = m.end() - size
            if o < 4:
                break
            if u32(o - 4) == size and (s := text(o)):
                names[o] = s
                break

    refs, want = defaultdict(list), np.array(sorted(names), dtype=np.uint32)
    for start in range(4):
        words = np.frombuffer(b, dtype="<u4", offset=start, count=(n - start) // 4) & MASK
        for i in np.nonzero(np.isin(words, want))[0]:
            refs[int(words[i])].append(int(i) * 4 + start)

    paths, lost = set(), []
    for o, name in names.items():
        found = False
        for ref in refs[o]:
            parts, nxt = [name], u32(ref + 4) if ref + 8 <= n else 0
            while nxt != END and len(parts) < 20:
                at = nxt & MASK
                s = text(u32(at) & MASK) if at + 8 <= n else None
                if s is None:
                    break
                parts.append(s)
                nxt = u32(at + 4)
            if nxt == END and len(parts) > 1:
                paths.add("/".join(reversed(parts)))
                found = True
        if not found:
            lost.append(name)
    if lost or not paths:
        sys.exit(f"目錄格式可能變了：{len(paths)} 條路徑、{len(lost)} 個檔名接不出來 {lost[:5]}")
    return paths


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只印差異，不寫檔")
    args = ap.parse_args()

    found = glob.glob(os.path.join(CLIENT, "json_catalog_*.bin"))
    if not found:
        sys.exit(f"找不到目錄檔：{CLIENT}\\json_catalog_*.bin")
    src = max(found, key=os.path.getmtime)
    version = re.search(r"json_catalog_(.+)\.bin$", src).group(1)
    modified = datetime.fromtimestamp(os.path.getmtime(src))
    with open(src[:-4] + ".hash", encoding="ascii") as f:
        digest = f.read().strip()

    groups = defaultdict(list)
    paths = read_paths(src)
    for p in sorted(paths):
        folder, _, name = p.removeprefix(PREFIX).removesuffix(EXT).rpartition("/")
        groups[folder].append(name)
    print(f"{os.path.basename(src)}（{modified:%Y-%m-%d}）：{len(paths)} 個檔案")

    old = None
    for p in sorted(glob.glob(os.path.join(OUT_DIR, "*.json")), key=os.path.getmtime):
        with open(p, encoding="utf-8") as f:
            old = (os.path.basename(p), json.load(f))
    if old and old[1]["meta"]["hash"] == digest:
        print(f"跟 {old[0]} 是同一版，沒有要存的")
        return
    if old:
        print(f"跟 {old[0]} 比：")
        before = old[1]["groups"]
        for g in sorted(set(groups) | set(before)):
            a, c = set(before.get(g, [])), set(groups.get(g, []))
            if a != c:
                print(f"  {g or '(根目錄)'}：新增 {len(c - a)}、移除 {len(a - c)}")
                for sign, ids in (("+", sorted(c - a)), ("-", sorted(a - c))):
                    if ids:
                        print(f"    {sign} {' '.join(ids[:30])}{' …' if len(ids) > 30 else ''}")
    if args.check:
        return

    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, f"{version}-{modified:%Y%m%d}.json")
    meta = {"source": os.path.basename(src), "hash": digest,
            "modified": modified.isoformat(timespec="seconds"), "files": len(paths)}
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"meta": meta, "groups": groups}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"→ {out}")


if __name__ == "__main__":
    main()
