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
     * 页面里只有两类外跳：dido://download?u=... 用来把 APK 下载交给系统浏览器，
     * 以及普通 http(s) 外链。两者都交给外部应用处理，WebView 自己不导航。
     */
    private boolean handleUrl(Uri uri) {
        if (uri == null) return false;
        String s = uri.toString();
        if (s.startsWith(HOST)) return false;
        String scheme = uri.getScheme() == null ? "" : uri.getScheme();
        if ("dido".equals(scheme)) {
            String u = uri.getQueryParameter("u");
            if (u != null && u.length() > 0) openExternal(Uri.parse(u));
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

    /**
     * 页面里点「分享」时调用：把标题和文案交给系统分享面板，
     * 用户在面板里自己选微信、QQ、短信还是别的。
     * 只暴露这一个方法，且页面来自本地 assets，不存在被外部页面注入的风险。
     */
    private class Bridge {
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
