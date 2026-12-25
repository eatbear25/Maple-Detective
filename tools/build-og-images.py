"""產生分享預覽圖（貼連結到 LINE／Discord／Threads 時出現的大圖）→ public/og/v1/<頁面>.png

    python tools/build-og-images.py            # 全部
    python tools/build-og-images.py fashion    # 只做一張

每個工具一張 1200×630，左邊工具名與一句說明、右邊遊戲圖，配色跟網站淺色主題一樣（src/app/theme.ts）。
檔名＝路徑把 / 換成 -，網站端在 src/lib/site-metadata.ts 的 OG_IMAGES 登記；新增工具兩邊都要加。

- **改圖要換版本號**：各平台會照網址把圖記住很久，同網址換內容別人看到的還是舊圖。把這裡的 VERSION
  與 site-metadata.ts 的 OG_DIR 一起加 1，舊資料夾可以刪。
- **說明文字不要寫會變的數字**（隻數、件數），不然遊戲一更新圖就過期。
- 像素圖一律整數倍放大（NEAREST），不然會糊。
- 字型用 Windows 內建的 Noto Sans TC（NotoSansTC-VF.ttf）。
- 時裝那張的三隻角色在 tools/og/：從試衣間「下載 PNG」存的，要換就照同樣做法存一張蓋掉。造型是
  snow    /fashion?skin=2000&items=30057.20105.1002343.1052047.1072258.1702194
  school  /fashion?skin=2000&items=34452.21203.1042147.1060096.1072189.1032360
  beach   /fashion?skin=2000&items=30213.20105.1002451.1042001.1062053.1702084
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"
VERSION = "v1"
OUT = PUBLIC / "og" / VERSION
FONT = "C:/Windows/Fonts/NotoSansTC-VF.ttf"

W, H = 1200, 630
LEFT = 72
BG, SURFACE, TEXT, MUTED = "#FCFAF6", "#FFFFFF", "#211F1B", "#6E6757"
BORDER, ACCENT, ACCENT_TEXT, ACCENT_SOFT = "#E3D9C4", "#B8791F", "#8F5C17", "#F6EDDC"
DOT = "#E9E1D0"
FLOOR = 520  # 角色站的地面高度


def font(size, weight):
    f = ImageFont.truetype(FONT, size)
    f.set_variation_by_axes([weight])
    return f


def sprite(path, scale=1):
    """讀第一格、裁掉透明邊、整數倍放大"""
    im = Image.open(PUBLIC / path if not Path(path).is_absolute() else path).convert("RGBA")
    im = im.crop(im.getchannel("A").getbbox())
    return im.resize((im.width * scale, im.height * scale), Image.NEAREST)


def base():
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    for y in range(12, H, 24):
        for x in range(12, W, 24):
            d.ellipse((x - 1.5, y - 1.5, x + 1.5, y + 1.5), fill=DOT)
    # 左邊淡出成底色，字後面不要有點點
    fade = Image.linear_gradient("L").rotate(90).resize((W, H))
    fade = fade.point(lambda v: 255 if v < 95 else max(0, 255 - (v - 95) * 3))
    im.paste(Image.new("RGB", (W, H), BG), (0, 0), fade)
    return im


def stand(im, items):
    """items: [(圖, 中心 x)]，全部站在同一條地面上，腳下一片淡淡的影子"""
    shadow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(shadow)
    for s, cx in items:
        r = s.width * 0.42
        d.ellipse((cx - r, FLOOR - 9, cx + r, FLOOR + 11), fill=(33, 31, 27, 26))
    im.paste(shadow, (0, 0), shadow)
    for s, cx in items:
        im.paste(s, (round(cx - s.width / 2), FLOOR + 2 - s.height), s)


def framed(im, art, box):
    """地圖這種矩形畫面：圓角框＋細邊"""
    x, y, w, h = box
    art = art.convert("RGB")
    if art.size != (w, h):
        art = art.resize((w, h), Image.LANCZOS)
    k = 4
    mask = Image.new("L", (w * k, h * k), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * k - 1, h * k - 1), 28 * k, fill=255)
    mask = mask.resize((w, h), Image.LANCZOS)
    ImageDraw.Draw(im).rounded_rectangle((x - 9, y - 9, x + w + 8, y + h + 8), 36, fill=SURFACE, outline=BORDER, width=2)
    im.paste(art, (x, y), mask)


def icon_tile(im, x, y, size, path, scale):
    ImageDraw.Draw(im).rounded_rectangle((x, y, x + size, y + size), 22, fill=SURFACE, outline=BORDER, width=2)
    s = sprite(path, scale)
    im.paste(s, (x + (size - s.width) // 2, y + (size - s.height) // 2), s)


# ---------------------------------------------------------------- 每張右邊的圖

def art_home(im):
    stand(im, [(sprite("brand/detective-penguin.png", 6), 900)])


def art_monsters(im):
    stand(im, [
        (sprite("icons/mob/210100.gif", 3), 800),   # 綠水靈
        (sprite("icons/mob/1210102.gif", 3), 1012),  # 菇菇寶貝
    ])


def art_boss(im):
    stand(im, [(sprite("icons/mob/6130101.gif", 3), 935)])  # 蘑菇王


def art_map(im):
    framed(im, Image.open(PUBLIC / "worldmap/WorldMap010.png").convert("RGB").crop((170, 0, 640, 470)), (658, 80, 470, 470))


SKILLS = [1001005, 1101006, 1111008, 2001005, 2301002, 3101005, 4001344, 4201005, 5101004]


def art_skills(im):
    for i, sid in enumerate(SKILLS):
        icon_tile(im, 690 + (i % 3) * 150, 96 + (i // 3) * 150, 132, f"icons/skill/{sid}.png", 3)


def art_quests(im):
    stand(im, [
        (sprite("icons/npc/1012100.gif", 3), 800),
        (sprite("icons/npc/1002001.gif", 3), 1010),
    ])


def art_merchant(im):
    stand(im, [(sprite("icons/npc/1022002.png", 4), 940)])  # 麥吉


def art_fashion(im):
    # 名稱, 畫面上的中心 x, 裁掉透明邊後雙腳的中心 x 與腳底 y（原始像素；頭髮、火把會讓圖的邊界偏掉，
    # 照邊界對齊會站歪）。先列的畫在後面
    looks = [("school", 884, 29, 69), ("snow", 690, 41, 66), ("beach", 1072, 22, 70)]
    shadow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    for _, cx, _, _ in looks:
        ImageDraw.Draw(shadow).ellipse((cx - 70, FLOOR - 9, cx + 70, FLOOR + 11), fill=(33, 31, 27, 26))
    im.paste(shadow, (0, 0), shadow)
    for name, cx, bx, feet in looks:
        s = sprite(ROOT / "tools" / "og" / f"{name}.png", 4)
        im.paste(s, (cx - bx * 4, FLOOR + 2 - feet * 4), s)


def art_skill_build(im):
    d = ImageDraw.Draw(im)
    for i, (sid, ratio) in enumerate([(1001005, 1), (1101006, 0.7), (1111008, 0.35)]):
        y = 106 + i * 146
        icon_tile(im, 690, y, 120, f"icons/skill/{sid}.png", 3)
        x0, x1, cy = 846, 1128, y + 60
        d.rounded_rectangle((x0, cy - 9, x1, cy + 9), 9, fill=BORDER)
        xm = x0 + (x1 - x0) * ratio
        d.rounded_rectangle((x0, cy - 9, xm, cy + 9), 9, fill=ACCENT)
        d.ellipse((xm - 19, cy - 19, xm + 19, cy + 19), fill=SURFACE, outline=ACCENT, width=6)


def art_moon_bunny(im):
    src = Image.open(PUBLIC / "maps/910010000.webp").convert("RGB")
    s = 760
    x, y = (src.width - s) // 2, 60
    framed(im, src.crop((x, y, x + s, y + s)), (658, 80, 470, 470))


def art_first_time(im):
    stand(im, [(sprite("icons/mob/9300003.gif", 2), 925)])  # 超級綠水靈


def art_tower(im):
    src = Image.open(PUBLIC / "maps/920010100.webp").convert("RGB")
    framed(im, src.crop((0, 16, 440, 456)), (688, 95, 440, 440))


PAGES = {
    "home": ("楓探", "新楓之谷經典版工具箱", art_home),
    "monsters": ("怪物掉落查詢", "哪隻怪掉什麼、在哪裡出沒", art_monsters),
    "boss-timer": ("BOSS 計時器", "記下擊殺時間，自動算下次重生", art_boss),
    "map": ("地圖導覽", "在世界地圖上找位置與怪物", art_map),
    "skills": ("技能查詢", "各職業技能與每一級的數值", art_skills),
    "quests": ("任務查詢", "需求、獎勵與完整任務流程", art_quests),
    "merchant": ("神秘商人模擬", "用官方機率表模擬刷新貨架", art_merchant),
    "fashion": ("時裝搭配", "線上試穿點裝、髮型", art_fashion),
    "skill-build": ("技能配點模擬", "1～3 轉的 SP 怎麼分配", art_skill_build),
    "party-moon-bunny": ("月妙的年糕", "第一階段種子放置位置", art_moon_bunny),
    "party-first-time-together": ("超綠題庫", "第一次同行克魯特題庫與答案", art_first_time),
    "party-tower-of-goddess": ("女神之塔速查", "唱盤、封印房站位、倉庫順序", art_tower),
}


def build(name):
    title, desc, art = PAGES[name]
    im = base()
    art(im)
    d = ImageDraw.Draw(im)

    # 上：品牌
    logo = Image.open(ROOT / "src/app/apple-icon.png").convert("RGBA").resize((60, 60), Image.LANCZOS)
    k = Image.new("L", (240, 240), 0)
    ImageDraw.Draw(k).rounded_rectangle((0, 0, 239, 239), 56, fill=255)
    im.paste(logo, (LEFT, 64), k.resize((60, 60), Image.LANCZOS))
    if name != "home":
        d.text((LEFT + 76, 94), "楓探", font=font(36, 700), fill=TEXT, anchor="lm")

    # 中：工具名＋一句說明
    size = 132 if name == "home" else 92
    d.text((LEFT - 4, 330), title, font=font(size, 800), fill=TEXT, anchor="ls")
    d.text((LEFT, 398), desc, font=font(36, 500), fill=MUTED, anchor="ls")

    # 下：網址，首頁以外再標遊戲名
    f = font(28, 600)
    label = "maple-detective.com" if name == "home" else "新楓之谷經典版"
    w = d.textlength(label, font=f)
    d.rounded_rectangle((LEFT, 506, LEFT + w + 44, 560), 27, fill=ACCENT_SOFT)
    d.text((LEFT + 22, 533), label, font=f, fill=ACCENT_TEXT, anchor="lm")
    if name != "home":
        d.text((LEFT + w + 68, 533), "maple-detective.com", font=font(24, 500), fill=MUTED, anchor="lm")

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.png"
    # 減色到 256 色肉眼看不出差別、檔案小一半以上；時裝那張有光暈漸層，減色會出現色塊，維持全彩
    if name != "fashion":
        im = im.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    im.save(path, optimize=True)
    print(f"{path.relative_to(ROOT)}  {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    names = sys.argv[1:] or list(PAGES)
    for n in names:
        if n not in PAGES:
            sys.exit(f"沒有這一頁：{n}（可用：{'、'.join(PAGES)}）")
        build(n)
