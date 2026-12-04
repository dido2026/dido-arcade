# 游戏屋

一个自用的小游戏合集：十款单文件 HTML 游戏装进一个 Android 壳里，打开就玩，不用登录、不联网也能玩。

- 包名 `com.dido.arcade`，最低 Android 5.0，适配竖屏与横屏
- 大厅 + 十款游戏，游戏之间互不干扰，各自的存档独立
- 自带更新检查：打开时静默看一次，大厅底部也能手动点

## 下载

最新版见 [Releases](../../releases/latest)，或直接取仓库里的 APK：

```
apk/dido-arcade-v2.0.apk
```

装过一次之后，后续新版本可以在 App 里检查并下载，覆盖安装不会丢存档。

## 版本记录

| 版本 | code | 内容 |
|---|---|---|
| 2.0 | 11 | 新增检查更新（静默 + 手动），加联网权限 |
| 1.9 | 10 | 新增糖果方块 |
| 1.8 | 9 | 汉诺塔同步上游（圆盘凸点、自动完成） |
| 1.7 | 8 | 接入舒尔特方格 / 霓虹打砖块 / 汉诺塔 |
| 1.6 | 7 | 汉诺塔接入 |
| 1.5 | 6 | 应用名调整 |
| 1.4 | 5 | 华容道副标题移到标题上方 |
| 1.3 | 4 | 改名「游戏屋」，修复华容道副标题被隐藏 |
| 1.2 | 3 | 新图标、数独浅色、状态栏常驻、华容道顶部改版 |

## 更新是怎么工作的

`version.json` 是版本清单，App 只认里面的 `versionCode`：

```json
{
  "versionCode": 11,
  "versionName": "2.0",
  "url": "https://cdn.jsdelivr.net/gh/dido2026/dido-arcade@main/apk/dido-arcade-v2.0.apk",
  "notes": "这一版改了什么"
}
```

App 端依次尝试两个地址（前者失败换后者，单次 6 秒超时）：

1. `https://cdn.jsdelivr.net/gh/dido2026/dido-arcade@main/version.json`
2. `https://raw.githubusercontent.com/dido2026/dido-arcade/main/version.json`

远端 `versionCode` 比本地大就弹提示；点「去下载」交给系统浏览器下载 APK，安装时覆盖即可。同一个版本提示过一次就不再打扰。

> jsDelivr 对 `@main` 有缓存，发布新版本后需要 purge 一次：`https://purge.jsdelivr.net/gh/dido2026/dido-arcade@main/version.json`。APK 文件名里带版本号，不会撞缓存。

## 目录

```
apk/                    打包好的 APK
version.json            版本清单（App 读这个）
src/web/template.html   大厅页面模板
src/web/build.py        把大厅与十款游戏打包成单文件 HTML
src/web/patches.py      每款游戏的少量适配补丁（只加大厅按钮等，不改玩法）
src/web/games/          十款游戏的原始单文件
src/android/            Android 壳工程（清单、Java、资源、打包脚本）
```

## 自己构建

网页部分：

```bash
cd src/web
python3 build.py          # 输出单文件 HTML
```

APK 部分（需要 Android build-tools 与 android.jar）：

```bash
cd src/android
bash build_apk.sh
```

签名用的 keystore 不在仓库里，需要单独保存——它是覆盖安装的关键，丢了就只能卸载重装。

## 说明

- 游戏本身不改动玩法和视觉，只在大厅加了返回按钮，并对少数页面的标题位置做了避让。
- 十款游戏：速算24点、玩转咖啡2048、挑战数独、数字华容道、三国华容道、扫雷、舒尔特方格、霓虹打砖块、汉诺塔、糖果方块。
