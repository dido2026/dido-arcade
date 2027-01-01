package com.dido.arcade;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebViewClient;

/**
 * 地豆条游戏屋：一个只装 index.html 的 WebView 壳。
 * 页面里所有游戏各自跑在 iframe.srcdoc 中，壳只负责返回键与加载。
 * v1.2 起状态栏常驻（不再全屏隐藏），只把底色刷成大厅的奶油色。
 */
public class MainActivity extends Activity {

    /**
     * 不直接用 file:///android_asset：file 协议在部分 WebView 上拿不到 localStorage，
     * 存档会变成一次性的。这里用一个虚拟 https 域名，由 shouldInterceptRequest 直接喂
     * assets 里的字节，origin 正常，存档、iframe 同源策略都跟网页版一致。
     */
    private static final String HOST = "https://appassets.androidplatform.net/";
    private static final String START_URL = HOST + "index.html";

    /** 大厅底色，状态栏/导航栏跟着它走，看起来是一整块。 */
    private static final String BAR_COLOR = "#FFF6EC";

    /** 在游戏里（大厅的播放层打开）就返回 true 值，壳据此决定“回大厅”还是“退到后台”。 */
    private static final String JS_IN_GAME =
            "(function(){try{var p=document.getElementById('player');" +
            "return (p&&p.classList.contains('on'))?'game':'home';}catch(e){return 'home';}})()";

    /** 等价于用户点大厅左上角那个「大厅」按钮。 */
    private static final String JS_BACK =
            "(function(){var b=document.getElementById('back');if(b)b.click();})()";

    private WebView web;
    private boolean fellBack = false;

    /* ===== App 内直接下载更新（v2.7 起不再跳浏览器） ===== */
    private final java.util.concurrent.atomic.AtomicBoolean dlBusy =
            new java.util.concurrent.atomic.AtomicBoolean(false);
    private volatile int dlPct = 0;
    private volatile boolean waitingPerm = false;      // 正等用户去系统设置里放开「安装未知应用」
    private volatile String pendingUpdateUrl = null;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        setupSystemBars();

        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor(BAR_COLOR));
        web.setOverScrollMode(View.OVER_SCROLL_NEVER);
        web.setVerticalScrollBarEnabled(false);
        web.setHorizontalScrollBarEnabled(false);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
        s.setSupportZoom(false);
        s.setBuiltInZoomControls(false);
        s.setDisplayZoomControls(false);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setTextZoom(100);
        if (Build.VERSION.SDK_INT >= 21) {
            s.setMixedContentMode(WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE);
        }

        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
                return intercept(req.getUrl());
            }

            @SuppressWarnings("deprecation")
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, String url) {
                return intercept(Uri.parse(url));
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest req,
                                        WebResourceError err) {
                if (req.isForMainFrame()) fallbackToFile();
            }

            @SuppressWarnings("deprecation")
            @Override
            public void onReceivedError(WebView view, int code, String desc, String url) {
                fallbackToFile();
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                return handleUrl(req.getUrl());
            }

            @SuppressWarnings("deprecation")
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return handleUrl(Uri.parse(url));
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                // 告诉页面“我在 App 里”，页面据此改用 dido:// 交给系统浏览器下载
                view.evaluateJavascript("window.__ARCADE_APP__=1;", null);
            }
        });
        web.setWebChromeClient(new WebChromeClient());
        // 页面里的「分享」按钮通过这个通道唤起系统分享面板
        web.addJavascriptInterface(new Bridge(), "Arcade");
        web.loadUrl(START_URL);
        setContentView(web);
    }

    /**
     * 状态栏固定在顶部常显：不隐藏、也不做边到边，页面从状态栏下方开始。
     * 只把底色刷成奶油色、图标刷成深色，看着跟大厅连成一片。
     */
    private void setupSystemBars() {
        Window win = getWindow();
        if (Build.VERSION.SDK_INT >= 21) {
            win.addFlags(WindowManager.LayoutParams.FLAG_DRAWS_SYSTEM_BAR_BACKGROUNDS);
            win.clearFlags(WindowManager.LayoutParams.FLAG_TRANSLUCENT_STATUS
                    | WindowManager.LayoutParams.FLAG_TRANSLUCENT_NAVIGATION);
            win.setStatusBarColor(Color.parseColor(BAR_COLOR));
            win.setNavigationBarColor(Color.parseColor(BAR_COLOR));
        }
        int ui = 0;
        if (Build.VERSION.SDK_INT >= 23) ui |= View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
        if (Build.VERSION.SDK_INT >= 26) ui |= View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
        if (ui != 0) win.getDecorView().setSystemUiVisibility(ui);

        // 明确要求“内容让开系统栏”，防止个别机型默认铺满到状态栏底下
        if (Build.VERSION.SDK_INT >= 30) {
            win.setDecorFitsSystemWindows(true);
        }
    }


    /**
     * 页面里的外跳：dido://download?u=... 由本应用自己下载并安装（v2.7 起不再交浏览器），
     * 普通 http(s) 外链仍交给外部应用处理，WebView 自己不导航。
     */
    private boolean handleUrl(Uri uri) {
        if (uri == null) return false;
        String s = uri.toString();
        if (s.startsWith(HOST)) return false;
        String scheme = uri.getScheme() == null ? "" : uri.getScheme();
        if ("dido".equals(scheme)) {
            String u = uri.getQueryParameter("u");
            if (u != null && u.length() > 0) startUpdateDownload(u);
            return true;
        }
        if ("http".equals(scheme) || "https".equals(scheme)) {
            openExternal(uri);
            return true;
        }
        return false;
    }

    private void openExternal(Uri uri) {
        try {
            Intent i = new Intent(Intent.ACTION_VIEW, uri);
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(i);
        } catch (Exception e) {
            // 机器上没装浏览器：忽略，页面提示已经给过了
        }
    }

    /* ===================== 应用内下载更新 + 调起安装 ===================== */

    /** 页面回调：进度与结果都写回页脚那个「检查更新」按钮。 */
    private void jsEval(final String js) {
        runOnUiThread(new Runnable() {
            @Override
            public void run() {
                if (web == null) return;
                try { web.evaluateJavascript(js, null); } catch (Exception e) {}
            }
        });
    }

    private void jsProg(final int pct) {
        jsEval("window.__onUpdProg&&window.__onUpdProg(" + pct + ")");
    }

    private void jsMsg(final boolean ok, final String msg) {
        String m = msg == null ? "" : msg.replace("\\", "").replace("'", "");
        jsEval("window.__onUpdMsg&&window.__onUpdMsg(" + (ok ? "true" : "false") + ",'" + m + "')");
    }

    /** 有安装权限就直接开下；Android 8+ 没权限先去系统设置要一下。 */
    private void startUpdateDownload(final String rawUrl) {
        if (rawUrl == null) return;
        final String url = rawUrl.trim();
        if (!(url.startsWith("https://") || url.startsWith("http://"))) {
            jsMsg(false, "地址不对");
            return;
        }
        if (!dlBusy.compareAndSet(false, true)) { jsProg(dlPct); return; }

        if (Build.VERSION.SDK_INT >= 26) {
            boolean okPerm;
            try { okPerm = getPackageManager().canRequestPackageInstalls(); }
            catch (Exception e) { okPerm = true; }
            if (!okPerm) {
                dlBusy.set(false);
                pendingUpdateUrl = url;
                waitingPerm = true;
                try {
                    Intent i = new Intent(
                            android.provider.Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                            Uri.parse("package:" + getPackageName()));
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception e) {
                    waitingPerm = false;
                    pendingUpdateUrl = null;
                    jsMsg(false, "需要允许安装");
                }
                return;
            }
        }

        dlPct = 0;
        jsProg(0);
        Thread t = new Thread(new Runnable() {
            @Override
            public void run() { runDownload(url); }
        });
        t.setDaemon(true);
        t.start();
    }

    /** 后台线程：跟随重定向把 APK 下到 cache 目录，边下边报进度。 */
    private void runDownload(String url) {
        final java.io.File tmp = new java.io.File(getCacheDir(), "update.apk.tmp");
        final java.io.File out = new java.io.File(getCacheDir(), "update.apk");
        java.net.HttpURLConnection c = null;
        java.io.InputStream in = null;
        java.io.FileOutputStream fo = null;
        try {
            String cur = url;
            int code = 0;
            for (int hop = 0; hop < 6; hop++) {
                java.net.URL u = new java.net.URL(cur);
                c = (java.net.HttpURLConnection) u.openConnection();
                c.setInstanceFollowRedirects(false);
                c.setConnectTimeout(15000);
                c.setReadTimeout(30000);
                c.setRequestProperty("User-Agent", "DidoArcade-Android");
                c.setRequestProperty("Accept", "*/*");
                code = c.getResponseCode();
                if (code == 301 || code == 302 || code == 303 || code == 307 || code == 308) {
                    String loc = c.getHeaderField("Location");
                    c.disconnect();
                    c = null;
                    if (loc == null) break;
                    cur = new java.net.URL(u, loc).toString();
                    continue;
                }
                break;
            }
            if (c == null || code != 200) throw new java.io.IOException("http " + code);

            long total = -1;
            try { total = c.getContentLength(); } catch (Exception e) {}
            in = c.getInputStream();
            fo = new java.io.FileOutputStream(tmp);
            byte[] buf = new byte[16384];
            long done = 0;
            int lastPct = -1;
            int n;
            while ((n = in.read(buf)) > 0) {
                fo.write(buf, 0, n);
                done += n;
                if (total > 0) {
                    int pct = (int) (done * 100 / total);
                    if (pct > 100) pct = 100;
                    if (pct > lastPct) {
                        lastPct = pct;
                        dlPct = pct;
                        jsProg(pct);
                    }
                }
            }
            fo.flush();
            fo.close();
            fo = null;
            in.close();
            in = null;
            if (done <= 0) throw new java.io.IOException("empty");

            if (out.exists()) out.delete();
            if (!tmp.renameTo(out)) throw new java.io.IOException("rename");
            tmp.delete();

            // APK 就是个 zip，头两字节必须是 PK，挡住下到一半或下到错误页的情况
            java.io.RandomAccessFile raf = new java.io.RandomAccessFile(out, "r");
            int b0 = raf.read(), b1 = raf.read();
            raf.close();
            if (b0 != 'P' || b1 != 'K') throw new java.io.IOException("not apk");

            dlBusy.set(false);
            dlPct = 100;
            jsProg(100);
            jsMsg(true, null);
            installApk(out);
        } catch (Exception e) {
            try { if (fo != null) fo.close(); } catch (Exception ignored) {}
            try { if (in != null) in.close(); } catch (Exception ignored) {}
            if (c != null) c.disconnect();
            tmp.delete();
            dlBusy.set(false);
            jsMsg(false, "下载失败");
        }
    }

    /** 用我们自己的 ContentProvider 把 cache 里的 APK 交给系统安装器。 */
    private void installApk(java.io.File f) {
        try {
            Intent i = new Intent(Intent.ACTION_VIEW);
            i.setDataAndType(Uri.parse("content://com.dido.arcade.files/update.apk"),
                    "application/vnd.android.package-archive");
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK
                    | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivity(i);
        } catch (Exception e) {
            jsMsg(false, "无法安装");
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (!waitingPerm) return;
        waitingPerm = false;
        boolean ok = false;
        if (Build.VERSION.SDK_INT < 26) {
            ok = true;
        } else {
            try { ok = getPackageManager().canRequestPackageInstalls(); }
            catch (Exception e) { ok = true; }
        }
        String u = pendingUpdateUrl;
        pendingUpdateUrl = null;
        if (ok && u != null) {
            startUpdateDownload(u);        // 用户放开了权限，回来接着下
        } else {
            jsMsg(false, "需要允许安装");
        }
    }

    /**
     * 页面里点「分享」时调用：把标题和文案交给系统分享面板，
     * 用户在面板里自己选微信、QQ、短信还是别的。
     * 只暴露这一个方法，且页面来自本地 assets，不存在被外部页面注入的风险。
     */
    private class Bridge {
        /** 页面检查到新版后调用：由应用自己下载 APK 并唤起安装，全程不出应用。 */
        @android.webkit.JavascriptInterface
        public void downloadUpdate(final String url) {
            runOnUiThread(new Runnable() {
                @Override
                public void run() { startUpdateDownload(url); }
            });
        }

        @android.webkit.JavascriptInterface
        public void share(final String title, final String text) {
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    try {
                        Intent i = new Intent(Intent.ACTION_SEND);
                        i.setType("text/plain");
                        i.putExtra(Intent.EXTRA_SUBJECT, title == null ? "" : title);
                        i.putExtra(Intent.EXTRA_TEXT, text == null ? "" : text);
                        startActivity(Intent.createChooser(i, "分享"));
                    } catch (Exception e) {
                        // 没有可用的分享目标：忽略，页面上的链接还能手动复制
                    }
                }
            });
        }
    }

    /** 虚拟域名下的所有请求都直接读 assets，不外网。 */
    private WebResourceResponse intercept(Uri uri) {
        if (uri == null || !uri.toString().startsWith(HOST)) return null;
        try {
            java.io.InputStream in = getAssets().open("index.html");
            java.util.Map<String, String> headers = new java.util.HashMap<>();
            headers.put("Cache-Control", "no-store");
            return new WebResourceResponse("text/html", "utf-8", 200, "OK", headers, in);
        } catch (Exception e) {
            return null;
        }
    }

    /** 万一路由没接住，退回 file:// 加载：页面照常能玩，只是存档可能不落盘。 */
    private void fallbackToFile() {
        if (fellBack || web == null) return;
        fellBack = true;
        web.loadUrl("file:///android_asset/index.html");
    }

    @Override
    public void onBackPressed() {
        if (web == null) {
            super.onBackPressed();
            return;
        }
        web.evaluateJavascript(JS_IN_GAME, new ValueCallback<String>() {
            @Override
            public void onReceiveValue(String value) {
                if (value != null && value.contains("game")) {
                    web.evaluateJavascript(JS_BACK, null);
                } else {
                    // 大厅里按返回：退到后台，不销毁页面（下次打开还在原处）
                    moveTaskToBack(true);
                }
            }
        });
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            web.setWebChromeClient(null);
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }
}
