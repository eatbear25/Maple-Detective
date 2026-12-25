import type { ReactNode } from "react";

/**
 * 給「整頁包在 <Suspense>、裡面用 useSearchParams」的頁面當 fallback 用
 * （怪物掉落、任務查詢、BOSS 計時器、女神之塔）。
 *
 * 這種頁面靜態輸出時，HTML 裡只會有 fallback。以前 fallback 是標題＋「載入中…」，
 * 所以搜尋引擎拿到的原始 HTML 只有兩百字，而且沒有任何一個連到 /monsters/<id> 的連結
 * （2026-12-24 查 SEO 時發現）。現在 fallback 直接放「沒帶網址參數」的完整畫面，
 * 瀏覽器端接手後換成真的那份，兩份長得一樣，看不出來換過。
 *
 * 但有些人不該先看到預設畫面：帶 ?q= 進來的會先閃過整份沒篩選的清單，BOSS 計時器
 * 有舊紀錄的人會先看到「還沒有追蹤中的 BOSS」。waitIf 是一段在畫面出現以前就執行的
 * JS 判斷式，成立的話把標了 data-wait 的區塊藏起來（樣式在 globals.css），
 * 看到的跟以前一樣是標題＋載入動畫。
 *
 * waitIf 會原封不動放進 <script>，只能寫死在程式裡，不要把使用者輸入接進來。
 */
export function StaticFallback({
  waitIf,
  loader = false,
  children,
}: {
  waitIf: string;
  /** 等待時要不要顯示載入動畫 */
  loader?: boolean;
  children: ReactNode;
}) {
  return (
    <div className="static-fallback">
      {/* type 的寫法照 Next 文件 preventing-flash-before-hydration：只有伺服器輸出的那份要執行，
          瀏覽器端渲染時標成 text/plain，React 才不會警告 */}
      <script
        type={typeof window === "undefined" ? "text/javascript" : "text/plain"}
        suppressHydrationWarning
        dangerouslySetInnerHTML={{
          __html: `try{if(${waitIf})document.currentScript.parentNode.classList.add("is-waiting")}catch(e){}`,
        }}
      />
      {children}
      {loader && (
        <div className="static-fallback-loader min-h-[50vh] flex-col items-center justify-center gap-3">
          <div className="maple-loader" />
          <p className="text-sm text-[var(--text-muted)]">載入中…</p>
        </div>
      )}
    </div>
  );
}

/** 網址帶了這些參數其中之一，給 waitIf 用 */
export const hasParam = (...keys: string[]) =>
  `/[?&](${keys.join("|")})=/.test(location.search)`;
