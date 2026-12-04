#!/usr/bin/env python3
"""
把仓库内容同步到 GitHub，并发布一个 Release。

沙箱/部分国内网络到 github.com 的 POST 会被链路吞掉（git push 会卡住），
所以这里全程走 api.github.com + Git Data API，一次提交整个目录。

用法：
  GH_TOKEN=github_pat_xxx python3 tools/sync.py \
      --apk apk/dido-arcade-v2.0.apk --code 11 --name 2.0 \
      --notes "这一版改了什么"

只更新清单不上传 APK 时去掉 --apk 即可。
"""
import argparse, base64, datetime, json, os, socket, sys, time

import urllib3.util.connection as u3
u3.allowed_gai_family = lambda: socket.AF_INET      # 该链路 IPv6 不通，强制 v4

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

CA = "/etc/ssl/certs/ca-certificates.crt"   # 这条链路用系统 CA，certifi 不全

OWNER, REPO = "dido2026", "dido-arcade"
API = "https://api.github.com"
CDN = f"https://cdn.jsdelivr.net/gh/{OWNER}/{REPO}@main"
# jsDelivr 对 @main 的解析有小时级延迟，新版清单和 APK 会读到旧内容，
# 所以下载地址一律用 gh-proxy 转发的 raw（实时、无缓存）。
RAW = f"https://gh-proxy.com/https://raw.githubusercontent.com/{OWNER}/{REPO}/main"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", "__pycache__"}
SKIP_FILES = {".DS_Store", "*.keystore", "*.jks"}


def s():
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not tok:
        sys.exit("缺少 GH_TOKEN")
    h = {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json",
         "X-GitHub-Api-Version": "2022-11-28"}
    h.update({"User-Agent": "dido-arcade-sync"})
    sess = requests.Session()
    sess.verify = CA
    retry = Retry(total=4, backoff_factor=1.5,
                  status_forcelist=(500, 502, 503, 504),
                  allowed_methods=frozenset(["GET", "POST", "PATCH", "PUT"]))
    sess.mount("https://", HTTPAdapter(max_retries=retry))
    return sess, h


def call(sess, h, method, url, **kw):
    kw.setdefault("timeout", 60)
    r = sess.request(method, url, headers=h, **kw)
    if r.status_code >= 400:
        sys.exit(f"{method} {url} -> {r.status_code}\n{r.text[:600]}")
    return r.json() if r.text else {}


def collect():
    out = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            if fn in SKIP_FILES or fn.endswith((".keystore", ".jks")):
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, ROOT).replace(os.sep, "/")
            out.append((rel, full))
    return sorted(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apk")
    ap.add_argument("--code", type=int)
    ap.add_argument("--name")
    ap.add_argument("--notes", default="")
    ap.add_argument("--no-release", action="store_true")
    a = ap.parse_args()

    sess, h = s()

    # 版本清单：url 指向仓库里的 APK，走 gh-proxy 保证拿到刚发布的文件
    vj_path = os.path.join(ROOT, "version.json")
    vj = json.load(open(vj_path, encoding="utf-8"))
    if a.code:
        vj["versionCode"] = a.code
    if a.name:
        vj["versionName"] = a.name
    if a.apk:
        vj["url"] = f"{RAW}/{a.apk}"
    if a.notes:
        vj["notes"] = a.notes
    vj["publishedAt"] = datetime.date.today().isoformat()
    open(vj_path, "w", encoding="utf-8").write(
        json.dumps(vj, ensure_ascii=False, indent=2) + "\n")
    print("version.json ->", vj)

    # 1) 现有分支
    ref = sess.get(f"{API}/repos/{OWNER}/{REPO}/git/ref/heads/main", headers=h, timeout=30)
    parent = None
    base_tree = None
    if ref.status_code == 200:
        parent = ref.json()["object"]["sha"]
        c = call(sess, h, "GET", f"{API}/repos/{OWNER}/{REPO}/git/commits/{parent}")
        base_tree = c["tree"]["sha"]
        print("现有 head", parent[:8])
    else:
        # 空仓库不能直接建 blob，得先用 Contents API 落一个文件把 main 撑起来
        info = call(sess, h, "GET", f"{API}/repos/{OWNER}/{REPO}")
        print("空仓库，默认分支", info.get("default_branch"))
        seed = open(os.path.join(ROOT, "README.md"), "rb").read()
        r2 = sess.put(f"{API}/repos/{OWNER}/{REPO}/contents/README.md", headers=h, timeout=90,
                      json={"message": "init", "content": base64.b64encode(seed).decode()})
        if r2.status_code >= 400:
            sys.exit(f"初始化失败 {r2.status_code} {r2.text[:300]}")
        print("已用 README 初始化主干")
        ref = sess.get(f"{API}/repos/{OWNER}/{REPO}/git/ref/heads/main", headers=h, timeout=60)
        parent = ref.json()["object"]["sha"]
        c = call(sess, h, "GET", f"{API}/repos/{OWNER}/{REPO}/git/commits/{parent}")
        base_tree = c["tree"]["sha"]
        print("初始 head", parent[:8])

    # 2) 逐文件建 blob
    entries = []
    files = collect()
    for rel, full in files:
        data = open(full, "rb").read()
        blob = call(sess, h, "POST", f"{API}/repos/{OWNER}/{REPO}/git/blobs",
                    json={"content": base64.b64encode(data).decode(), "encoding": "base64"})
        entries.append({"path": rel, "mode": "100644", "type": "blob", "sha": blob["sha"]})
    print(f"{len(entries)} 个文件已上传为 blob")

    # 3) tree / commit
    tree_body = {"tree": entries}
    if base_tree:
        tree_body["base_tree"] = base_tree
    tree = call(sess, h, "POST", f"{API}/repos/{OWNER}/{REPO}/git/trees", json=tree_body)

    msg = f"v{a.name} {a.notes}".strip() if a.name else "sync"
    commit_body = {"message": msg, "tree": tree["sha"]}
    if parent:
        commit_body["parents"] = [parent]
    commit = call(sess, h, "POST", f"{API}/repos/{OWNER}/{REPO}/git/commits", json=commit_body)
    print("commit", commit["sha"][:8])

    if parent:
        call(sess, h, "PATCH", f"{API}/repos/{OWNER}/{REPO}/git/refs/heads/main",
             json={"sha": commit["sha"], "force": True})
    else:
        call(sess, h, "POST", f"{API}/repos/{OWNER}/{REPO}/git/refs",
             json={"ref": "refs/heads/main", "sha": commit["sha"]})
        # 空仓库建完分支后把默认分支指过去
        sess.patch(f"{API}/repos/{OWNER}/{REPO}", headers=h,
                   json={"default_branch": "main"}, timeout=30)
    print("main ->", commit["sha"][:8])

    # 4) tag + release
    if a.name and not a.no_release:
        tag = f"v{a.name}"
        sess.post(f"{API}/repos/{OWNER}/{REPO}/git/refs", headers=h,
                  json={"ref": f"refs/tags/{tag}", "sha": commit["sha"]}, timeout=30)
        rel = sess.post(f"{API}/repos/{OWNER}/{REPO}/releases", headers=h, timeout=30,
                        json={"tag_name": tag, "name": tag,
                              "body": a.notes or "", "target_commitish": "main"})
        if rel.status_code >= 400:
            print("release 已存在或创建失败:", rel.status_code, rel.text[:200])
        else:
            rid = rel.json()["id"]
            print("release", rel.json()["html_url"])
            if a.apk:
                fn = os.path.basename(a.apk)
                # uploads.github.com 这条链路时常 502，失败不影响仓库里的 apk/ 和清单
                try:
                    up = sess.post(
                        f"https://uploads.github.com/repos/{OWNER}/{REPO}/releases/{rid}/assets",
                        headers={**h, "Content-Type": "application/vnd.android.package-archive"},
                        params={"name": fn}, data=open(a.apk, "rb").read(), timeout=180)
                    print("资产上传", up.status_code)
                except Exception as e:
                    print("资产上传失败（不影响 App 更新，仓库 apk/ 里已有）:", type(e).__name__)

    for p in ([a.apk] if a.apk else []) + ["version.json"]:
        u = f"https://purge.jsdelivr.net/gh/{OWNER}/{REPO}@main/{p}"
        try:
            rr = sess.get(u, headers={"User-Agent": "dido-arcade-sync"}, timeout=40)
            print("purge", p, rr.status_code)
        except Exception:
            print("purge 跳过", p)

    print("\n下载直链：", vj["url"])
    print("CDN 清单：", f"{CDN}/version.json")
    print("清缓存：", f"https://purge.jsdelivr.net/gh/{OWNER}/{REPO}@main/version.json")


if __name__ == "__main__":
    main()
