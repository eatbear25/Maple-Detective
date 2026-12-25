import type { Metadata } from "next";
import { ASSET_BASE_URL } from "./asset-base";

/**
 * 正式網址，全站只有這一份（sitemap、robots、首頁結構化資料都吃這裡）。
 * 2026-11-17 起改用自己的網域；舊的 maple-detective.vercel.app 仍然打得開，
 * 但 canonical／分享卡片／sitemap 一律指向這個。
 */
export const SITE_URL = "https://maple-detective.com";
export const SITE_NAME = "楓探";
export const SITE_TITLE = "楓探 | 新楓之谷：經典版工具箱";
export const SITE_DESCRIPTION =
  "新楓之谷經典版攻略工具箱：怪物掉落查詢、地圖導覽、技能查詢與配點模擬、任務查詢、BOSS 計時器、神秘商人模擬、時裝搭配，資料取自遊戲用戶端拆包整理。";

/** 根 layout 的 title.template，pageMetadata 的分享標題也照這個格式 */
export const TITLE_TEMPLATE = `%s | ${SITE_NAME}`;

/** 全站共用的 openGraph 欄位，各頁覆寫 openGraph 時要一起帶上 */
export const BASE_OPEN_GRAPH = {
  locale: "zh_TW",
  siteName: SITE_NAME,
} as const;

/**
 * 分享預覽圖（貼連結到 LINE／Discord／Threads 時的大圖），1200×630。
 * 圖由 tools/build-og-images.py 產生，每個工具一張，檔名就是路徑把 / 換成 -。
 * 跟其他圖一樣走 ASSET_BASE_URL（GitHub Pages），不吃 Vercel 的 CDN Request。
 * 各平台會照網址記住圖，改圖時把這裡與工具裡的版本號一起加 1，不要覆蓋同一個檔案。
 */
const OG_DIR = "/og/v1";
const OG_IMAGES = new Set([
  "home",
  "monsters",
  "boss-timer",
  "map",
  "skills",
  "quests",
  "merchant",
  "fashion",
  "skill-build",
  "party-moon-bunny",
  "party-first-time-together",
  "party-tower-of-goddess",
]);

/** 這一頁的分享圖。怪物與道具的詳情頁沒有自己的圖，用怪物掉落那張；都沒有就用首頁的 */
export function ogImages(path: string, alt: string) {
  const key = path.slice(1).replaceAll("/", "-") || "home";
  const name = OG_IMAGES.has(key)
    ? key
    : /^\/(monsters|items)\//.test(path)
      ? "monsters"
      : "home";
  return [
    { url: `${ASSET_BASE_URL}${OG_DIR}/${name}.png`, width: 1200, height: 630, alt },
  ];
}

/**
 * 每一頁的 metadata 都走這支，**不要只寫 title / description**。
 *
 * Next.js 的 metadata 是「淺層」合併：頁面沒寫 openGraph／twitter 的話，會整包繼承
 * 根 layout 的那份，而那份的標題寫死是首頁標題。Discord、LINE、FB 貼連結時讀的是
 * og:title／og:description，不是 <title>，所以以前不管分享哪一頁，預覽卡片都是
 * 「楓探 | 新楓之谷：經典版工具箱」（2026-11-17 站長回報）。反過來，頁面一寫
 * openGraph 就會把根 layout 的整包蓋掉（siteName、locale 一起不見），所以共用欄位
 * 也要在這裡補回去。
 */
export function pageMetadata({
  title,
  description,
  path,
  type = "website",
}: {
  title: string;
  description: string;
  /** 站內路徑，例："/merchant" */
  path: string;
  type?: "website" | "article";
}): Metadata {
  const shareTitle = TITLE_TEMPLATE.replace("%s", title);
  const images = ogImages(path, shareTitle);
  return {
    title,
    description,
    alternates: { canonical: path },
    openGraph: {
      ...BASE_OPEN_GRAPH,
      type,
      title: shareTitle,
      description,
      url: path,
      images,
    },
    twitter: {
      card: "summary_large_image",
      title: shareTitle,
      description,
      images,
    },
  };
}
