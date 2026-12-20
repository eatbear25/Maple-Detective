#!/usr/bin/env node
/**
 * 把 `next build` 產生的程式檔（.next/static）推到另一個 GitHub repo，等 GitHub Pages 發布好才結束。
 * 由 package.json 的 build 串在 next build 後面執行：`next build && node tools/publish-static.mjs`。
 *
 * 為什麼（2026-11-22）：Vercel Hobby 一個月 100 萬次 CDN Request 是真的會撞到的上限。
 * 實測正式站新訪客打開第一頁打 Vercel 10 次（頁面 1＋程式檔 9）、站內換頁 2～3 次、
 * 每次部署後回訪者也要重抓一次程式檔。程式檔改從 GitHub Pages 載入（不限請求次數）之後，
 * 每種情況都只剩頁面那 1 次。next.config.ts 的 assetPrefix 負責讓 HTML 指過去，這支負責把檔案送過去。
 *
 * 為什麼放「另一個」repo（STATIC_CDN_REPO，例：eatbear25/maple-detective-static）、不併進圖片那個 Pages：
 * - 給 Vercel 的 token 只碰得到那個小 repo，外洩也動不到網站原始碼
 * - 每次部署只推幾 MB，不必連 public/ 那 75MB 一起重新發布
 * 那個 repo 的 Pages 設成「Deploy from a branch：main / (root)」，根目錄要有 .nojekyll
 * （不然 Jekyll 會把 _next 這種底線開頭的資料夾丟掉），沒有的話這支會補上。
 *
 * 安全規則：**HTML 指到 GitHub Pages 的檔案還沒上去之前，新版不能上線**。所以這支任何一步失敗都
 * exit 1，Vercel 那次建置就失敗、正式站停在舊版照常運作。只有確認每個新檔案都拿得到才 exit 0。
 *
 * 舊檔不馬上刪：開著舊分頁的人換頁時還會要舊版的程式檔。每次建置在 builds/ 留一份檔案清單，
 * 只刪「最近 30 天、也不在最近 10 次建置清單裡」的檔案。
 * 另外**最近 3 次正式站建置的檔案永遠不刪**（清單檔名帶 Vercel 的 VERCEL_ENV）：預覽部署也推到
 * 同一個 repo，要是 main 超過 30 天沒更新、dev 卻推了 10 次以上，只看上面那條的話，
 * 正在線上的正式站程式檔會被預覽部署清掉，整站變成沒有 JS。
 *
 * 環境變數（只設在 Vercel，Production 與 Preview 都設）：
 *   STATIC_CDN_URL    那個 repo 的 Pages 網址，例 https://eatbear25.github.io/maple-detective-static
 *   STATIC_CDN_REPO   owner/name
 *   STATIC_CDN_TOKEN  fine-grained token，只授權那個 repo：Contents 讀寫、Pages 唯讀
 * 本機測試：STATIC_CDN_DRY_RUN=1 只列出要推哪些檔案，不連 GitHub。
 */
import { createHash, randomBytes } from "node:crypto";
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";

const CDN_URL = process.env.STATIC_CDN_URL?.replace(/\/+$/, "");
const REPO = process.env.STATIC_CDN_REPO;
const TOKEN = process.env.STATIC_CDN_TOKEN;
const DRY_RUN = process.env.STATIC_CDN_DRY_RUN === "1";
const BRANCH = "main";

const STATIC_DIR = ".next/static";
const REPO_PREFIX = "_next/static/";
const MANIFEST_DIR = "builds/";
const KEEP_DAYS = 30;
const KEEP_BUILDS = 10;
/** 不管多舊都保留的正式站建置數（Vercel 的 Instant Rollback 退回前幾版也拿得到程式檔） */
const KEEP_PRODUCTION = 3;
/** Vercel 建置時會給 production／preview；本機沒有 */
const BUILD_ENV = process.env.VERCEL_ENV === "production" ? "production" : "preview";
const WAIT_MS = 15 * 60_000;
/** 一次建 tree 的內容上限（大約），太大的請求 GitHub 會拒收 */
const TREE_BATCH_BYTES = 2_000_000;

const log = (...a) => console.log("[publish-static]", ...a);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function fail(msg) {
  console.error(`[publish-static] 失敗：${msg}`);
  console.error("[publish-static] 這次建置不會上線，正式站維持舊版。");
  process.exit(1);
}

// ---------- 本機檔案 ----------

async function walk(dir, base = dir) {
  const out = [];
  for (const ent of await readdir(dir, { withFileTypes: true })) {
    const abs = path.join(dir, ent.name);
    if (ent.isDirectory()) out.push(...(await walk(abs, base)));
    else if (ent.isFile()) out.push(path.relative(base, abs).split(path.sep).join("/"));
  }
  return out;
}

/** git 的 blob 雜湊：跟 repo 裡同一個檔案的 sha 相同就不用再傳 */
const gitBlobSha = (buf) =>
  createHash("sha1").update(`blob ${buf.length}\0`).update(buf).digest("hex");

async function loadFiles() {
  const rels = await walk(STATIC_DIR);
  return Promise.all(
    rels.map(async (rel) => {
      const buf = await readFile(path.join(STATIC_DIR, rel));
      const text = buf.toString("utf8");
      return {
        repoPath: REPO_PREFIX + rel,
        buf,
        sha: gitBlobSha(buf),
        // 文字檔直接塞進 tree 請求，省掉一個檔案一次的 blob 請求（GitHub 每分鐘只收 80 個寫入）
        text: Buffer.from(text, "utf8").equals(buf) ? text : null,
      };
    }),
  );
}

/**
 * 抽一批頁面（HTML 與站內換頁用的 .rsc），收集裡面指到 CDN 的程式檔路徑。
 * 一個都沒有＝assetPrefix 沒生效，網站照舊從 Vercel 拿程式檔、不必推。
 * 有的話每一個都要在這次要推的檔案裡，不然上線後那頁會壞。
 */
async function cdnReferences() {
  const dir = ".next/server/app";
  const pages = (await walk(dir)).filter((p) => /\.(html|rsc)$/.test(p));
  // 每種頁面都抽到：路徑排序後平均取 80 個
  const step = Math.max(1, Math.floor(pages.length / 80));
  const sample = pages.sort().filter((_, i) => i % step === 0);
  const needle = `${CDN_URL}/`;
  const refs = new Set();
  const re = new RegExp(`${needle.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(_next/static/[^"'\\\\\\s)]+)`, "g");
  for (const rel of sample) {
    const text = await readFile(path.join(dir, rel), "utf8");
    for (const m of text.matchAll(re)) refs.add(m[1].split("?")[0]);
  }
  return refs;
}

// ---------- GitHub API ----------

class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

async function gh(method, url, body) {
  for (let attempt = 0; ; attempt++) {
    const res = await fetch(`https://api.github.com/repos/${REPO}${url}`, {
      method,
      headers: {
        Authorization: `Bearer ${TOKEN}`,
        Accept: "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "static-publisher",
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (res.ok) return res.status === 204 ? null : res.json();
    const text = await res.text();
    const rateLimited =
      res.status === 429 || (res.status === 403 && /rate limit/i.test(text));
    if ((rateLimited || res.status >= 500) && attempt < 5) {
      const wait = Number(res.headers.get("retry-after")) * 1000 || 3000 * 2 ** attempt;
      log(`GitHub 回 ${res.status}，${Math.round(wait / 1000)} 秒後重試`);
      await sleep(wait);
      continue;
    }
    throw new ApiError(res.status, `${method} ${url} → ${res.status} ${text.slice(0, 300)}`);
  }
}

/** 分支最新的 commit；repo 還是空的就先放一個 .nojekyll 建出分支 */
async function headSha() {
  try {
    return (await gh("GET", `/git/ref/heads/${BRANCH}`)).object.sha;
  } catch (e) {
    if (!(e instanceof ApiError) || (e.status !== 404 && e.status !== 409)) throw e;
    log("repo 還是空的，先建立 .nojekyll");
    await gh("PUT", "/contents/.nojekyll", {
      message: "init: 關掉 Jekyll，_next 資料夾才會被發布",
      content: "",
      branch: BRANCH,
    });
    return (await gh("GET", `/git/ref/heads/${BRANCH}`)).object.sha;
  }
}

const stampOf = (manifestPath) => {
  // builds/2026-11-22T06-00-00-000Z-production-ab12cd.txt
  const m =manifestPath.match(/(\d{4}-\d\d-\d\d)T(\d\d)-(\d\d)-(\d\d)-(\d{3})Z/);
  return m ? Date.parse(`${m[1]}T${m[2]}:${m[3]}:${m[4]}.${m[5]}Z`) : 0;
};

/** 算出這次要上傳／刪除什麼，做成一個 commit 推上去。別人搶先推了（不是 fast-forward）就丟 Conflict */
async function publishOnce(files) {
  const head = await headSha();
  const commit = await gh("GET", `/git/commits/${head}`);
  const tree = await gh("GET", `/git/trees/${commit.tree.sha}?recursive=1`);
  const existing = new Map(
    tree.truncated
      ? []
      : tree.tree.filter((e) => e.type === "blob").map((e) => [e.path, e.sha]),
  );
  if (tree.truncated) log("警告：repo 太大、檔案清單被截斷，這次全部重傳、不清舊檔");

  const changed = files.filter((f) => existing.get(f.repoPath) !== f.sha);

  // 舊檔清理：保留最近 KEEP_DAYS 天、最近 KEEP_BUILDS 次建置、最近 KEEP_PRODUCTION 次正式站建置用到的檔案
  const manifests = [...existing.keys()].filter((p) => p.startsWith(MANIFEST_DIR)).sort();
  const cutoff = Date.now() - KEEP_DAYS * 86_400_000;
  const recentProduction = new Set(
    manifests.filter((p) => p.includes("-production-")).slice(-KEEP_PRODUCTION),
  );
  const keepManifests = manifests.filter(
    (p, i) =>
      i >= manifests.length - KEEP_BUILDS || stampOf(p) >= cutoff || recentProduction.has(p),
  );
  const keep = new Set(files.map((f) => f.repoPath));
  for (const m of keepManifests) {
    const blob = await gh("GET", `/git/blobs/${existing.get(m)}`);
    for (const line of Buffer.from(blob.content, "base64").toString("utf8").split("\n"))
      if (line) keep.add(line);
  }
  const deletions = tree.truncated
    ? []
    : [
        ...[...existing.keys()].filter((p) => p.startsWith(REPO_PREFIX) && !keep.has(p)),
        ...manifests.filter((p) => !keepManifests.includes(p)),
      ];

  if (changed.length === 0 && deletions.length === 0) {
    return { commitSha: null, changed };
  }

  const stamp = new Date().toISOString().replace(/[:.]/g, "-");
  // builds/2026-11-22T06-00-00-000Z-production-ab12cd.txt（排序靠開頭的時間）
  const manifestPath = `${MANIFEST_DIR}${stamp}-${BUILD_ENV}-${randomBytes(3).toString("hex")}.txt`;
  const extra = [
    {
      path: manifestPath,
      mode: "100644",
      type: "blob",
      content: files.map((f) => f.repoPath).join("\n") + "\n",
    },
    ...(existing.has(".nojekyll") || tree.truncated
      ? []
      : [{ path: ".nojekyll", mode: "100644", type: "blob", content: "" }]),
    ...deletions.map((p) => ({ path: p, mode: "100644", type: "blob", sha: null })),
  ];

  // 分批建 tree：每批疊在上一批上面
  let treeSha = commit.tree.sha;
  const pending = [...changed];
  while (pending.length) {
    const batch = [];
    let size = 0;
    while (pending.length && (batch.length === 0 || size + pending[0].buf.length < TREE_BATCH_BYTES)) {
      const f = pending.shift();
      size += f.buf.length;
      if (f.text !== null) {
        batch.push({ path: f.repoPath, mode: "100644", type: "blob", content: f.text });
      } else {
        const blob = await gh("POST", "/git/blobs", {
          content: f.buf.toString("base64"),
          encoding: "base64",
        });
        batch.push({ path: f.repoPath, mode: "100644", type: "blob", sha: blob.sha });
      }
    }
    treeSha = (await gh("POST", "/git/trees", { base_tree: treeSha, tree: batch })).sha;
  }
  treeSha = (await gh("POST", "/git/trees", { base_tree: treeSha, tree: extra })).sha;

  // 確認 GitHub 存下來的內容跟本機一模一樣（文字檔是當字串送的，保險起見逐一比雜湊）
  const after = await gh("GET", `/git/trees/${treeSha}?recursive=1`);
  if (!after.truncated) {
    const got = new Map(after.tree.map((e) => [e.path, e.sha]));
    const bad = changed.filter((f) => got.get(f.repoPath) !== f.sha);
    if (bad.length) throw new Error(`${bad.length} 個檔案上傳後內容不符，例：${bad[0].repoPath}`);
  }

  const next = await gh("POST", "/git/commits", {
    message: `static: ${changed.length} 個新檔、清掉 ${deletions.length} 個舊檔`,
    tree: treeSha,
    parents: [head],
  });
  try {
    await gh("PATCH", `/git/refs/heads/${BRANCH}`, { sha: next.sha, force: false });
  } catch (e) {
    if (e instanceof ApiError && e.status === 422) throw new Conflict();
    throw e;
  }
  return { commitSha: next.sha, changed, deletions };
}

class Conflict extends Error {}

// ---------- 等 GitHub Pages ----------

/** 等這個 commit 被 Pages 建好。查 Pages API 而不是一直戳檔案網址：還沒上去就戳，CDN 可能會把 404 快取起來 */
async function waitForPagesBuild(commitSha) {
  const deadline = Date.now() + WAIT_MS;
  let last = "";
  while (Date.now() < deadline) {
    const build = await gh("GET", "/pages/builds/latest").catch((e) => {
      if (e instanceof ApiError && (e.status === 403 || e.status === 404))
        fail(`讀不到 GitHub Pages 的建置狀態（${e.status}）。token 要有 Pages 唯讀權限、repo 要開 Pages`);
      throw e;
    });
    const state = `${build.status}@${build.commit?.slice(0, 7)}`;
    if (state !== last) log(`GitHub Pages：${build.status}（commit ${build.commit?.slice(0, 7)}）`);
    last = state;
    if (build.commit === commitSha && build.status === "built") return;
    if (build.commit === commitSha && build.status === "errored")
      fail(`GitHub Pages 建置失敗：${build.error?.message ?? "沒有說原因"}`);
    await sleep(10_000);
  }
  fail(`等了 ${WAIT_MS / 60_000} 分鐘 GitHub Pages 還沒發布好`);
}

/** 最後一關：每個新檔案從 CDN 網址都拿得到 */
async function verifyServed(paths) {
  const deadline = Date.now() + 3 * 60_000;
  let missing = paths;
  while (missing.length && Date.now() < deadline) {
    const results = [];
    for (let i = 0; i < missing.length; i += 8) {
      const slice = missing.slice(i, i + 8);
      results.push(
        ...(await Promise.all(
          slice.map(async (p) => {
            const res = await fetch(`${CDN_URL}/${p}`, { method: "HEAD" }).catch(() => null);
            return res?.ok ? null : p;
          }),
        )),
      );
    }
    missing = results.filter(Boolean);
    if (missing.length) {
      log(`還有 ${missing.length} 個檔案拿不到（例：${missing[0]}），10 秒後再試`);
      await sleep(10_000);
    }
  }
  if (missing.length) fail(`${missing.length} 個檔案從 ${CDN_URL} 拿不到，例：${missing[0]}`);
}

// ---------- 主流程 ----------

async function main() {
  if (!CDN_URL) {
    log("沒有設 STATIC_CDN_URL：程式檔照舊由 Vercel 提供，跳過。");
    return;
  }
  const refs = await cdnReferences();
  if (refs.size === 0) {
    log(`頁面沒有指到 ${CDN_URL}（assetPrefix 沒生效），程式檔照舊由 Vercel 提供，跳過。`);
    return;
  }
  const files = await loadFiles();
  const total = files.reduce((s, f) => s + f.buf.length, 0);
  log(`${files.length} 個程式檔，共 ${(total / 1024).toFixed(0)} KB；抽查頁面指到其中 ${refs.size} 個`);
  const have = new Set(files.map((f) => f.repoPath));
  const orphan = [...refs].filter((r) => !have.has(r));
  if (orphan.length)
    fail(`頁面指到 ${orphan.length} 個 .next/static 裡沒有的檔案，例：${orphan[0]}`);

  if (DRY_RUN) {
    for (const f of files.slice(0, 10)) log(`  ${f.repoPath}`);
    if (files.length > 10) log(`  …還有 ${files.length - 10} 個`);
    log("STATIC_CDN_DRY_RUN=1：不連 GitHub，到此為止。");
    return;
  }
  if (!REPO || !TOKEN) fail("有設 STATIC_CDN_URL，但 STATIC_CDN_REPO 或 STATIC_CDN_TOKEN 沒設");

  let result;
  for (let attempt = 1; ; attempt++) {
    try {
      result = await publishOnce(files);
      break;
    } catch (e) {
      if (e instanceof Conflict && attempt < 5) {
        log("同時有另一次建置在推，重新整理後再推一次");
        await sleep(2000 * attempt);
        continue;
      }
      throw e;
    }
  }

  if (result.commitSha) {
    log(`推上去了：${result.changed.length} 個新檔、清掉 ${result.deletions.length} 個舊檔，等 GitHub Pages 發布…`);
    await waitForPagesBuild(result.commitSha);
    await verifyServed(result.changed.map((f) => f.repoPath));
  } else {
    log("每個檔案都已經在 GitHub Pages 上了，確認拿得到…");
    await verifyServed(files.slice(0, 5).map((f) => f.repoPath));
  }
  log(`完成，程式檔由 ${CDN_URL} 提供。`);
}

main().catch((e) => fail(e?.message ?? String(e)));
