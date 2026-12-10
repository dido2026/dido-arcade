#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gh_publish.py —— 通用 GitHub 发布器（给自用的一堆小 App / 网页用）

一条命令把某个目录推到仓库，顺手更新版本清单、打 tag、发 Release、清 CDN 缓存。
每个项目一个仓库，各自一份 version.json，互不影响。

用法：
  # 1) 发游戏屋（已存在的仓库，全量同步 + 发版）
  GH_TOKEN=xxx python3 gh_publish.py \
      --repo dido-arcade --dir /tmp/repo \
      --apk apk/dido-arcade-v2.4.apk --code 15 --name 2.4 \
      --notes "首页字体统一，页脚并列版本号与检查更新"

  # 2) 第一次发一个新项目（自动建仓库）
  GH_TOKEN=xxx python3 gh_publish.py \
      --repo my-new-app --create --dir ./my-new-app \
      --apk dist/app-v1.0.apk --code 1 --name 1.0 --notes "首个版本"

  # 3) 只同步源码，不发版、不动清单
  GH_TOKEN=xxx python3 gh_publish.py --repo my-new-app --dir ./my-new-app --no-release --no-manifest

  # 4) 先看看会发生什么，不写任何东西
  GH_TOKEN=xxx python3 gh_publish.py --repo dido-arcade --dir /tmp/repo \
      --apk apk/dido-arcade-v2.4.apk --code 15 --name 2.4 --dry-run

约定：
  - 清单默认 <dir>/version.json，字段 versionCode / versionName / url / notes / publishedAt
  - url 默认指向 gh-proxy 转发的 raw（实时、不吃 CDN 缓存）
  - 发布后自动 purge jsDelivr 上这两条路径
"""

from __future__ import annotations

import argparse
import base64
import datetime
import json
import os
import socket
import sys

import urllib3.util.connection as u3

u3.allowed_gai_family = lambda: socket.AF_INET      # 部分链路 IPv6 不通，强制 v4

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

CA = "/etc/ssl/certs/ca-certificates.crt"           # 系统 CA 更全，certifi 有时缺
API = "https://api.github.com"
SKIP_DIRS = {".git", "__pycache__", ".idea", "node_modules"}
SKIP_FILES = {".DS_Store", ".gitignore"}
SKIP_EXT = (".keystore", ".jks", ".idsig", ".pyc")
MAX_FILE = 95 * 1024 * 1024                          # GitHub 单文件硬限 100MB


TOKEN_FILE = os.path.expanduser("~/.config/gh-publish/token")


def _token() -> str:
    """优先环境变量，其次本地配置文件（0600）。"""
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not tok and os.path.exists(TOKEN_FILE):
        tok = open(TOKEN_FILE, encoding="utf-8").read().strip()
    return tok


def session() -> tuple[requests.Session, dict, str]:
    tok = _token()
    if not tok:
        sys.exit(f"缺少 token：设置 GH_TOKEN 环境变量，或写入 {TOKEN_FILE}")
    h = {
        "Authorization": f"Bearer {tok}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "gh-publish",
    }
    s = requests.Session()
    s.verify = CA
    retry = Retry(total=4, backoff_factor=1.5,
                  status_forcelist=(500, 502, 503, 504),
                  allowed_methods=frozenset(["GET", "POST", "PATCH", "PUT"]))
    s.mount("https://", HTTPAdapter(max_retries=retry))
    return s, h, tok


def call(s, h, method, url, **kw):
    kw.setdefault("timeout", 60)
    r = s.request(method, url, headers=h, **kw)
    if r.status_code >= 400:
        sys.exit(f"{method} {url} -> {r.status_code}\n{r.text[:600]}")
    return r.json() if r.text else {}


def collect(root: str) -> list[tuple[str, str]]:
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            if fn in SKIP_FILES or fn.endswith(SKIP_EXT):
                continue
            full = os.path.join(dirpath, fn)
            size = os.path.getsize(full)
            if size > MAX_FILE:
                sys.exit(f"文件过大，GitHub 拒收：{full} ({size/1024/1024:.0f} MB)")
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            out.append((rel, full))
    return sorted(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="仓库名，如 dido-arcade")
    ap.add_argument("--owner", help="账号，默认取 token 对应账号")
    ap.add_argument("--dir", required=True, help="要推送的本地目录")
    ap.add_argument("--create", action="store_true", help="仓库不存在时自动创建")
    ap.add_argument("--private", action="store_true", help="新仓库设为私有")
    ap.add_argument("--create-readme", action="store_true",
                    help="空仓库时用 README.md 初始化（默认会自动做）")
    ap.add_argument("--apk", help="要发布的安装包/文件，相对 --dir 的路径")
    ap.add_argument("--code", type=int, help="versionCode")
    ap.add_argument("--name", help="versionName，如 2.4")
    ap.add_argument("--notes", default="", help="更新说明")
    ap.add_argument("--manifest", default="version.json", help="清单路径，相对 --dir")
    ap.add_argument("--url-base",
                    help="清单 url 的固定前缀；默认 gh-proxy + raw 主干")
    ap.add_argument("--no-release", action="store_true", help="只推代码，不打 tag/Release")
    ap.add_argument("--no-manifest", action="store_true", help="不写清单")
    ap.add_argument("--draft", action="store_true", help="Release 存为草稿")
    ap.add_argument("--dry-run", action="store_true", help="只打印计划，不写远端")
    a = ap.parse_args()

    root = os.path.abspath(a.dir)
    if not os.path.isdir(root):
        sys.exit(f"目录不存在：{root}")

    s, h, tok = session()

    owner = a.owner
    if not owner:
        owner = call(s, h, "GET", f"{API}/user")["login"]

    raw_base = (a.url_base or
                f"https://gh-proxy.com/https://raw.githubusercontent.com/{owner}/{a.repo}/main")
    cdn_base = f"https://cdn.jsdelivr.net/gh/{owner}/{a.repo}@main"

    # ---------- 清单 ----------
    mpath = os.path.join(root, a.manifest)
    man = {}
    if os.path.exists(mpath):
        man = json.load(open(mpath, encoding="utf-8"))
    if not a.no_manifest:
        if a.code is not None:
            man["versionCode"] = a.code
        if a.name:
            man["versionName"] = a.name
        if a.apk:
            man["url"] = f"{raw_base}/{a.apk}"
        if a.notes:
            man["notes"] = a.notes
        man["publishedAt"] = datetime.date.today().isoformat()

    files = collect(root)

    # ---------- 目标仓库状态 ----------
    info = s.get(f"{API}/repos/{owner}/{a.repo}", headers=h, timeout=30)
    exists = info.status_code == 200
    if not exists and not a.create:
        sys.exit(f"仓库 {owner}/{a.repo} 不存在，加 --create 让它自动建")

    print(f"目标      {owner}/{a.repo}  {'已存在' if exists else '将新建'}")
    print(f"目录      {root}")
    print(f"文件      {len(files)} 个，共 {sum(os.path.getsize(f) for _, f in files)/1024:.0f} KB")
    if not a.no_manifest:
        print("清单      " + json.dumps(man, ensure_ascii=False))
    if a.dry_run:
        for rel, _ in files:
            print("  +", rel)
        print("\n[dry-run] 未写入任何远端内容")
        return

    # 本地清单先落盘，保证仓库里与远端一致
    if not a.no_manifest:
        os.makedirs(os.path.dirname(mpath) or ".", exist_ok=True)
        open(mpath, "w", encoding="utf-8").write(
            json.dumps(man, ensure_ascii=False, indent=2) + "\n")
        files = collect(root)

    # ---------- 建仓库 ----------
    if not exists:
        body = {"name": a.repo, "private": a.private, "auto_init": False,
                "description": a.notes or ""}
        call(s, h, "POST", f"{API}/user/repos", json=body)
        print("已创建仓库")
        info = s.get(f"{API}/repos/{owner}/{a.repo}", headers=h, timeout=30)

    # ---------- 现有分支 ----------
    parent = base_tree = None
    ref = s.get(f"{API}/repos/{owner}/{a.repo}/git/ref/heads/main", headers=h, timeout=30)
    if ref.status_code == 200:
        parent = ref.json()["object"]["sha"]
        base_tree = call(s, h, "GET", f"{API}/repos/{owner}/{a.repo}/git/commits/{parent}")["tree"]["sha"]
        print("现有 head", parent[:8])
    else:
        # 空仓库不能直接建 blob，先用 Contents API 落一个文件撑起 main
        seed = f"# {a.repo}\n\n{a.notes}\n".encode()
        r2 = s.put(f"{API}/repos/{owner}/{a.repo}/contents/README.md", headers=h, timeout=90,
                   json={"message": "init", "content": base64.b64encode(seed).decode()})
        if r2.status_code >= 400:
            sys.exit(f"初始化失败 {r2.status_code} {r2.text[:300]}")
        parent = s.get(f"{API}/repos/{owner}/{a.repo}/git/ref/heads/main",
                       headers=h, timeout=60).json()["object"]["sha"]
        base_tree = call(s, h, "GET", f"{API}/repos/{owner}/{a.repo}/git/commits/{parent}")["tree"]["sha"]
        print("空仓库，已用 README 初始化")

    # ---------- 逐文件建 blob ----------
    entries = []
    for rel, full in files:
        data = open(full, "rb").read()
        blob = call(s, h, "POST", f"{API}/repos/{owner}/{a.repo}/git/blobs",
                    json={"content": base64.b64encode(data).decode(), "encoding": "base64"})
        entries.append({"path": rel, "mode": "100644", "type": "blob", "sha": blob["sha"]})
    print(f"{len(entries)} 个文件已上传为 blob")

    # ---------- tree / commit ----------
    tree = call(s, h, "POST", f"{API}/repos/{owner}/{a.repo}/git/trees",
                json={"tree": entries, "base_tree": base_tree})
    msg = f"v{a.name} {a.notes}".strip() if a.name else (a.notes or "sync")
    commit = call(s, h, "POST", f"{API}/repos/{owner}/{a.repo}/git/commits",
                  json={"message": msg, "tree": tree["sha"], "parents": [parent]})
    call(s, h, "PATCH", f"{API}/repos/{owner}/{a.repo}/git/refs/heads/main",
         json={"sha": commit["sha"], "force": True})
    print("main ->", commit["sha"][:8], "|", msg[:40])

    # ---------- tag + Release ----------
    if a.name and not a.no_release:
        tag = f"v{a.name}"
        s.post(f"{API}/repos/{owner}/{a.repo}/git/refs", headers=h,
               json={"ref": f"refs/tags/{tag}", "sha": commit["sha"]}, timeout=30)

        rel = s.get(f"{API}/repos/{owner}/{a.repo}/releases/tags/{tag}", headers=h, timeout=30)
        if rel.status_code == 200:
            rid = rel.json()["id"]
            print("Release 已存在，复用", tag)
        else:
            r3 = s.post(f"{API}/repos/{owner}/{a.repo}/releases", headers=h, timeout=30,
                        json={"tag_name": tag, "name": tag, "body": a.notes or "",
                              "draft": a.draft, "target_commitish": "main"})
            if r3.status_code >= 400:
                print("Release 创建失败:", r3.status_code, r3.text[:200])
                rid = None
            else:
                rid = r3.json()["id"]
                print("Release", r3.json()["html_url"])

        if rid and a.apk:
            fn = os.path.basename(a.apk)
            try:
                up = s.post(
                    f"https://uploads.github.com/repos/{owner}/{a.repo}/releases/{rid}/assets",
                    headers={**h, "Content-Type": "application/vnd.android.package-archive"},
                    params={"name": fn}, data=open(os.path.join(root, a.apk), "rb").read(),
                    timeout=180)
                print("资产上传", up.status_code)
            except Exception as e:
                # uploads.github.com 偶发 502，失败不影响清单与仓库里的文件
                print("资产上传失败（不影响下载，仓库里已有该文件）:", type(e).__name__)

    # ---------- 清缓存 ----------
    for p in ([a.apk] if a.apk else []) + ([a.manifest] if not a.no_manifest else []):
        try:
            rr = s.get(f"https://purge.jsdelivr.net/gh/{owner}/{a.repo}@main/{p}",
                       headers={"User-Agent": "gh-publish"}, timeout=40)
            print("purge", p, rr.status_code)
        except Exception:
            print("purge 跳过", p)

    print(f"\n仓库    https://github.com/{owner}/{a.repo}")
    if not a.no_manifest:
        print("清单    " + f"{cdn_base}/{a.manifest}")
        print("直链    " + man.get("url", "-"))


if __name__ == "__main__":
    main()
