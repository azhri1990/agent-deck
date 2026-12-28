package deck.agent.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.DownloadManager;
import android.Manifest;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.provider.MediaStore;
import android.text.InputType;
import android.view.Menu;
import android.view.MenuItem;
import android.view.View;
import android.webkit.CookieManager;
import android.webkit.DownloadListener;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.Button;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

import java.io.OutputStream;

/**
 * JARVIS Android shell.
 *
 * A native WebView wrapper around the JARVIS local/LAN control plane.
 * Rewired for: configurable server URL, upload/download bridge, resilient
 * error/retry UX, and a dark deck-themed shell.
 */
public class MainActivity extends Activity {
    private static final String PREFS = "deck";
    private static final String KEY_URL = "server_url";
    private static final String DEFAULT_URL = "http://127.0.0.1:8099/";
    private static final int FILE_REQ = 42;
    private static final int MIC_REQ = 43;
    private static final int MIC_FEED_REQ = 44;

    private WebView web;
    private ProgressBar progress;
    private TextView statusBar;
    private final TextView[] actionButtons = new TextView[6];
    private ValueCallback<Uri[]> filePathCallback;
    private String currentUrl = DEFAULT_URL;
    private int retryDelayMs = 3000;
    private final long appStartMs = System.currentTimeMillis();
    private String currentPageTitle = "";
    private long lastBackMs = 0;
    private PermissionRequest pendingWebPermissionRequest;
    private final Handler healthHandler = new Handler(Looper.getMainLooper());
    private final Runnable healthTick = new Runnable() {
        @Override public void run() {
            checkHealthAsync(true);
            healthHandler.postDelayed(this, Math.max(8000, Math.min(retryDelayMs, 30000)));
        }
    };

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.parseColor("#0B1220"));

        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#0B1220"));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setLoadsImagesAutomatically(true);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE);
        s.setSupportZoom(false);
        s.setBuiltInZoomControls(false);
        s.setDisplayZoomControls(false);
        String ua = s.getUserAgentString();
        if (ua == null) ua = "JARVISWebView";
        s.setUserAgentString(ua + " JARVIS-APK/0.5.0");

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                Uri u = req.getUrl();
                String scheme = u.getScheme() == null ? "" : u.getScheme();
                String host = u.getHost() == null ? "" : u.getHost();
                if ("agentdeck".equals(scheme) && "set-server".equals(host)) {
                    showUrlDialog(false);
                    return true;
                }
                if ("agentdeck".equals(scheme) && "copy-start".equals(host)) {
                    copyStartCommand();
                    return true;
                }
                if ("agentdeck".equals(scheme) && "open-termux".equals(host)) {
                    openTermux();
                    return true;
                }
                if ("agentdeck".equals(scheme) && "fix-connection".equals(host)) {
                    showFixConnectionDialog();
                    return true;
                }
                if ("agentdeck".equals(scheme) && "local-help".equals(host)) {
                    showLocalHelp();
                    return true;
                }
                if ("agentdeck".equals(scheme) && "local-diagnostics".equals(host)) {
                    showLocalDiagnosticsPage();
                    return true;
                }
                if ("agentdeck".equals(scheme) && "copy-diagnostics".equals(host)) {
                    copyLocalDiagnosticsSnapshot();
                    return true;
                }
                if ("agentdeck".equals(scheme) && "quick-actions".equals(host)) {
                    showQuickActions();
                    return true;
                }
                if ("agentdeck".equals(scheme) && "share-diagnostics".equals(host)) {
                    shareLocalDiagnosticsSnapshot();
                    return true;
                }
                if ("agentdeck".equals(scheme) && "selfheal-last".equals(host)) {
                    web.loadUrl(normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL)) + "api/selfheal/last");
                    return true;
                }
                if ("agentdeck".equals(scheme) && "recheck-health".equals(host)) {
                    checkHealthAsync(true);
                    Toast.makeText(MainActivity.this, "Rechecking health...", Toast.LENGTH_SHORT).show();
                    return true;
                }
                if (isDeckHost(host)) {
                    return false;
                }
                if ("http".equals(scheme) || "https".equals(scheme)) {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, u));
                    } catch (Exception ignored) {
                        return false;
                    }
                    return true;
                }
                return true;
            }

            @Override
            public void onPageStarted(WebView view, String url, Bitmap favicon) {
                currentUrl = url;
                progress.setVisibility(View.VISIBLE);
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                currentUrl = url;
                if (view != null && view.getTitle() != null) currentPageTitle = view.getTitle();
                progress.setVisibility(View.GONE);
                if (url != null && !url.startsWith("data:")) {
                    setStatus("Loaded. Checking server health...", "#B7C7DD");
                    checkHealthAsync(true);
                }
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                if (req != null && req.isForMainFrame()) {
                    String u = req.getUrl() == null ? currentUrl : req.getUrl().toString();
                    String msg = err == null ? "Connection failed" : String.valueOf(err.getDescription());
                    prefs().edit().putString("last_error", msg).putLong("last_error_ms", System.currentTimeMillis()).apply();
                    recordConnEvent("web_error", msg);
                    setStatus("OFFLINE/ERROR: " + msg, "#F0A36A");
                    updateActionStripState(false);
                    showErrorPage(u, msg);
                }
            }

            @Override
            public boolean onRenderProcessGone(WebView view, android.webkit.RenderProcessGoneDetail detail) {
                try {
                    if (view != null) view.destroy();
                } catch (Exception ignored) {}
                recreate();
                return true;
            }
        });

        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onProgressChanged(WebView view, int newProgress) {
                progress.setProgress(newProgress);
                progress.setVisibility(newProgress >= 100 ? View.GONE : View.VISIBLE);
            }

            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams params) {
                if (filePathCallback != null) {
                    filePathCallback.onReceiveValue(null);
                }
                filePathCallback = cb;
                try {
                    startActivityForResult(params.createIntent(), FILE_REQ);
                    return true;
                } catch (Exception e) {
                    filePathCallback = null;
                    Toast.makeText(MainActivity.this, "File chooser unavailable: " + e, Toast.LENGTH_LONG).show();
                    return false;
                }
            }

            @Override
            public void onPermissionRequest(final PermissionRequest request) {
                runOnUiThread(() -> {
                    for (String res : request.getResources()) {
                        if (PermissionRequest.RESOURCE_AUDIO_CAPTURE.equals(res)) {
                            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                                request.grant(new String[]{res});
                            } else {
                                pendingWebPermissionRequest = request;
                                requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, MIC_REQ);
                            }
                            return;
                        }
                    }
                    request.deny();
                });
            }
        });

        web.addJavascriptInterface(new DeckBridge(), "DeckNative");
        web.setDownloadListener(new DownloadListener() {
            @Override
            public void onDownloadStart(String url, String userAgent, String contentDisposition, String mimetype, long contentLength) {
                handleDownload(url, userAgent, contentDisposition, mimetype);
            }
        });

        progress = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        progress.setMax(100);
        progress.setIndeterminate(false);
        progress.setVisibility(View.GONE);

        statusBar = new TextView(this);
        statusBar.setText("Connecting to " + hostLabel(DEFAULT_URL) + "...");
        statusBar.setTextColor(Color.parseColor("#B7C7DD"));
        statusBar.setTextSize(12);
        statusBar.setBackgroundColor(Color.parseColor("#121B2A"));
        statusBar.setPadding(dp(10), dp(4), dp(10), dp(4));
        statusBar.setSingleLine(true);
        statusBar.setClickable(true);
        statusBar.setOnClickListener(v -> {
            if (web != null) web.reload();
            String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            setStatus("Checking… • " + base + " • state " + connectionStateLabel(), "#9FB3C9");
            checkHealthAsync(true);
            Toast.makeText(this, "Refreshing + rechecking health...", Toast.LENGTH_SHORT).show();
        });
        statusBar.setOnLongClickListener(v -> { showQuickActions(); return true; });

        LinearLayout actionStrip = new LinearLayout(this);
        actionStrip.setOrientation(LinearLayout.HORIZONTAL);
        actionStrip.setBackgroundColor(Color.parseColor("#101926"));
        actionStrip.setPadding(dp(4), dp(4), dp(4), dp(4));
        String[] actions = new String[]{"Home", "Health", "Docs", "Logs", "Fix", "Menu"};
        for (int i = 0; i < actions.length; i++) {
            final int idx = i;
            Button b = new Button(this);
            b.setText(actions[i]);
            b.setAllCaps(false);
            b.setTextSize(11);
            b.setTextColor(Color.parseColor("#D7E7F7"));
            b.setBackgroundColor(Color.parseColor("#182437"));
            LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(0, FrameLayout.LayoutParams.WRAP_CONTENT, 1f);
            blp.setMargins(dp(2), 0, dp(2), 0);
            b.setLayoutParams(blp);
            b.setMinHeight(dp(40));
            b.setMinimumHeight(dp(40));
            b.setPadding(dp(2), dp(6), dp(2), dp(6));
            b.setOnClickListener(v -> handleActionStrip(idx));
            b.setOnLongClickListener(v -> { handleActionStripLongPress(idx); return true; });
            actionButtons[i] = b;
            actionStrip.addView(b);
        }

        FrameLayout.LayoutParams webLp = new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT);
        webLp.topMargin = dp(24);
        webLp.bottomMargin = dp(48);
        FrameLayout.LayoutParams barLp = new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, dp(3));
        barLp.topMargin = dp(24);
        FrameLayout.LayoutParams statusLp = new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, dp(24));
        FrameLayout.LayoutParams stripLp = new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, dp(48));
        stripLp.gravity = android.view.Gravity.BOTTOM;
        root.addView(web, webLp);
        root.addView(progress, barLp);
        root.addView(statusBar, statusLp);
        root.addView(actionStrip, stripLp);
        setContentView(root);

        healthHandler.removeCallbacks(healthTick);
        healthHandler.postDelayed(healthTick, 5000);
        loadConfiguredUrl(getIntent());
    }
    private void loadConfiguredUrl(Intent intent) {
        String url = intent == null ? null : intent.getStringExtra("url");
        boolean forceServer = intent != null && intent.getBooleanExtra("force_server", false);
        if (url == null || url.trim().isEmpty()) {
            url = prefs().getString(KEY_URL, "");
        }
        if (url == null || url.trim().isEmpty()) {
            // First run: prompt for server URL so LAN/Termux setups are explicit.
            currentUrl = DEFAULT_URL;
            if (prefs().getBoolean("startup_local_help", false) && !forceServer) {
                showLocalHelp();
            }
            showUrlDialog(true);
            return;
        }
        url = normalizeUrl(url);
        currentUrl = url;
        rememberServer(url);
        if (prefs().getBoolean("startup_local_help", false) && !forceServer) {
            setStatus("Local help on startup (server: " + hostLabel(url) + ")", "#B7C7DD");
            showLocalHelp();
            return;
        }
        setStatus("Loading " + hostLabel(url) + "...", "#B7C7DD");
        web.loadUrl(url);
    }

    private String normalizeUrl(String url) {
        if (url == null) url = DEFAULT_URL;
        url = url.trim();
        if (url.isEmpty()) url = DEFAULT_URL;
        if (!url.startsWith("http://") && !url.startsWith("https://")) {
            url = "http://" + url;
        }
        try {
            Uri u = Uri.parse(url);
            String scheme = u.getScheme();
            String host = u.getHost();
            if ((!"http".equals(scheme) && !"https".equals(scheme)) || host == null || host.trim().isEmpty()) {
                return DEFAULT_URL;
            }
            String path = u.getPath();
            // If user entered only host[:port], normalize to a single trailing slash base URL.
            if (path == null || path.isEmpty() || "/".equals(path)) {
                String base = scheme + "://" + host;
                if (u.getPort() != -1) base += ":" + u.getPort();
                return base + "/";
            }
            // Preserve explicit paths/query; avoid double-slash endings.
            return url;
        } catch (Exception ignored) {
            return DEFAULT_URL;
        }
    }

    private boolean isDeckHost(String host) {
        if (host == null) return false;
        if ("127.0.0.1".equals(host) || "localhost".equals(host) || "10.0.2.2".equals(host) || host.endsWith(".local")) return true;
        if (host.startsWith("10.") || host.startsWith("192.168.")) return true;
        if (host.startsWith("172.16.") || host.startsWith("172.17.") || host.startsWith("172.18.") || host.startsWith("172.19.")
                || host.startsWith("172.2") || host.startsWith("172.30.") || host.startsWith("172.31.")) return true;
        try {
            Uri configured = Uri.parse(prefs().getString(KEY_URL, DEFAULT_URL));
            String ch = configured.getHost();
            if (ch != null && ch.equalsIgnoreCase(host)) return true;
        } catch (Exception ignored) {}
        return false;
    }

    private void showErrorPage(String url, String message) {
        String safeUrl = escapeHtml(url == null ? DEFAULT_URL : url);
        String safeMsg = escapeHtml(message == null ? "Could not connect" : message);
        long lastOk = prefs().getLong("last_health_ok_ms", 0);
        String lastVer = prefs().getString("last_health_version", "");
        String lastOkText = lastOk > 0 ? ("Last good health: " + android.text.format.DateFormat.format("yyyy-MM-dd HH:mm:ss", lastOk)
                + (lastVer == null || lastVer.isEmpty() ? "" : " (v" + escapeHtml(lastVer) + ")")) : "No successful health check recorded yet.";
        int delay = Math.max(3000, Math.min(retryDelayMs, 30000));
        retryDelayMs = Math.min(delay * 2, 30000);
        String html = "<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'>"
                + "<style>body{margin:0;font-family:sans-serif;background:#0b1220;color:#e6eef8;display:flex;min-height:100vh;align-items:center;justify-content:center;padding:24px}"
                + ".card{max-width:561px;width:100%;background:#121b2a;border:1px solid #22314a;border-radius:16px;padding:20px}"
                + "h1{margin:0 0 8px;font-size:24px;color:#60d394}p{line-height:1.5;color:#b7c7dd}"
                + "code{display:block;word-break:break-all;background:#0b1220;padding:10px;border-radius:10px;margin:12px 0;color:#e6eef8}"
                + "button,a{display:inline-block;margin:8px 8px 0 0;padding:12px 16px;border-radius:10px;border:0;font-size:15px;text-decoration:none}"
                + ".primary{background:#60d394;color:#062012}.secondary{background:#1a273a;color:#e6eef8;border:1px solid #2d405f}"
                + ".muted{font-size:13px;color:#8ea3bf}</style></head><body><div class='card'>"
                + "<h1>JARVIS offline</h1>"
                + "<p>The Android shell could not reach the JARVIS server. Start the server on Termux, then retry.</p>"
                + "<code>" + safeUrl + "</code>"
                + "<p>" + safeMsg + "</p>"
                + "<p class='muted' id='retry'>Auto-retry in <span id='s'>" + (delay/1000) + "</span>s (backoff).</p>"
                + "<p class='muted'>" + lastOkText + "</p>"
                + "<p><button class='primary' onclick=\"location.href='" + safeUrl + "'\">Retry now</button>"
                + "<a class='secondary' href='http://127.0.0.1:8099/'>Local default</a>"
                + "<a class='secondary' href='agentdeck://set-server'>Change server</a></p>"
                + "<p><a class='secondary' href='agentdeck://fix-connection'>Fix connection</a>"
                + "<a class='secondary' href='agentdeck://copy-start'>Copy start command</a>"
                + "<a class='secondary' href='agentdeck://open-termux'>Open Termux</a></p>"
                + "<p class='muted'>Start server in Termux: <code>cd ~/agent-deck &amp;&amp; python3 server.py --port 8099 --host 0.0.0.0</code> (LAN; omit --host for local-only)</p>"
                + "</div><script>var n=" + (delay/1000) + ";var t=setInterval(function(){n--;document.getElementById('s').textContent=n; if(n<=0){clearInterval(t);location.href='" + safeUrl + "';}},1000);</script></body></html>";
        web.loadDataWithBaseURL(currentUrl, html, "text/html", "UTF-8", null);
    }

    private String escapeHtml(String s) {
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                .replace("\"", "&quot;").replace("'", "&#39;");
    }

    private void setStatus(final String text, final String colorHex) {
        runOnUiThread(() -> {
            if (statusBar == null) return;
            statusBar.setText(text);
            try { statusBar.setTextColor(Color.parseColor(colorHex)); } catch (Exception ignored) {}
            try { statusBar.setContentDescription("status:" + text); } catch (Exception ignored) {}
        });
    }

    private void checkHealthAsync(final boolean quiet) {
        final String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        new Thread(() -> {
            for (int attempt = 0; attempt < 2; attempt++) {
            long t0 = System.currentTimeMillis();
            try {
                java.net.URL url = new java.net.URL(base + "api/health");
                java.net.HttpURLConnection c = (java.net.HttpURLConnection) url.openConnection();
                c.setConnectTimeout(8000);
                c.setReadTimeout(8000);
                c.setRequestMethod("GET");
                c.setUseCaches(false);
                c.setRequestProperty("Accept", "application/json");
                int code = c.getResponseCode();
                java.io.InputStream is = (code >= 200 && code < 400) ? c.getInputStream() : c.getErrorStream();
                java.io.ByteArrayOutputStream bos = new java.io.ByteArrayOutputStream();
                if (is != null) {
                    byte[] buf = new byte[1024];
                    int n; int total = 0;
                    while ((n = is.read(buf)) >= 0 && total < 8192) { bos.write(buf, 0, n); total += n; }
                    is.close();
                }
                c.disconnect();
                long ms = System.currentTimeMillis() - t0;
                String body = bos.toString("UTF-8");
                boolean ok = code >= 200 && code < 300 && (body.contains("\"ok\":true") || body.contains("\"ok\": true"));
                String ver = extractJsonString(body, "version");
                String autoHealBlock = "";
                int ah = body == null ? -1 : body.indexOf("\"auto_heal\"");
                if (ah >= 0) {
                    String ahTs = extractJsonString(body.substring(ah), "ts");
                    if (ahTs != null && !ahTs.isEmpty()) autoHealBlock = " • heal " + ahTs;
                }
                if (ok) {
                    prefs().edit()
                            .putLong("last_health_ok_ms", System.currentTimeMillis())
                            .putString("last_health_version", ver == null ? "" : ver)
                            .putString("last_health_base", base)
                            .putLong("last_health_latency_ms", ms)
                            .putString("last_auto_heal_ts", autoHealBlock.replace(" • heal ",""))
                            .remove("last_error").remove("last_error_ms")
                            .apply();
                    retryDelayMs = 3000;
                    recordConnEvent("ok", base + (ver == null ? "" : " v" + ver) + " " + ms + "ms");
                    setStatus("CONNECTED • " + base + (ver == null ? "" : " • v" + ver) + " • " + ms + "ms • " + healthAgeLabel() + autoHealBlock, "#60D394");
                    updateActionStripState(true);
                } else {
                    prefs().edit().putString("last_error", "HTTP " + code).putLong("last_error_ms", System.currentTimeMillis()).apply();
                    recordConnEvent("http_error", base + " HTTP " + code);
                    setStatus("OFFLINE/ERROR • HTTP " + code + " • " + base, "#F0A36A");
                    updateActionStripState(false);
                }
                break;
            } catch (Exception e) {
                if (attempt == 0) {
                    try { Thread.sleep(1200); } catch (InterruptedException ignored) { Thread.currentThread().interrupt(); }
                    continue;
                }
                long ms = System.currentTimeMillis() - t0;
                prefs().edit().putString("last_error", String.valueOf(e)).putLong("last_error_ms", System.currentTimeMillis()).putLong("last_health_latency_ms", -1).apply();
                recordConnEvent("offline", base + " " + e.getClass().getSimpleName() + " " + ms + "ms");
                setStatus("OFFLINE/ERROR • " + base + " • " + e.getClass().getSimpleName() + " • last ok " + healthAgeLabel(), "#F0A36A");
                updateActionStripState(false);
                if (!quiet) {
                    runOnUiThread(() -> Toast.makeText(MainActivity.this, "Health check failed: " + e, Toast.LENGTH_LONG).show());
                }
            }
            }
        }).start();
    }

    private String extractJsonString(String json, String key) {
        if (json == null) return null;
        String needle = "\"" + key + "\":";
        int i = json.indexOf(needle);
        if (i < 0) return null;
        int start = i + needle.length();
        while (start < json.length() && Character.isWhitespace(json.charAt(start))) start++;
        if (start >= json.length() || json.charAt(start) != '"') return null;
        start++;
        int end = json.indexOf("\"", start);
        if (end < 0) return null;
        return json.substring(start, end);
    }

    private void handleDownload(String url, String userAgent, String contentDisposition, String mimetype) {
        try {
            DownloadManager.Request req = new DownloadManager.Request(Uri.parse(url));
            if (mimetype != null) req.setMimeType(mimetype);
            String cookie = CookieManager.getInstance().getCookie(url);
            if (cookie != null) req.addRequestHeader("Cookie", cookie);
            if (userAgent != null) req.addRequestHeader("User-Agent", userAgent);
            req.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            String name = URLUtil.guessFileName(url, contentDisposition, mimetype);
            req.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, name);
            req.setTitle(name);
            req.setDescription("JARVIS download");
            DownloadManager dm = (DownloadManager) getSystemService(Context.DOWNLOAD_SERVICE);
            if (dm == null) throw new IllegalStateException("DownloadManager unavailable");
            dm.enqueue(req);
            Toast.makeText(this, "Downloading " + name, Toast.LENGTH_SHORT).show();
        } catch (Exception e) {
            Toast.makeText(this, "Download failed: " + e, Toast.LENGTH_LONG).show();
        }
    }
    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        if (requestCode != FILE_REQ) {
            super.onActivityResult(requestCode, resultCode, data);
            return;
        }
        if (filePathCallback == null) {
            return;
        }
        Uri[] results = null;
        if (resultCode == RESULT_OK && data != null) {
            if (data.getClipData() != null) {
                int n = data.getClipData().getItemCount();
                results = new Uri[n];
                for (int i = 0; i < n; i++) {
                    results[i] = data.getClipData().getItemAt(i).getUri();
                }
            } else if (data.getData() != null) {
                results = new Uri[]{data.getData()};
            }
        }
        filePathCallback.onReceiveValue(results);
        filePathCallback = null;
    }

    public class DeckBridge {
        @JavascriptInterface
        public String getServerUrl() {
            return prefs().getString(KEY_URL, DEFAULT_URL);
        }

        @JavascriptInterface
        public String getAppVersion() {
            return appVersion();
        }

        @JavascriptInterface
        public String getStatus() {
            String txt = statusBar == null ? "" : String.valueOf(statusBar.getText());
            return "{\"url\":\"" + escapeJson(currentUrl) + "\",\"status\":\"" + escapeJson(txt) + "\"}";
        }

        @JavascriptInterface
        public String getLastHealth() {
            long lastOk = prefs().getLong("last_health_ok_ms", 0);
            String ver = prefs().getString("last_health_version", "");
            String base = prefs().getString("last_health_base", "");
            return "{\"last_ok_ms\":" + lastOk + ",\"version\":\"" + escapeJson(ver) + "\",\"base\":\"" + escapeJson(base) + "\"}";
        }

        @JavascriptInterface
        public String getShellInfo() {
            return "{\"app\":\"AgentDeckAndroid\",\"versionName\":\"0.5.0\",\"versionCode\":900,\"serverUrl\":\"" + escapeJson(prefs().getString(KEY_URL, DEFAULT_URL)) + "\"}";
        }

        @JavascriptInterface
        public boolean saveFile(String name, String content) {
            return saveToDownloads(name, content);
        }
    }

    private String escapeJson(String s) {
        if (s == null) return "";
        return s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n").replace("\r", "\\r");
    }

    private String hostLabel(String url) {
        try {
            Uri u = Uri.parse(url);
            String host = u.getHost();
            if (host == null || host.isEmpty()) return url;
            return u.getPort() > 0 ? host + ":" + u.getPort() : host;
        } catch (Exception ignored) {
            return url;
        }
    }

    private void recordConnEvent(String kind, String msg) {
        try {
            org.json.JSONArray arr = new org.json.JSONArray(prefs().getString("conn_history", "[]"));
            org.json.JSONObject o = new org.json.JSONObject();
            o.put("ts", System.currentTimeMillis());
            o.put("kind", kind == null ? "" : kind);
            o.put("msg", msg == null ? "" : msg);
            // prepend newest
            org.json.JSONArray out = new org.json.JSONArray();
            out.put(o);
            for (int i = 0; i < arr.length() && out.length() < 20; i++) out.put(arr.get(i));
            prefs().edit().putString("conn_history", out.toString()).apply();
        } catch (Exception ignored) {}
    }

    private int connectionHistoryCount() {
        try {
            org.json.JSONArray arr = new org.json.JSONArray(prefs().getString("conn_history", "[]"));
            return arr.length();
        } catch (Exception e) {
            return 0;
        }
    }

    private String connectionHistoryText() {
        try {
            org.json.JSONArray arr = new org.json.JSONArray(prefs().getString("conn_history", "[]"));
            if (arr.length() == 0) return "(no connection history yet)";
            StringBuilder sb = new StringBuilder();
            for (int i = 0; i < arr.length(); i++) {
                org.json.JSONObject o = arr.optJSONObject(i);
                if (o == null) continue;
                long ts = o.optLong("ts", 0);
                String when = ts > 0 ? android.text.format.DateFormat.format("MM-dd HH:mm:ss", ts).toString() : "?";
                sb.append(when).append(" ").append(o.optString("kind","")).append(" ").append(o.optString("msg",""));
                if (i < arr.length() - 1) sb.append("\n");
            }
            return sb.toString();
        } catch (Exception e) {
            return "(history unavailable)";
        }
    }

    private String appVersion() {
        return "0.5.0";
    }

    private int appVersionCode() {
        return 612;
    }

    private String ageLabel(long tsMs) {
        if (tsMs <= 0) return "never";
        long sec = Math.max(0, (System.currentTimeMillis() - tsMs) / 1000);
        if (sec < 60) return sec + "s ago";
        long min = sec / 60;
        if (min < 60) return min + "m ago";
        long hr = min / 60;
        return hr + "h ago";
    }

    private String healthAgeLabel() {
        long lastOk = prefs().getLong("last_health_ok_ms", 0);
        if (lastOk <= 0) return "no health check";
        return ageLabel(lastOk);
    }

    private String lastErrorAgeLabel() {
        return ageLabel(prefs().getLong("last_error_ms", 0));
    }

    private String lastErrorSummary() {
        String err = prefs().getString("last_error", "");
        if (err == null || err.trim().isEmpty()) return "(none)";
        err = err.trim().replace("\n", " ");
        if (err.length() > 120) err = err.substring(0, 117) + "...";
        return err;
    }

    boolean saveToDownloads(String name, String content) {
        try {
            if (Build.VERSION.SDK_INT >= 29) {
                ContentValues cv = new ContentValues();
                cv.put(MediaStore.MediaColumns.DISPLAY_NAME, name);
                cv.put(MediaStore.MediaColumns.MIME_TYPE, guessMime(name));
                cv.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS);
                Uri uri = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, cv);
                if (uri == null) {
                    return false;
                }
                OutputStream os = getContentResolver().openOutputStream(uri);
                if (os == null) return false;
                os.write(content.getBytes("UTF-8"));
                os.close();
                return true;
            }
            Toast.makeText(this, "Saving files needs Android 10+", Toast.LENGTH_LONG).show();
            return false;
        } catch (Exception e) {
            Toast.makeText(this, "Save failed: " + e, Toast.LENGTH_LONG).show();
            return false;
        }
    }

    private String guessMime(String name) {
        String n = name == null ? "" : name.toLowerCase();
        if (n.endsWith(".json")) return "application/json";
        if (n.endsWith(".html") || n.endsWith(".htm")) return "text/html";
        if (n.endsWith(".md")) return "text/markdown";
        if (n.endsWith(".csv")) return "text/csv";
        return "text/plain";
    }

    private SharedPreferences prefs() {
        return getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    private java.util.List<String> getSavedServers() {
        java.util.List<String> out = new java.util.ArrayList<String>();
        String raw = prefs().getString("saved_servers", "[]");
        try {
            org.json.JSONArray arr = new org.json.JSONArray(raw);
            for (int i = 0; i < arr.length(); i++) {
                String u = normalizeUrl(arr.optString(i, ""));
                if (u != null && !u.isEmpty() && !out.contains(u)) out.add(u);
            }
        } catch (Exception ignored) {}
        String cur = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        if (!out.contains(cur)) out.add(0, cur);
        if (!out.contains(DEFAULT_URL)) out.add(DEFAULT_URL);
        return out;
    }

    private void saveServers(java.util.List<String> servers) {
        org.json.JSONArray arr = new org.json.JSONArray();
        for (String u : servers) {
            if (u == null) continue;
            String n = normalizeUrl(u);
            if (!arr.toString().contains("\"" + n + "\"")) arr.put(n);
        }
        prefs().edit().putString("saved_servers", arr.toString()).apply();
    }

    private void rememberServer(String url) {
        String n = normalizeUrl(url);
        java.util.List<String> servers = getSavedServers();
        if (!servers.contains(n)) servers.add(0, n);
        // move selected to front
        servers.remove(n);
        servers.add(0, n);
        saveServers(servers);
        prefs().edit().putString(KEY_URL, n).apply();
    }

    @Override
    public boolean onCreateOptionsMenu(Menu menu) {
        // Navigation
        menu.add(0, 1, 0, "Reload");
        menu.add(0, 56, 1, "Reload + health recheck");
        menu.add(0, 5, 2, "Home");
        menu.add(0, 4, 3, "Open in browser");
        // Server
        menu.add(0, 2, 10, "Server URL");
        menu.add(0, 8, 11, "Use this page as server");
        menu.add(0, 27, 12, "Set server from clipboard");
        menu.add(0, 9, 13, "Server presets");
        menu.add(0, 16, 14, "Saved servers");
        menu.add(0, 25, 15, "Server profile");
        // Status / recovery
        menu.add(0, 7, 20, "Test connection");
        menu.add(0, 14, 21, "Server status");
        menu.add(0, 47, 22, "Open health JSON");
        menu.add(0, 51, 23, "Open self-heal status");
        menu.add(0, 67, 24, "Open self-heal last run");
        menu.add(0, 48, 24, "Copy last health summary");
        menu.add(0, 53, 25, "Copy connection state summary");
        menu.add(0, 54, 26, "Copy current status line");
        menu.add(0, 20, 27, "Connection history");
        menu.add(0, 57, 28, "Copy connection history");
        menu.add(0, 58, 29, "Share connection history");
        menu.add(0, 43, 30, "Clear connection history");
        menu.add(0, 38, 31, "Local diagnostics/logs");
        menu.add(0, 19, 32, "Fix connection");
        menu.add(0, 15, 33, "Quick actions");
        menu.add(0, 23, 34, "Run last quick action");
        menu.add(0, 24, 35, "Local help (offline)");
        menu.add(0, 29, 36, "Open server home now");
        menu.add(0, 28, 37, "Toggle startup local help");
        // Copy/share
        menu.add(0, 3, 30, "Copy server URL");
        menu.add(0, 26, 31, "Copy current page URL");
        menu.add(0, 37, 32, "Copy current page title+URL");
        menu.add(0, 55, 33, "Copy server/page/state");
        menu.add(0, 33, 33, "Copy health URL");
        menu.add(0, 34, 34, "Copy selfheal URL");
        menu.add(0, 68, 35, "Copy selfheal last URL");
        menu.add(0, 69, 36, "Share selfheal last URL");
        menu.add(0, 42, 35, "Copy rebuild-map URL");
        menu.add(0, 52, 36, "Copy docs index URL");
        menu.add(0, 12, 37, "Copy start command");
        menu.add(0, 17, 38, "Share start command");
        menu.add(0, 13, 39, "Open Termux");
        // Diagnostics / maintenance
        menu.add(0, 11, 40, "Export diagnostics");
        menu.add(0, 30, 41, "Copy diagnostics JSON");
        menu.add(0, 45, 42, "Copy last error");
        menu.add(0, 46, 43, "Clear last error");
        menu.add(0, 39, 44, "Copy local diagnostics snapshot");
        menu.add(0, 40, 45, "Share local diagnostics snapshot");
        menu.add(0, 18, 46, "Share diagnostics");
        menu.add(0, 10, 47, "Clear web data");
        menu.add(0, 31, 48, "Reset WebView only");
        menu.add(0, 21, 49, "Reset app settings");
        menu.add(0, 49, 50, "Open docs index");
        menu.add(0, 50, 51, "Open release notes");
        menu.add(0, 65, 52, "Copy README URL");
        menu.add(0, 66, 53, "Share README URL");
        menu.add(0, 22, 54, "Release info");
        menu.add(0, 32, 55, "Copy release summary");
        menu.add(0, 64, 56, "Share release summary");
        menu.add(0, 35, 57, "Copy support bundle");
        menu.add(0, 36, 58, "Share support bundle");
        menu.add(0, 6, 59, "About");
        return true;
    }

    @Override
    public boolean onOptionsItemSelected(MenuItem item) {
        int id = item.getItemId();
        if (id == 1) {
            web.reload();
            return true;
        }
        if (id == 56) {
            web.reload();
            String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            setStatus("Checking… • " + base + " • state " + connectionStateLabel(), "#9FB3C9");
            checkHealthAsync(true);
            Toast.makeText(this, "Reloading + rechecking health...", Toast.LENGTH_SHORT).show();
            return true;
        }
        if (id == 2) {
            showUrlDialog();
            return true;
        }
        if (id == 3) {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("JARVIS server URL", prefs().getString(KEY_URL, DEFAULT_URL)));
                Toast.makeText(this, "Server URL copied", Toast.LENGTH_SHORT).show();
            }
            return true;
        }
        if (id == 26) {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("JARVIS page URL", currentUrl));
                Toast.makeText(this, "Current page URL copied", Toast.LENGTH_SHORT).show();
            }
            return true;
        }
        if (id == 37) {
            String title = (web != null && web.getTitle() != null) ? web.getTitle() : currentPageTitle;
            String text = (title == null || title.isEmpty() ? "(no title)" : title) + "\n" + currentUrl;
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("JARVIS page", text));
                Toast.makeText(this, "Page title+URL copied", Toast.LENGTH_SHORT).show();
            }
            return true;
        }
        if (id == 55) {
            copyServerPageStateBundle();
            return true;
        }
        if (id == 27) {
            setServerFromClipboard();
            return true;
        }
        if (id == 33) {
            String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            String url = base + "api/health";
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("JARVIS health URL", url));
                Toast.makeText(this, "Health URL copied", Toast.LENGTH_SHORT).show();
            }
            return true;
        }
        if (id == 34) {
            String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            String url = base + "api/selfheal/status";
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("JARVIS selfheal URL", url));
                Toast.makeText(this, "Self-heal URL copied", Toast.LENGTH_SHORT).show();
            }
            return true;
        }
        if (id == 68) {
            String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            String url = base + "api/selfheal/last";
            copyText("JARVIS selfheal last URL", url, "Self-heal last URL copied");
            return true;
        }
        if (id == 69) {
            String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            shareText("JARVIS selfheal last URL", base + "api/selfheal/last");
            return true;
        }
        if (id == 42) {
            String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            String url = base + "api/docs?name=REBUILD-MAP";
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("Agent Deck rebuild map URL", url));
                Toast.makeText(this, "Rebuild map URL copied", Toast.LENGTH_SHORT).show();
            }
            return true;
        }
        if (id == 52) {
            String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            String url = base + "api/docs?name=LIST";
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("Agent Deck docs index URL", url));
                Toast.makeText(this, "Docs index URL copied", Toast.LENGTH_SHORT).show();
            }
            return true;
        }
        if (id == 4) {
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(currentUrl)));
            } catch (Exception e) {
                Toast.makeText(this, "No browser available", Toast.LENGTH_LONG).show();
            }
            return true;
        }
        if (id == 5) {
            String home = prefs().getString(KEY_URL, DEFAULT_URL);
            currentUrl = normalizeUrl(home);
            web.loadUrl(currentUrl);
            return true;
        }
        if (id == 6) {
            showAboutDialog();
            return true;
        }
        if (id == 7) {
            testConnection();
            return true;
        }
        if (id == 8) {
            useCurrentPageAsServer();
            return true;
        }
        if (id == 9) {
            showServerPresets();
            return true;
        }
        if (id == 10) {
            confirmClearWebData();
            return true;
        }
        if (id == 31) {
            confirmResetWebViewOnly();
            return true;
        }
        if (id == 11) {
            exportDiagnostics();
            return true;
        }
        if (id == 30) {
            copyDiagnosticsJson();
            return true;
        }
        if (id == 45) {
            copyLastError();
            return true;
        }
        if (id == 46) {
            confirmClearLastError();
            return true;
        }
        if (id == 39) {
            copyLocalDiagnosticsSnapshot();
            return true;
        }
        if (id == 40) {
            shareLocalDiagnosticsSnapshot();
            return true;
        }
        if (id == 12) {
            copyStartCommand();
            return true;
        }
        if (id == 13) {
            openTermux();
            return true;
        }
        if (id == 14) {
            showServerStatus();
            return true;
        }
        if (id == 47) {
            String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            web.loadUrl(base + "api/health");
            return true;
        }
        if (id == 51) {
            String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            web.loadUrl(base + "api/selfheal/status");
            return true;
        }
        if (id == 67) {
            String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            web.loadUrl(base + "api/selfheal/last");
            return true;
        }
        if (id == 48) {
            copyLastHealthSummary();
            return true;
        }
        if (id == 53) {
            copyConnectionStateSummary();
            return true;
        }
        if (id == 54) {
            copyCurrentStatusLine();
            return true;
        }
        if (id == 49) {
            String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            web.loadUrl(base + "api/docs?name=LIST");
            return true;
        }
        if (id == 50) {
            String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            web.loadUrl(base + "api/docs?name=CHANGELOG");
            return true;
        }
        if (id == 15) {
            showQuickActions();
            return true;
        }
        if (id == 16) {
            showSavedServers();
            return true;
        }
        if (id == 17) {
            shareText("JARVIS start command", startCommand());
            return true;
        }
        if (id == 18) {
            shareText("JARVIS diagnostics", diagnosticsJson());
            return true;
        }
        if (id == 19) {
            showFixConnectionDialog();
            return true;
        }
        if (id == 20) {
            showConnectionHistory();
            return true;
        }
        if (id == 57) {
            copyConnectionHistory();
            return true;
        }
        if (id == 58) {
            shareConnectionHistory();
            return true;
        }
        if (id == 43) {
            confirmClearConnectionHistory();
            return true;
        }
        if (id == 38) {
            showLocalDiagnosticsPage();
            return true;
        }
        if (id == 21) {
            confirmResetSettings();
            return true;
        }
        if (id == 22) {
            showReleaseInfo();
            return true;
        }
        if (id == 32) {
            copyReleaseSummary();
            return true;
        }
        if (id == 64) {
            shareReleaseSummary();
            return true;
        }
        if (id == 35) {
            copySupportBundle();
            return true;
        }
        if (id == 36) {
            shareSupportBundle();
            return true;
        }
        if (id == 65) {
            String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("Agent Deck README URL", base + "api/docs?name=README"));
                Toast.makeText(this, "README URL copied", Toast.LENGTH_SHORT).show();
            }
            return true;
        }
        if (id == 66) {
            String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            shareText("Agent Deck README URL", base + "api/docs?name=README");
            return true;
        }
        if (id == 23) {
            runLastQuickAction();
            return true;
        }
        if (id == 24) {
            showLocalHelp();
            return true;
        }
        if (id == 28) {
            toggleStartupLocalHelp();
            return true;
        }
        if (id == 29) {
            String u = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            currentUrl = u;
            setStatus("Loading server home " + hostLabel(u) + "...", "#B7C7DD");
            web.loadUrl(u);
            return true;
        }
        if (id == 25) {
            showServerProfile();
            return true;
        }
        return super.onOptionsItemSelected(item);
    }

    private void toggleStartupLocalHelp() {
        boolean v = !prefs().getBoolean("startup_local_help", false);
        prefs().edit().putBoolean("startup_local_help", v).apply();
        recordConnEvent("setting", "startup_local_help=" + (v ? "on" : "off"));
        Toast.makeText(this, "Startup local help: " + (v ? "ON" : "OFF"), Toast.LENGTH_SHORT).show();
    }

    private void showServerProfile() {
        final String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        String title = (web != null && web.getTitle() != null) ? web.getTitle() : currentPageTitle;
        String lastHealthBase = prefs().getString("last_health_base", "");
        String lastHealthVer = prefs().getString("last_health_version", "");
        long lastHealthLatency = prefs().getLong("last_health_latency_ms", -1);
        String msg = "Server URL: " + base
                + "\nHost: " + hostLabel(base)
                + "\nCurrent page: " + currentUrl
                + "\nPage title: " + (title == null ? "" : title)
                + "\nConnection state: " + connectionStateLabel()
                + "\nLast health: " + healthAgeLabel() + (lastHealthVer == null || lastHealthVer.isEmpty() ? "" : " (v" + lastHealthVer + ")")
                + (lastHealthLatency >= 0 ? " • " + lastHealthLatency + "ms" : "")
                + "\nLast health base: " + (lastHealthBase == null || lastHealthBase.isEmpty() ? "(none)" : lastHealthBase)
                + "\nLast error: " + lastErrorAgeLabel() + " — " + lastErrorSummary()
                + "\nSaved servers: " + getSavedServers().size()
                + "\nConnection history: " + connectionHistoryCount()
                + "\nStartup local help: " + (prefs().getBoolean("startup_local_help", false) ? "ON" : "OFF")
                + "\nLast quick action: " + quickActionLabel(prefs().getInt("last_quick_action", -1)) + " (" + prefs().getInt("last_quick_action", -1) + ")";
        new AlertDialog.Builder(this)
                .setTitle("Server profile")
                .setMessage(msg)
                .setPositiveButton("Copy URL", (d, w) -> {
                    ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                    if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("Agent Deck URL", base));
                })
                .setNeutralButton("Test", (d, w) -> showServerStatus())
                .setNegativeButton("Close", null)
                .show();
    }

    private void copyReleaseSummary() {
        String summary = releaseSummaryText();
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null) {
            cm.setPrimaryClip(ClipData.newPlainText("Agent Deck release summary", summary));
            Toast.makeText(this, "Release summary copied", Toast.LENGTH_SHORT).show();
        }
    }

    private void shareReleaseSummary() {
        shareText("Agent Deck release summary", releaseSummaryText());
    }

    private String supportBundleText() {
        String summary = "JARVIS APK 0.5.0 (900)\n"
                + "Server: " + normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL)) + "\n"
                + "State: " + connectionStateLabel() + "\n"
                + "Current page: " + currentUrl + "\n"
                + "Health: " + healthAgeLabel() + "\n"
                + "Startup local help: " + (prefs().getBoolean("startup_local_help", false) ? "ON" : "OFF");
        return summary + "\n\n=== diagnostics.json ===\n" + diagnosticsJson();
    }

    private void copySupportBundle() {
        try {
            String body = supportBundleText();
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("Agent Deck support bundle", body));
                Toast.makeText(this, "Support bundle copied", Toast.LENGTH_SHORT).show();
            }
        } catch (Exception e) {
            Toast.makeText(this, "Copy failed: " + e, Toast.LENGTH_LONG).show();
        }
    }

    private void shareSupportBundle() {
        try {
            shareText("Agent Deck support bundle", supportBundleText());
        } catch (Exception e) {
            Toast.makeText(this, "Share failed: " + e, Toast.LENGTH_LONG).show();
        }
    }

    private void exportSupportBundle() {
        try {
            String body = supportBundleText();
            String name = "agent-deck-support-bundle-" + System.currentTimeMillis() + ".txt";
            boolean ok = saveToDownloads(name, body);
            Toast.makeText(this, ok ? ("Saved " + name) : "Export failed", Toast.LENGTH_LONG).show();
        } catch (Exception e) {
            Toast.makeText(this, "Export failed: " + e, Toast.LENGTH_LONG).show();
        }
    }

    private String releaseSummaryText() {
        final String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        return "JARVIS Android shell\n"
                + "Version: 0.5.0 (900)\n"
                + "Package: deck.agent.app\n"
                + "Server: " + base + "\n"
                + "State: " + connectionStateLabel() + "\n"
                + "Health: " + healthAgeLabel() + "\n"
                + "Startup local help: " + (prefs().getBoolean("startup_local_help", false) ? "ON" : "OFF") + "\n"
                + "Docs: /api/docs?name=README|CHANGELOG|REBUILD-MAP";
    }

    private void showReleaseInfo() {
        final String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        String msg = releaseSummaryText();
        new AlertDialog.Builder(this)
                .setTitle("Release info")
                .setMessage(msg)
                .setPositiveButton("Open README", (d, w) -> web.loadUrl(base + "api/docs?name=README"))
                .setNeutralButton("Open CHANGELOG", (d, w) -> web.loadUrl(base + "api/docs?name=CHANGELOG"))
                .setNegativeButton("Close", null)
                .show();
    }

    private void confirmResetSettings() {
        new AlertDialog.Builder(this)
                .setTitle("Reset app settings?")
                .setMessage("Clears saved server URL, saved servers, health/error history, and app preferences. Web cache is not cleared. This cannot be undone.")
                .setPositiveButton("Reset", (d, w) -> resetAppSettings())
                .setNegativeButton("Cancel", null)
                .show();
    }

    private void resetAppSettings() {
        try {
            prefs().edit().clear().apply();
            currentUrl = DEFAULT_URL;
            retryDelayMs = 3000;
            setStatus("Settings reset. Set server URL.", "#F0A36A");
            Toast.makeText(this, "App settings reset", Toast.LENGTH_SHORT).show();
            showUrlDialog(true);
        } catch (Exception e) {
            Toast.makeText(this, "Reset failed: " + e, Toast.LENGTH_LONG).show();
        }
    }

    private void confirmClearConnectionHistory() {
        new AlertDialog.Builder(this)
                .setTitle("Clear connection history?")
                .setMessage("Removes locally stored connection/error history from this app.")
                .setPositiveButton("Clear", (d, w) -> {
                    prefs().edit().remove("conn_history").apply();
                    Toast.makeText(this, "Connection history cleared", Toast.LENGTH_SHORT).show();
                })
                .setNegativeButton("Cancel", null)
                .show();
    }

    private void copyConnectionHistory() {
        String history = connectionHistoryText();
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null) {
            cm.setPrimaryClip(ClipData.newPlainText("Agent Deck connection history", history));
            Toast.makeText(this, "Connection history copied", Toast.LENGTH_SHORT).show();
        }
    }

    private void shareConnectionHistory() {
        shareText("Agent Deck connection history", connectionHistoryText());
    }

    private void showConnectionHistory() {
        final String text = connectionHistoryText();
        new AlertDialog.Builder(this)
                .setTitle("Connection history")
                .setMessage(text)
                .setPositiveButton("Close", null)
                .setNeutralButton("Copy", (d, w) -> {
                    ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                    if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("Agent Deck connection history", text));
                })
                .setNegativeButton("Clear", (d, w) -> {
                    prefs().edit().remove("conn_history").apply();
                    Toast.makeText(this, "History cleared", Toast.LENGTH_SHORT).show();
                })
                .show();
    }

    private void showAboutDialog() {
        long lastOk = prefs().getLong("last_health_ok_ms", 0);
        String lastVer = prefs().getString("last_health_version", "");
        String last = lastOk > 0 ? (android.text.format.DateFormat.format("yyyy-MM-dd HH:mm:ss", lastOk).toString()
                + (lastVer == null || lastVer.isEmpty() ? "" : " (v" + lastVer + ")")) : "never";
        String msg = "JARVIS Android shell\nVersion: 0.5.0 (900)\nServer: " + prefs().getString(KEY_URL, DEFAULT_URL)
                + "\nLast good health: " + last
                + "\nStartup local help: " + (prefs().getBoolean("startup_local_help", false) ? "ON" : "OFF")
                + "\n\nLocal control plane for Agent Deck (Termux/OmniRoute/Ollama/OpenCode).";
        new AlertDialog.Builder(this)
                .setTitle("About Agent Deck")
                .setMessage(msg)
                .setPositiveButton("OK", null)
                .setNeutralButton("Share diagnostics", (d, w) -> shareText("JARVIS diagnostics", diagnosticsJson()))
                .setNegativeButton("Fix connection", (d, w) -> showFixConnectionDialog())
                .show();
    }

    private void showFixConnectionDialog() {
        final String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        final String[] items = new String[]{
                "Test connection",
                "Reload + health recheck",
                "Retry load",
                "Change server URL",
                "Server presets",
                "Saved servers",
                "Copy start command",
                "Share start command",
                "Open Termux",
                "Local diagnostics/logs",
                "Copy current status line"
        };
        new AlertDialog.Builder(this)
                .setTitle("Fix connection")
                .setItems(items, (d, which) -> {
                    if (which == 0) showServerStatus();
                    else if (which == 1) {
                        if (web != null) web.reload();
                        setStatus("Checking… • " + base + " • state " + connectionStateLabel(), "#9FB3C9");
                        checkHealthAsync(true);
                    }
                    else if (which == 2 && web != null) web.loadUrl(base);
                    else if (which == 3) showUrlDialog(false);
                    else if (which == 4) showServerPresets();
                    else if (which == 5) showSavedServers();
                    else if (which == 6) copyStartCommand();
                    else if (which == 7) shareText("JARVIS start command", startCommand());
                    else if (which == 8) openTermux();
                    else if (which == 9) showLocalDiagnosticsPage();
                    else if (which == 10) copyCurrentStatusLine();
                })
                .setNegativeButton("Close", null)
                .show();
    }

    private void copyText(String label, String text, String toast) {
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null) {
            cm.setPrimaryClip(ClipData.newPlainText(label, text == null ? "" : text));
            Toast.makeText(this, toast, Toast.LENGTH_SHORT).show();
        } else {
            Toast.makeText(this, "Clipboard unavailable", Toast.LENGTH_SHORT).show();
        }
    }

    private void shareText(String title, String text) {
        try {
            Intent send = new Intent(Intent.ACTION_SEND);
            send.setType("text/plain");
            send.putExtra(Intent.EXTRA_SUBJECT, title);
            send.putExtra(Intent.EXTRA_TEXT, text);
            startActivity(Intent.createChooser(send, title));
        } catch (Exception e) {
            Toast.makeText(this, "Share failed: " + e, Toast.LENGTH_LONG).show();
        }
    }

    private String diagnosticsJson() {
        long lastOk = prefs().getLong("last_health_ok_ms", 0);
        String ver = prefs().getString("last_health_version", "");
        String base = prefs().getString("last_health_base", "");
        String lastErr = prefs().getString("last_error", "");
        long lastErrMs = prefs().getLong("last_error_ms", 0);
        long lastHealthLatency = prefs().getLong("last_health_latency_ms", -1);
        int lastQa = prefs().getInt("last_quick_action", -1);
        long now = System.currentTimeMillis();
        long micOk = prefs().getLong("mic_feed_last_ok_ms", 0);
        long micErrMs = prefs().getLong("mic_feed_last_error_ms", 0);
        String micErr = prefs().getString("mic_feed_last_error", "");
        int micCode = prefs().getInt("mic_feed_last_code", -1);
        return "{\n"
                + "  \"app\": \"AgentDeckAndroid\",\n"
                + "  \"versionName\": \"0.5.0\",\n"
                + "  \"versionCode\": 900,\n"
                + "  \"android\": \"" + escapeJson(Build.VERSION.RELEASE) + " (SDK " + Build.VERSION.SDK_INT + ")\",\n"
                + "  \"device\": \"" + escapeJson(Build.MANUFACTURER + " " + Build.MODEL) + "\",\n"
                + "  \"serverUrl\": \"" + escapeJson(prefs().getString(KEY_URL, DEFAULT_URL)) + "\",\n"
                + "  \"savedServersCount\": " + getSavedServers().size() + ",\n"
                + "  \"currentUrl\": \"" + escapeJson(currentUrl) + "\",\n"
                + "  \"currentPageTitle\": \"" + escapeJson((web != null && web.getTitle() != null) ? web.getTitle() : currentPageTitle) + "\",\n"
                + "  \"status\": \"" + escapeJson(statusBar == null ? "" : String.valueOf(statusBar.getText())) + "\",\n"
                + "  \"lastHealthOkMs\": " + lastOk + ",\n"
                + "  \"lastHealthVersion\": \"" + escapeJson(ver) + "\",\n"
                + "  \"lastHealthBase\": \"" + escapeJson(base) + "\",\n"                + "  \"lastHealthLatencyMs\": " + lastHealthLatency + ",\n"
                + "  \"lastErrorMs\": " + lastErrMs + ",\n"
                + "  \"lastErrorAge\": \"" + escapeJson(lastErrorAgeLabel()) + "\",\n"
                + "  \"lastError\": \"" + escapeJson(lastErr) + "\",\n"
                + "  \"connectionHistoryCount\": " + connectionHistoryCount() + ",\n"
                + "  \"connectionHistory\": " + prefs().getString("conn_history", "[]") + ",\n"
                + "  \"lastQuickAction\": " + lastQa + ",\n"
                + "  \"lastQuickActionLabel\": \"" + escapeJson(quickActionLabel(lastQa)) + "\",\n"                + "  \"lastStripAction\": " + prefs().getInt("last_strip_action", -1) + ",\n"                + "  \"lastStripActionLabel\": \"" + escapeJson(stripActionLabel(prefs().getInt("last_strip_action", -1))) + "\",\n"
                + "  \"startupLocalHelp\": " + prefs().getBoolean("startup_local_help", false) + ",\n"
                + "  \"micFeedLastOkMs\": " + micOk + ",\n"
                + "  \"micFeedLastCode\": " + micCode + ",\n"
                + "  \"micFeedLastErrorMs\": " + micErrMs + ",\n"
                + "  \"micFeedLastError\": \"" + escapeJson(micErr) + "\",\n"
                + "  \"appStartMs\": " + appStartMs + ",\n"
                + "  \"uptimeMs\": " + (now - appStartMs) + ",\n"
                + "  \"generatedAtMs\": " + now + ",\n"
                + "  \"userAgent\": \"" + escapeJson(web == null ? "" : web.getSettings().getUserAgentString()) + "\"\n"
                + "}";
    }

    private String[] quickActionLabels() {
        return new String[]{
                "Open JARVIS home",
                "Open /api/health",
                "Open /api/selfheal/status",
                "Open docs (README)",
                "Open docs (CHANGELOG)",
                "Open docs (REBUILD-MAP)",
                "Copy base URL",
                "Copy health URL",
                "Copy selfheal URL",
                "Copy server+page bundle",
                "Open docs (LIST)",
                "Copy docs list URL",
                "Open local diagnostics (offline)",
                "Copy local diagnostics snapshot",
                "Reload + health recheck",
                "Copy rebuild-map URL",
                "Share local diagnostics snapshot",
                "Open local help (offline)",
                "Copy current status line",
                "Show server profile",
                "Copy connection state summary",
                "Fix connection",
                "Copy server/page/state",
                "Open release notes (CHANGELOG)",
                "Copy docs index URL",
                "Open health JSON",
                "Copy last health summary",
                "Copy support bundle",
                "Copy start command",
                "Open Termux",
                "Server status (dialog)",
                "Copy current page URL",
                "Toggle startup local help",
                "Clear last error",
                "Clear web data (confirm)",
                "Reset WebView only (confirm)",
                "Copy connection history",
                "Share connection history",
                "Copy last error",
                "Copy current page title+URL",
                "Open server home now",
                "Share support bundle",
                "Change server URL",
                "Saved servers",
                "Server presets",
                "Share diagnostics JSON",
                "Copy diagnostics JSON",
                "Export diagnostics to Downloads",
                "Release info",
                "Copy release summary",
                "About",
                "Export support bundle to Downloads",
                "Clear saved servers (confirm)",
                "Save current server",
                "Copy saved servers JSON",
                "Share current status line",
                "Share current page URL",
                "Share last error",
                "Share current page title+URL",
                "Show connection history",
                "Clear connection history (confirm)",
                "Saved servers tools (add/export/import)",
                "Reset settings (confirm)",
                "Share base URL",
                "Share start command",
                "Share health URL",
                "Share self-heal URL",
                "Copy self-heal last URL",
                "Share self-heal last URL",
                "Share docs index URL",
                "Share rebuild-map URL",
                "Share server+page bundle",
                "Share last health summary",
                "Share connection state summary",
                "Copy release notes URL",
                "Share release notes URL",
                "Copy README URL",
                "Share README URL",
                "Share docs list URL",
                "Share saved servers JSON",
                "Share release summary",
                "Set server from clipboard",
                "Test connection",
                "Open in browser",
                "Open self-heal last run",
                "Copy self-heal last URL",
                "Share self-heal last URL",
                "Open terminal (/term.html)",
                "Open voice (/voice.html)",
                "Open mobile bar (/mobile-bar.html)",
                "Open wake watch (/wake-watch.html)",
                "Open CRDT panel (/crdt.html)",
                "Start mic feed",
                "Stop mic feed",
                "Open companion panel (/companion.html)",
                "Open sync dashboard (/sync.html)",
                "Open trace dashboard (/traces.html)",
                "Open usage dashboard (/usage.html)",
                "Open providers dashboard (/providers.html)",
                "Open sessions dashboard (/sessions.html)",
                "Open skills dashboard (/skills.html)",
                "Open agents dashboard (/agents.html)",
                "Open history dashboard (/history.html)",
                "Open queue dashboard (/queue.html)",
                "Open logs dashboard (/logs.html)",
                "Open settings dashboard (/settings.html)",
                "Open metrics dashboard (/metrics.html)",
                "Open audit dashboard (/audit.html)",
                "Open selfcheck dashboard (/selfcheck.html)",
                "Open local models dashboard (/local.html)",
                "Open models catalog dashboard (/models.html)",
                "Open docs browser (/docs.html)",
                "Open mining reports (/mining.html)",
                "Open filesystem browser (/fs.html)",
                "Open remote hosts/exec panel (/remote.html)",
                "Open agent dispatch panel (/agent.html)",
                "Open voice pipeline status (/voice.html)",
                "Open model test panel (/modelstest.html)",
                "Open OpenCode passthrough (/oc.html)",
                "Open mobile bar (/mobilebar.html)",
                "Open voice turn (/voiceturn.html)",
                "Open wake watch (/wakewatch.html)",
                "Open chat panel (/chat.html)",
                "Open context pack (/context.html)",
                "Open hub (/hub.html)",
                "Open spend panel (/spend.html)",
                "Open usage models dashboard (/usagemodels.html)",
                "Open usage daily dashboard (/usagedaily.html)",
                "Open companion digest (/companiondigest.html)",
                "Open companion briefing (/companionbriefing.html)",
                "Open selfHeal errors panel (/selfhealerrors.html)",
                "Open selfHeal status panel (/selfhealstatus.html)",
                "Open version panel (/version.html)",
                "Open selfHeal last (/selfheallast.html)",
                "Open companion profile (/companionprofile.html)",
                "Open selfUpdate check (/selfupdatecheck.html)",
                "Open work board (/work.html)",
                "Open MCP registry dashboard (/mcp.html)"
        };
    }

    private String quickActionLabel(int which) {
        String[] labels = quickActionLabels();
        if (which < 0 || which >= labels.length) return "none";
        return labels[which];
    }

    private String stripActionLabel(int which) {
        String[] labels = new String[]{"Home", "Health", "Docs", "Logs", "Fix", "Menu"};
        if (which < 0 || which >= labels.length) return "none";
        return labels[which];
    }

    private void handleActionStrip(int idx) {
        prefs().edit().putInt("last_strip_action", idx).apply();
        String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        if (idx == 0) {
            web.loadUrl(base);
        } else if (idx == 1) {
            web.loadUrl(base + "api/health");
        } else if (idx == 2) {
            web.loadUrl(base + "api/docs?name=LIST");
        } else if (idx == 3) {
            showLocalDiagnosticsPage();
        } else if (idx == 4) {
            showFixConnectionDialog();
        } else if (idx == 5) {
            try { openOptionsMenu(); } catch (Exception e) { showQuickActions(); }
        }
    }

    private void handleActionStripLongPress(int idx) {
        String title;
        String[] items;
        String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        if (idx == 0) {
            title = "Home actions";
            items = new String[]{"Server profile", "Copy base URL", "Share base URL", "Open in browser"};
        } else if (idx == 1) {
            title = "Health actions";
            items = new String[]{"Copy last health summary", "Share last health summary",
                    "Copy health URL", "Share health URL",
                    "Open self-heal status", "Open self-heal last run",
                    "Copy self-heal last URL", "Share self-heal last URL"};
        } else if (idx == 2) {
            title = "Docs actions";
            items = new String[]{"Open REBUILD-MAP", "Copy docs index URL", "Share docs index URL",
                    "Copy README URL", "Share README URL"};
        } else if (idx == 3) {
            title = "Logs actions";
            items = new String[]{"Copy local diagnostics snapshot", "Share local diagnostics snapshot",
                    "Export diagnostics to Downloads", "Share diagnostics JSON",
                    "Copy connection history", "Share connection history"};
        } else if (idx == 4) {
            title = "Fix actions";
            items = new String[]{"Copy start command", "Share start command",
                    "Open Termux", "Run last quick action"};
        } else {
            title = "Menu actions";
            items = new String[]{"Quick actions", "Run last quick action", "Release info", "About"};
        }
        final String[] choices = items;
        new AlertDialog.Builder(this)
                .setTitle(title)
                .setItems(choices, (d, which) -> handleStripMenuChoice(idx, which, base))
                .setNegativeButton("Close", null)
                .show();
    }

    private void handleStripMenuChoice(int idx, int which, String base) {
        if (idx == 0) {
            if (which == 0) showServerProfile();
            else if (which == 1) copyText("Agent Deck server URL", base, "Server URL copied");
            else if (which == 2) shareText("Agent Deck server URL", base);
            else if (which == 3) {
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(currentUrl)));
                } catch (Exception e) {
                    Toast.makeText(this, "No browser available", Toast.LENGTH_LONG).show();
                }
            }
        } else if (idx == 1) {
            if (which == 0) copyLastHealthSummary();
            else if (which == 1) shareLastHealthSummary();
            else if (which == 2) copyText("Agent Deck health URL", base + "api/health", "Health URL copied");
            else if (which == 3) shareText("Agent Deck health URL", base + "api/health");
            else if (which == 4) web.loadUrl(base + "api/selfheal/status");
            else if (which == 5) web.loadUrl(base + "api/selfheal/last");
            else if (which == 6) copyText("Agent Deck self-heal last URL", base + "api/selfheal/last", "Self-heal last URL copied");
            else if (which == 7) shareText("Agent Deck self-heal last URL", base + "api/selfheal/last");
        } else if (idx == 2) {
            if (which == 0) web.loadUrl(base + "api/docs?name=REBUILD-MAP");
            else if (which == 1) copyText("Agent Deck docs index URL", base + "api/docs?name=LIST", "Docs index URL copied");
            else if (which == 2) shareText("Agent Deck docs index URL", base + "api/docs?name=LIST");
            else if (which == 3) copyText("Agent Deck README URL", base + "api/docs?name=README", "README URL copied");
            else if (which == 4) shareText("Agent Deck README URL", base + "api/docs?name=README");
        } else if (idx == 3) {
            if (which == 0) copyLocalDiagnosticsSnapshot();
            else if (which == 1) shareLocalDiagnosticsSnapshot();
            else if (which == 2) exportDiagnostics();
            else if (which == 3) shareText("JARVIS diagnostics", diagnosticsJson());
            else if (which == 4) copyConnectionHistory();
            else if (which == 5) shareConnectionHistory();
        } else if (idx == 4) {
            if (which == 0) copyStartCommand();
            else if (which == 1) shareText("JARVIS start command", startCommand());
            else if (which == 2) openTermux();
            else if (which == 3) runLastQuickAction();
        } else {
            if (which == 0) showQuickActions();
            else if (which == 1) runLastQuickAction();
            else if (which == 2) showReleaseInfo();
            else if (which == 3) showAboutDialog();
        }
    }

    private void updateActionStripState(boolean ok) {
        runOnUiThread(() -> {
            int bg = ok ? Color.parseColor("#163126") : Color.parseColor("#3A1F1F");
            int fg = ok ? Color.parseColor("#CFF6DF") : Color.parseColor("#FFD7D7");
            // color Health/Fix/Logs to reflect state
            if (actionButtons[1] != null) { actionButtons[1].setBackgroundColor(bg); actionButtons[1].setTextColor(fg); }
            if (actionButtons[3] != null) { actionButtons[3].setBackgroundColor(ok ? Color.parseColor("#182437") : bg); actionButtons[3].setTextColor(ok ? Color.parseColor("#D7E7F7") : fg); }
            if (actionButtons[4] != null) { actionButtons[4].setBackgroundColor(ok ? Color.parseColor("#182437") : bg); actionButtons[4].setTextColor(ok ? Color.parseColor("#D7E7F7") : fg); }
        });
    }

    private int quickActionCategory(String label) {
        if (label.startsWith("Copy ")) return 2;
        if (label.startsWith("Share ")) return 3;
        if (label.startsWith("Export ")) return 4;
        if (label.startsWith("Open ") || label.startsWith("Show ")
                || label.equals("Release info") || label.equals("About")) return 1;
        if (label.startsWith("Fix") || label.startsWith("Clear") || label.startsWith("Reset")
                || label.startsWith("Toggle") || label.startsWith("Reload")
                || label.startsWith("Change") || label.startsWith("Set ")) return 5;
        return 6;
    }

    private void showQuickActions() {
        final String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        String[] categories = new String[]{
                "All actions", "Open / show", "Copy", "Share",
                "Export to Downloads", "Recovery & settings", "Server & saved servers"
        };
        new AlertDialog.Builder(this)
                .setTitle("Quick actions by category")
                .setItems(categories, (d, cat) -> showQuickActionCategory(cat, base))
                .setNegativeButton("Cancel", null)
                .show();
    }

    private void showQuickActionCategory(int cat, final String base) {
        final String[] labels = quickActionLabels();
        java.util.List<String> filtered = new java.util.ArrayList<>();
        java.util.List<Integer> indices = new java.util.ArrayList<>();
        for (int i = 0; i < labels.length; i++) {
            if (cat == 0 || quickActionCategory(labels[i]) == cat) {
                filtered.add(labels[i]);
                indices.add(i);
            }
        }
        if (filtered.isEmpty()) {
            Toast.makeText(this, "No actions in this category", Toast.LENGTH_SHORT).show();
            return;
        }
        final int[] actionIndices = new int[indices.size()];
        for (int i = 0; i < indices.size(); i++) actionIndices[i] = indices.get(i);
        String[] items = filtered.toArray(new String[0]);
        new AlertDialog.Builder(this)
                .setTitle("Quick actions (" + items.length + ")")
                .setItems(items, (d, which) -> {
                    int idx = actionIndices[which];
                    prefs().edit().putInt("last_quick_action", idx).apply();
                    runQuickAction(idx, base);
                })
                .setNegativeButton("Back", (d, w) -> showQuickActions())
                .show();
    }

    private void runQuickAction(int which, String base) {
        if (which == 0) web.loadUrl(base);
        else if (which == 1) web.loadUrl(base + "api/health");
        else if (which == 2) web.loadUrl(base + "api/selfheal/status");
        else if (which == 3) web.loadUrl(base + "api/docs?name=README");
        else if (which == 4) web.loadUrl(base + "api/docs?name=CHANGELOG");
        else if (which == 5) web.loadUrl(base + "api/docs?name=REBUILD-MAP");
        else if (which == 6) {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("Agent Deck URL", base));
                Toast.makeText(this, "Base URL copied", Toast.LENGTH_SHORT).show();
            }
        } else if (which == 7) {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("JARVIS health URL", base + "api/health"));
                Toast.makeText(this, "Health URL copied", Toast.LENGTH_SHORT).show();
            }
        } else if (which == 8) {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("JARVIS selfheal URL", base + "api/selfheal/status"));
                Toast.makeText(this, "Self-heal URL copied", Toast.LENGTH_SHORT).show();
            }
        } else if (which == 9) {
            String bundle = "server=" + base + "\npage=" + currentUrl + "\nhealth=" + base + "api/health\nselfheal=" + base + "api/selfheal/status";
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("Agent Deck server+page bundle", bundle));
                Toast.makeText(this, "Server+page bundle copied", Toast.LENGTH_SHORT).show();
            }
        } else if (which == 10) {
            web.loadUrl(base + "api/docs?name=LIST");
        } else if (which == 11) {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("Agent Deck docs list URL", base + "api/docs?name=LIST"));
                Toast.makeText(this, "Docs list URL copied", Toast.LENGTH_SHORT).show();
            }
        } else if (which == 12) {
            showLocalDiagnosticsPage();
        } else if (which == 13) {
            copyLocalDiagnosticsSnapshot();
        } else if (which == 14) {
            if (web != null) web.reload();
            setStatus("Checking… • " + base + " • state " + connectionStateLabel(), "#9FB3C9");
            checkHealthAsync(true);
        } else if (which == 15) {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("Agent Deck rebuild map URL", base + "api/docs?name=REBUILD-MAP"));
                Toast.makeText(this, "Rebuild map URL copied", Toast.LENGTH_SHORT).show();
            }
        } else if (which == 16) {
            shareLocalDiagnosticsSnapshot();
        } else if (which == 17) {
            showLocalHelp();
        } else if (which == 18) {
            copyCurrentStatusLine();
        } else if (which == 19) {
            showServerProfile();
        } else if (which == 20) {
            copyConnectionStateSummary();
        } else if (which == 21) {
            showFixConnectionDialog();
        } else if (which == 22) {
            copyServerPageStateBundle();
        } else if (which == 23) {
            web.loadUrl(base + "api/docs?name=CHANGELOG");
        } else if (which == 24) {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("Agent Deck docs index URL", base + "api/docs?name=LIST"));
                Toast.makeText(this, "Docs index URL copied", Toast.LENGTH_SHORT).show();
            }
        } else if (which == 25) {
            web.loadUrl(base + "api/health");
        } else if (which == 26) {
            copyLastHealthSummary();
        } else if (which == 27) {
            copySupportBundle();
        } else if (which == 28) {
            copyStartCommand();
        } else if (which == 29) {
            openTermux();
        } else if (which == 30) {
            showServerStatus();
        } else if (which == 31) {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("JARVIS page URL", currentUrl));
                Toast.makeText(this, "Current page URL copied", Toast.LENGTH_SHORT).show();
            }
        } else if (which == 32) {
            toggleStartupLocalHelp();
        } else if (which == 33) {
            confirmClearLastError();
        } else if (which == 34) {
            confirmClearWebData();
        } else if (which == 35) {
            confirmResetWebViewOnly();
        } else if (which == 36) {
            copyConnectionHistory();
        } else if (which == 37) {
            shareConnectionHistory();
        } else if (which == 38) {
            copyLastError();
        } else if (which == 39) {
            String title = (web != null && web.getTitle() != null) ? web.getTitle() : currentPageTitle;
            String text = (title == null || title.isEmpty() ? "(no title)" : title) + "\n" + currentUrl;
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("JARVIS page", text));
                Toast.makeText(this, "Page title+URL copied", Toast.LENGTH_SHORT).show();
            }
        } else if (which == 40) {
            String u = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            currentUrl = u;
            setStatus("Loading server home " + hostLabel(u) + "...", "#B7C7DD");
            web.loadUrl(u);
        } else if (which == 41) {
            shareSupportBundle();
        } else if (which == 42) {
            showUrlDialog(false);
        } else if (which == 43) {
            showSavedServers();
        } else if (which == 44) {
            showServerPresets();
        } else if (which == 45) {
            shareText("JARVIS diagnostics", diagnosticsJson());
        } else if (which == 46) {
            copyDiagnosticsJson();
        } else if (which == 47) {
            exportDiagnostics();
        } else if (which == 48) {
            showReleaseInfo();
        } else if (which == 49) {
            copyReleaseSummary();
        } else if (which == 50) {
            showAboutDialog();
        } else if (which == 51) {
            exportSupportBundle();
        } else if (which == 52) {
            confirmClearSavedServers();
        } else if (which == 53) {
            saveCurrentServer();
        } else if (which == 54) {
            copySavedServersJson();
        } else if (which == 55) {
            String txt = statusBar == null ? "" : String.valueOf(statusBar.getText());
            if (txt == null || txt.trim().isEmpty()) txt = "(no status)";
            shareText("Agent Deck status", txt);
        } else if (which == 56) {
            shareText("Agent Deck page URL", currentUrl);
        } else if (which == 57) {
            String err = prefs().getString("last_error", "");
            long ms = prefs().getLong("last_error_ms", 0);
            String text = (err == null || err.isEmpty()) ? "(no last error)" : (err + "\n age=" + lastErrorAgeLabel() + (ms > 0 ? "\n ts=" + ms : ""));
            shareText("Agent Deck last error", text);
        } else if (which == 58) {
            String title = (web != null && web.getTitle() != null) ? web.getTitle() : currentPageTitle;
            String text = (title == null || title.isEmpty() ? "(no title)" : title) + "\n" + currentUrl;
            shareText("JARVIS page", text);
        } else if (which == 59) {
            showConnectionHistory();
        } else if (which == 60) {
            confirmClearConnectionHistory();
        } else if (which == 61) {
            showSavedServersTools();
        } else if (which == 62) {
            confirmResetSettings();
        } else if (which == 63) {
            shareText("Agent Deck base URL", normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL)));
        } else if (which == 64) {
            shareText("JARVIS start command", startCommand());
        } else if (which == 65) {
            shareText("Agent Deck health URL", base + "api/health");
        } else if (which == 66) {
            shareText("Agent Deck self-heal URL", base + "api/selfheal/status");
        } else if (which == 67) {
            copyText("Agent Deck self-heal last URL", base + "api/selfheal/last", "Self-heal last URL copied");
        } else if (which == 68) {
            shareText("Agent Deck self-heal last URL", base + "api/selfheal/last");
        } else if (which == 69) {
            shareText("Agent Deck docs index URL", base + "api/docs?name=LIST");
        } else if (which == 70) {
            shareText("Agent Deck rebuild map URL", base + "api/docs?name=REBUILD-MAP");
        } else if (which == 71) {
            String bundle = "server=" + base + "\npage=" + currentUrl + "\nhealth=" + base + "api/health\nselfheal=" + base + "api/selfheal/status\nselfhealLast=" + base + "api/selfheal/last";
            shareText("Agent Deck server+page bundle", bundle);
        } else if (which == 72) {
            shareLastHealthSummary();
        } else if (which == 73) {
            shareConnectionStateSummary();
        } else if (which == 74) {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("Agent Deck release notes URL", base + "api/docs?name=CHANGELOG"));
                Toast.makeText(this, "Release notes URL copied", Toast.LENGTH_SHORT).show();
            }
        } else if (which == 74) {
            copyText("Agent Deck release notes URL", base + "api/docs?name=CHANGELOG", "Release notes URL copied");
        } else if (which == 75) {
            shareText("Agent Deck release notes URL", base + "api/docs?name=CHANGELOG");
        } else if (which == 76) {
            copyText("Agent Deck README URL", base + "api/docs?name=README", "README URL copied");
        } else if (which == 77) {
            shareText("Agent Deck README URL", base + "api/docs?name=README");
        } else if (which == 78) {
            shareText("Agent Deck docs list URL", base + "api/docs?name=LIST");
        } else if (which == 79) {
            shareText("Agent Deck saved servers JSON", prefs().getString("saved_servers", "[]"));
        } else if (which == 80) {
            shareReleaseSummary();
        } else if (which == 81) {
            setServerFromClipboard();
        } else if (which == 82) {
            testConnection();
        } else if (which == 83) {
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(currentUrl)));
            } catch (Exception e) {
                Toast.makeText(this, "No browser available", Toast.LENGTH_LONG).show();
            }
        } else if (which == 84) {
            web.loadUrl(base + "api/selfheal/last");
        } else if (which == 85) {
            copyText("Agent Deck self-heal last URL", base + "api/selfheal/last", "Self-heal last URL copied");
        } else if (which == 86) {
            shareText("Agent Deck self-heal last URL", base + "api/selfheal/last");
        } else if (which == 87) {
            web.loadUrl(base + "term.html");
        } else if (which == 88) {
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, MIC_REQ);
            }
            web.loadUrl(base + "voice.html");
        } else if (which == 89) {
            web.loadUrl(base + "mobile-bar.html");
        } else if (which == 90) {
            web.loadUrl(base + "wake-watch.html");
        } else if (which == 91) {
            web.loadUrl(base + "crdt.html");
        } else if (which == 92) {
            startMicFeed();
        } else if (which == 93) {
            stopMicFeed();
        } else if (which == 94) {
            web.loadUrl(base + "companion.html");
        } else if (which == 95) {
            web.loadUrl(base + "sync.html");
        } else if (which == 96) {
            web.loadUrl(base + "traces.html");
        } else if (which == 97) {
            web.loadUrl(base + "usage.html");
        } else if (which == 98) {
            web.loadUrl(base + "providers.html");
        } else if (which == 99) {
            web.loadUrl(base + "sessions.html");
        } else if (which == 100) {
            web.loadUrl(base + "skills.html");
        } else if (which == 101) {
            web.loadUrl(base + "agents.html");
        } else if (which == 102) {
            web.loadUrl(base + "history.html");
        } else if (which == 103) {
            web.loadUrl(base + "queue.html");
        } else if (which == 104) {
            web.loadUrl(base + "logs.html");
        } else if (which == 105) {
            web.loadUrl(base + "settings.html");
        } else if (which == 106) {
            web.loadUrl(base + "metrics.html");
        } else if (which == 107) {
            web.loadUrl(base + "audit.html");
        } else if (which == 108) {
            web.loadUrl(base + "selfcheck.html");
        } else if (which == 109) {
            web.loadUrl(base + "local.html");
        } else if (which == 110) {
            web.loadUrl(base + "models.html");
        } else if (which == 111) {
            web.loadUrl(base + "docs.html");
        } else if (which == 112) {
            web.loadUrl(base + "mining.html");
        } else if (which == 113) {
            web.loadUrl(base + "fs.html");
        } else if (which == 114) {
            web.loadUrl(base + "remote.html");
        } else if (which == 115) {
            web.loadUrl(base + "agent.html");
        } else if (which == 116) {
            web.loadUrl(base + "voice.html");
        } else if (which == 117) {
            web.loadUrl(base + "modelstest.html");
        } else if (which == 118) {
            web.loadUrl(base + "oc.html");
        } else if (which == 119) {
            web.loadUrl(base + "mobilebar.html");
        } else if (which == 120) {
            web.loadUrl(base + "voiceturn.html");
        } else if (which == 121) {
            web.loadUrl(base + "wakewatch.html");
        } else if (which == 122) {
            web.loadUrl(base + "chat.html");
        } else if (which == 123) {
            web.loadUrl(base + "context.html");
        } else if (which == 124) {
            web.loadUrl(base + "hub.html");
        } else if (which == 125) {
            web.loadUrl(base + "spend.html");
        } else if (which == 126) {
            web.loadUrl(base + "usagemodels.html");
        } else if (which == 127) {
            web.loadUrl(base + "usagedaily.html");
        } else if (which == 128) {
            web.loadUrl(base + "companiondigest.html");
        } else if (which == 129) {
            web.loadUrl(base + "companionbriefing.html");
        } else if (which == 130) {
            web.loadUrl(base + "selfhealerrors.html");
        } else if (which == 131) {
            web.loadUrl(base + "selfhealstatus.html");
        } else if (which == 132) {
            web.loadUrl(base + "version.html");
        } else if (which == 133) {
            web.loadUrl(base + "selfheallast.html");
        } else if (which == 134) {
            web.loadUrl(base + "companionprofile.html");
        } else if (which == 135) {
            web.loadUrl(base + "selfupdatecheck.html");
        } else if (which == 136) {
            web.loadUrl(base + "work.html");
        } else if (which == 137) {
            web.loadUrl(base + "mcp.html");
        }
    }

    private void startMicFeed() {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO)
                != PackageManager.PERMISSION_GRANTED) {
            prefs().edit().putBoolean("pending_mic_start", true).apply();
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, MIC_FEED_REQ);
            return;
        }
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
                != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 9002);
        }
        Intent i = new Intent(this, MicFeedService.class).setAction(MicFeedService.ACTION_START);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            startForegroundService(i);
        } else {
            startService(i);
        }
        prefs().edit().putLong("mic_feed_last_start_ms", System.currentTimeMillis()).remove("mic_feed_last_error").apply();
        setStatus("Mic feed started", "#B7C7DD");
    }

    private void stopMicFeed() {
        Intent i = new Intent(this, MicFeedService.class).setAction(MicFeedService.ACTION_STOP);
        startService(i);
        prefs().edit().putLong("mic_feed_last_stop_ms", System.currentTimeMillis()).apply();
        setStatus("Mic feed stopped", "#B7C7DD");
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        boolean granted = grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED;
        if (requestCode == MIC_FEED_REQ) {
            prefs().edit().putBoolean("pending_mic_start", false).apply();
            if (granted) {
                startMicFeed();
            } else {
                prefs().edit().putString("mic_feed_last_error","Microphone permission denied").putLong("mic_feed_last_error_ms",System.currentTimeMillis()).apply();
                setStatus("Microphone permission denied", "#F28B82");
            }
        }
        if (requestCode == 9002) {
            if (!granted) {
                prefs().edit().putString("mic_feed_last_error","Notification permission denied (mic feed may be hidden)").putLong("mic_feed_last_error_ms",System.currentTimeMillis()).apply();
            }
        }
        if (requestCode == MIC_REQ) {
            if (pendingWebPermissionRequest != null) {
                if (granted) {
                    pendingWebPermissionRequest.grant(new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE});
                } else {
                    pendingWebPermissionRequest.deny();
                }
                pendingWebPermissionRequest = null;
            }
        }
    }

    private void runLastQuickAction() {
        int which = prefs().getInt("last_quick_action", -1);
        if (which < 0) {
            Toast.makeText(this, "No quick action saved yet", Toast.LENGTH_SHORT).show();
            return;
        }
        runQuickAction(which, normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL)));
    }

    private String htmlEscape(String s) {
        if (s == null) return "";
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\"", "&quot;");
    }

    private String connectionStateLabel() {
        long ok = prefs().getLong("last_health_ok_ms", 0);
        long err = prefs().getLong("last_error_ms", 0);
        if (ok <= 0 && err <= 0) return "UNKNOWN";
        if (ok >= err) return "CONNECTED";
        return "OFFLINE/ERROR";
    }

    private String localDiagnosticsSnapshot() {
        String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        String title = (web != null && web.getTitle() != null) ? web.getTitle() : currentPageTitle;
        String history = connectionHistoryText();
        String diag = diagnosticsJson();
        long now = System.currentTimeMillis();
        String status = "version=" + appVersion() + " (" + appVersionCode() + ")"
                + "\npackage=deck.agent.app"
                + "\nandroid=" + Build.VERSION.RELEASE + " (SDK " + Build.VERSION.SDK_INT + ")"
                + "\ndevice=" + Build.MANUFACTURER + " " + Build.MODEL
                + "\nconnectionState=" + connectionStateLabel()
                + "\nserver=" + base
                + "\ncurrentPage=" + currentUrl
                + "\npageTitle=" + (title == null ? "" : title)
                + "\nstatus=" + (statusBar == null ? "" : String.valueOf(statusBar.getText()))
                + "\nhealthAge=" + healthAgeLabel()
                + "\nlastHealthVersion=" + prefs().getString("last_health_version", "")
                + "\nlastHealthBase=" + prefs().getString("last_health_base", "")
                + "\nlastHealthLatencyMs=" + prefs().getLong("last_health_latency_ms", -1)
                + "\nlastErrorAge=" + lastErrorAgeLabel()
                + "\nlastError=" + lastErrorSummary()
                + "\nlastQuickAction=" + quickActionLabel(prefs().getInt("last_quick_action", -1)) + " (" + prefs().getInt("last_quick_action", -1) + ")"
                + "\nlastStripAction=" + stripActionLabel(prefs().getInt("last_strip_action", -1)) + " (" + prefs().getInt("last_strip_action", -1) + ")"
                + "\nuptimeMs=" + (now - appStartMs)
                + "\nstartupLocalHelp=" + prefs().getBoolean("startup_local_help", false)
                + "\nsavedServers=" + getSavedServers().size()
                + "\nconnectionHistoryCount=" + connectionHistoryCount();
        return "=== Agent Deck local diagnostics snapshot ===\n" + status
                + "\n\n=== connection history ===\n" + history
                + "\n\n=== diagnostics.json ===\n" + diag;
    }

    private void copyLocalDiagnosticsSnapshot() {
        try {
            String body = localDiagnosticsSnapshot();
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("Agent Deck local diagnostics snapshot", body));
                Toast.makeText(this, "Local diagnostics snapshot copied", Toast.LENGTH_SHORT).show();
            }
        } catch (Exception e) {
            Toast.makeText(this, "Copy failed: " + e, Toast.LENGTH_LONG).show();
        }
    }

    private void shareLocalDiagnosticsSnapshot() {
        try {
            shareText("Agent Deck local diagnostics snapshot", localDiagnosticsSnapshot());
        } catch (Exception e) {
            Toast.makeText(this, "Share failed: " + e, Toast.LENGTH_LONG).show();
        }
    }

    private void showLocalDiagnosticsPage() {
        String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        String snap = localDiagnosticsSnapshot();
        // Split snapshot into sections for display
        String status = "";
        String history = connectionHistoryText();
        String diag = diagnosticsJson();
        try {
            int h = snap.indexOf("\n\n=== connection history ===\n");
            if (h > 0) status = snap.substring("=== Agent Deck local diagnostics snapshot ===\n".length(), h);
        } catch (Exception ignored) { status = snap; }
        String state = connectionStateLabel();
        String stateColor = "CONNECTED".equals(state) ? "#60d394" : ("UNKNOWN".equals(state) ? "#f0c36a" : "#f0a36a");
        String html = "<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'>"
                + "<style>body{margin:0;font-family:sans-serif;background:#0b1220;color:#e6eef8;padding:16px;line-height:1.45}"
                + "h1{color:#60d394;font-size:22px;margin:0 0 8px}h2{font-size:15px;margin:18px 0 6px;color:#8be3b4}"
                + "pre{background:#121b2a;padding:10px;border-radius:10px;white-space:pre-wrap;word-break:break-word;border:1px solid #22314a}"
                + ".k{color:#9fb3c9}a{color:#8be3b4}.badge{display:inline-block;padding:4px 10px;border-radius:999px;font-weight:700;font-size:12px;background:#121b2a;border:1px solid #22314a}</style></head><body>"
                + "<h1>Agent Deck diagnostics (local)</h1>"
                + "<div class='k'>Built-in offline view. No server required.</div>"
                + "<div class='k'>Server: " + htmlEscape(base) + " • State: " + htmlEscape(state) + "</div>"
                + "<p><span class='badge' style='color:" + stateColor + ";border-color:" + stateColor + "'>State: " + htmlEscape(state) + "</span></p>"
                + "<p><a href='agentdeck://local-diagnostics'>Refresh diagnostics</a> &nbsp; "
                + "<a href='agentdeck://recheck-health'>Recheck health</a> &nbsp; "
                + "<a href='agentdeck://local-help'>Local help</a> &nbsp; "
                + "<a href='agentdeck://fix-connection'>Fix connection</a></p>"
                + "<p><a href='agentdeck://copy-diagnostics'>Copy diagnostics snapshot</a> &nbsp; "
                + "<a href='agentdeck://share-diagnostics'>Share diagnostics snapshot</a> &nbsp; "
                + "<a href='agentdeck://selfheal-last'>Self-heal last run</a> &nbsp; "
                + "<a href='agentdeck://quick-actions'>Quick actions</a></p>"
                + "<h2>Status</h2><pre>" + htmlEscape(status) + "</pre>"
                + "<h2>Connection history</h2><pre>" + htmlEscape(history) + "</pre>"
                + "<h2>Diagnostics JSON</h2><pre>" + htmlEscape(diag) + "</pre>"
                + "</body></html>";
        web.loadDataWithBaseURL(base, html, "text/html", "UTF-8", null);
        setStatus("Showing local diagnostics/logs", "#B7C7DD");
    }

    private void showLocalHelp() {
        String html = "<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'>"
                + "<style>body{margin:0;font-family:sans-serif;background:#0b1220;color:#e6eef8;padding:20px;line-height:1.5}"
                + "h1{color:#60d394}code,pre{background:#121b2a;padding:8px;border-radius:8px;display:block;white-space:pre-wrap}"
                + "a{color:#8be3b4}</style></head><body>"
                + "<h1>Agent Deck local help</h1>"
                + "<p>This page is built into the APK and works offline.</p>"
                + "<h3>Start server (Termux)</h3><pre>cd ~/agent-deck && python3 server.py --port 8099</pre>"
                + "<h3>Default URL</h3><pre>http://127.0.0.1:8099/</pre>"
                + "<h3>Quick checks</h3><pre>/api/health\n/api/selfheal/status\n/api/selfheal/last\n/api/docs?name=REBUILD-MAP</pre>"
                + "<p>If LAN access is needed, use your phone IP: <code>http://&lt;phone-ip&gt;:8099/</code></p>"
                + "<h3>Bottom strip (tap / long-press)</h3><pre>Tap: Home, Health, Docs, Logs, Fix, Menu\nLong-press any button for a contextual action menu with copy, share, export, and recovery choices.</pre>"
                + "<h3>Quick actions</h3><pre>Open Menu &gt; Quick actions (or long-press Menu) to browse actions by category: All, Open/show, Copy, Share, Export, Recovery/settings, Server/saved servers.</pre>"
                + "<p><a href='agentdeck://fix-connection'>Open Fix connection</a> &nbsp; "
                + "<a href='agentdeck://local-diagnostics'>Open local diagnostics</a> &nbsp; "
                + "<a href='agentdeck://copy-diagnostics'>Copy diagnostics snapshot</a> &nbsp; "
                + "<a href='agentdeck://share-diagnostics'>Share diagnostics snapshot</a> &nbsp; "
                + "<a href='agentdeck://quick-actions'>Browse quick actions</a></p>"
                + "<hr style='border:0;border-top:1px solid #22314a;margin:16px 0'>"
                + "<div class='k'>State: " + htmlEscape(connectionStateLabel()) + " • Server: " + htmlEscape(normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL))) + "<br>Page: " + htmlEscape(currentUrl) + "</div>"
                + "</body></html>";
        web.loadDataWithBaseURL("http://127.0.0.1:8099/", html, "text/html", "UTF-8", null);
        setStatus("Showing offline local help", "#B7C7DD");
    }

    private void showServerStatus() {
        final String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        Toast.makeText(this, "Checking server status...", Toast.LENGTH_SHORT).show();
        new Thread(() -> {
            long t0 = System.currentTimeMillis();
            String msg;
            boolean ok = false;
            try {
                java.net.URL url = new java.net.URL(base + "api/health");
                java.net.HttpURLConnection c = (java.net.HttpURLConnection) url.openConnection();
                c.setConnectTimeout(8000);
                c.setReadTimeout(8000);
                c.setRequestMethod("GET");
                c.setRequestProperty("Accept", "application/json");
                int code = c.getResponseCode();
                java.io.InputStream is = (code >= 200 && code < 400) ? c.getInputStream() : c.getErrorStream();
                java.io.ByteArrayOutputStream bos = new java.io.ByteArrayOutputStream();
                if (is != null) {
                    byte[] buf = new byte[1024]; int n; int total = 0;
                    while ((n = is.read(buf)) >= 0 && total < 16384) { bos.write(buf, 0, n); total += n; }
                    is.close();
                }
                c.disconnect();
                long ms = System.currentTimeMillis() - t0;
                String body = bos.toString("UTF-8");
                ok = code >= 200 && code < 300 && (body.contains("\"ok\":true") || body.contains("\"ok\": true"));
                String ver = extractJsonString(body, "version");
                String autoHealBlock = "";
                int ah = body == null ? -1 : body.indexOf("\"auto_heal\"");
                if (ah >= 0) {
                    String ahTs = extractJsonString(body.substring(ah), "ts");
                    if (ahTs != null && !ahTs.isEmpty()) autoHealBlock = " • heal " + ahTs;
                }
                if (ok) {
                    prefs().edit().putLong("last_health_ok_ms", System.currentTimeMillis())
                            .putString("last_health_version", ver == null ? "" : ver)
                            .putString("last_health_base", base)
                            .putLong("last_health_latency_ms", ms)
                            .putString("last_auto_heal_ts", autoHealBlock.replace(" • heal ",""))
                            .remove("last_error").remove("last_error_ms").apply();
                    retryDelayMs = 3000;
                    recordConnEvent("ok", base + (ver == null ? "" : " v" + ver) + " " + ms + "ms");
                    setStatus("CONNECTED • " + base + (ver == null ? "" : " • v" + ver) + " • " + ms + "ms • " + healthAgeLabel() + autoHealBlock, "#60D394");
                    updateActionStripState(true);
                } else {
                    prefs().edit().putString("last_error", "HTTP " + code).putLong("last_error_ms", System.currentTimeMillis()).apply();
                    recordConnEvent("http_error", base + " HTTP " + code);
                    setStatus("Server issue HTTP " + code + " • " + base, "#F0A36A");
                    updateActionStripState(false);
                }
                msg = "URL: " + base + "api/health\nHTTP: " + code + "\nLatency: " + ms + "ms\nVersion: " + (ver == null ? "(unknown)" : ver)
                        + "\n\n" + (body.length() > 1200 ? body.substring(0, 1200) + "..." : body);
            } catch (Exception e) {
                long ms = System.currentTimeMillis() - t0;
                prefs().edit().putString("last_error", String.valueOf(e)).putLong("last_error_ms", System.currentTimeMillis()).apply();
                recordConnEvent("offline", base + " " + e.getClass().getSimpleName());
                setStatus("OFFLINE/ERROR • " + base + " • " + e.getClass().getSimpleName(), "#F0A36A");
                updateActionStripState(false);
                msg = "URL: " + base + "api/health\nLatency: " + ms + "ms\nError: " + e;
            }
            final String fmsg = msg;
            final boolean fok = ok;
            final String titleHost = hostLabel(base);
            runOnUiThread(() -> new AlertDialog.Builder(MainActivity.this)
                    .setTitle((fok ? "Server OK" : "Server issue") + " • " + titleHost)
                    .setMessage(fmsg)
                    .setPositiveButton("OK", null)
                    .setNeutralButton("Copy", (d, w) -> {
                        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                        if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("Agent Deck status", fmsg));
                    })
                    .show());
        }).start();
    }

    private String startCommand() {
        // Keep default port explicit; user can edit if they run custom port.
        return "cd ~/agent-deck && python3 server.py --port 8099  # LAN: add --host 0.0.0.0";
    }

    private void setServerFromClipboard() {
        try {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            String text = (cm != null && cm.getPrimaryClip() != null && cm.getPrimaryClip().getItemCount() > 0)
                    ? String.valueOf(cm.getPrimaryClip().getItemAt(0).getText()) : "";
            String u = normalizeUrl(text);
            new AlertDialog.Builder(this)
                    .setTitle("Set server from clipboard?")
                    .setMessage(u)
                    .setPositiveButton("Use", (d, w) -> { rememberServer(u); currentUrl = u; web.loadUrl(u); })
                    .setNegativeButton("Cancel", null)
                    .show();
        } catch (Exception e) {
            Toast.makeText(this, "Clipboard URL failed: " + e, Toast.LENGTH_LONG).show();
        }
    }

    private void copyStartCommand() {
        String cmd = startCommand();
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null) {
            cm.setPrimaryClip(ClipData.newPlainText("Agent Deck start command", cmd));
            Toast.makeText(this, "Start command copied", Toast.LENGTH_SHORT).show();
        } else {
            Toast.makeText(this, cmd, Toast.LENGTH_LONG).show();
        }
    }

    private void openTermux() {
        try {
            Intent i = getPackageManager().getLaunchIntentForPackage("com.termux");
            if (i != null) {
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                startActivity(i);
                Toast.makeText(this, "Paste start command in Termux", Toast.LENGTH_SHORT).show();
                return;
            }
        } catch (Exception ignored) {}
        Toast.makeText(this, "Termux not found. Install/enable Termux, then run: " + startCommand(), Toast.LENGTH_LONG).show();
    }

    private void confirmClearWebData() {
        new AlertDialog.Builder(this)
                .setTitle("Clear web data?")
                .setMessage("Clears WebView cache, history, cookies, and form data. Server URL setting is kept.")
                .setPositiveButton("Clear", (d, w) -> clearWebData())
                .setNegativeButton("Cancel", null)
                .show();
    }

    private void confirmResetWebViewOnly() {
        new AlertDialog.Builder(this)
                .setTitle("Reset WebView only?")
                .setMessage("Clears WebView cache/history/cookies/storage and reloads the configured server home. App settings are kept.")
                .setPositiveButton("Reset", (d, w) -> resetWebViewOnly())
                .setNegativeButton("Cancel", null)
                .show();
    }

    private void resetWebViewOnly() {
        try {
            clearWebDataInternal();
            String home = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
            currentUrl = home;
            setStatus("WebView reset. Loading " + hostLabel(home) + "...", "#B7C7DD");
            web.loadUrl(home);
        } catch (Exception e) {
            Toast.makeText(this, "WebView reset failed: " + e, Toast.LENGTH_LONG).show();
        }
    }

    private void clearWebDataInternal() {
        if (web != null) {
            web.clearCache(true);
            web.clearHistory();
            web.clearFormData();
        }
        CookieManager cm = CookieManager.getInstance();
        if (cm != null) { cm.removeAllCookies(null); cm.flush(); }
        android.webkit.WebStorage.getInstance().deleteAllData();
    }

    private void clearWebData() {
        try {
            clearWebDataInternal();
            setStatus("Web data cleared", "#F0A36A");
            Toast.makeText(this, "Web data cleared", Toast.LENGTH_SHORT).show();
            if (web != null) web.loadUrl(normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL)));
        } catch (Exception e) {
            Toast.makeText(this, "Clear failed: " + e, Toast.LENGTH_LONG).show();
        }
    }

    private void confirmClearLastError() {
        new AlertDialog.Builder(this)
                .setTitle("Clear last error?")
                .setMessage("Removes the stored last error/age from this app (history entries remain).")
                .setPositiveButton("Clear", (d, w) -> {
                    prefs().edit().remove("last_error").remove("last_error_ms").apply();
                    Toast.makeText(this, "Last error cleared", Toast.LENGTH_SHORT).show();
                })
                .setNegativeButton("Cancel", null)
                .show();
    }

    private String lastHealthSummaryText() {
        String base = prefs().getString("last_health_base", "");
        String ver = prefs().getString("last_health_version", "");
        long ms = prefs().getLong("last_health_latency_ms", -1);
        return "healthAge=" + healthAgeLabel()
                + "\nversion=" + (ver == null || ver.isEmpty() ? "(none)" : ver)
                + "\nbase=" + (base == null || base.isEmpty() ? "(none)" : base)
                + "\nlatencyMs=" + ms;
    }

    private void copyLastHealthSummary() {
        String text = lastHealthSummaryText();
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null) {
            cm.setPrimaryClip(ClipData.newPlainText("Agent Deck last health summary", text));
            Toast.makeText(this, "Last health summary copied", Toast.LENGTH_SHORT).show();
        }
    }

    private void shareLastHealthSummary() {
        shareText("Agent Deck last health summary", lastHealthSummaryText());
    }

    private String connectionStateSummaryText() {
        String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        String title = (web != null && web.getTitle() != null) ? web.getTitle() : currentPageTitle;
        return "state=" + connectionStateLabel()
                + "\nserver=" + base
                + "\ncurrentPage=" + currentUrl
                + "\npageTitle=" + (title == null ? "" : title)
                + "\nhealthAge=" + healthAgeLabel()
                + "\nlastErrorAge=" + lastErrorAgeLabel()
                + "\nlastError=" + lastErrorSummary();
    }

    private void copyConnectionStateSummary() {
        String text = connectionStateSummaryText();
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null) {
            cm.setPrimaryClip(ClipData.newPlainText("Agent Deck connection state summary", text));
            Toast.makeText(this, "Connection state summary copied", Toast.LENGTH_SHORT).show();
        }
    }

    private void shareConnectionStateSummary() {
        shareText("Agent Deck connection state summary", connectionStateSummaryText());
    }

    private void copyServerPageStateBundle() {
        String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        String title = (web != null && web.getTitle() != null) ? web.getTitle() : currentPageTitle;
        String text = "JARVIS APK " + appVersion() + " (" + appVersionCode() + ")"
                + "\nstate=" + connectionStateLabel()
                + "\nserver=" + base
                + "\ncurrentPage=" + currentUrl
                + "\npageTitle=" + (title == null ? "" : title)
                + "\nhealthAge=" + healthAgeLabel()
                + "\nlastError=" + lastErrorSummary();
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null) {
            cm.setPrimaryClip(ClipData.newPlainText("Agent Deck server/page/state", text));
            Toast.makeText(this, "Server/page/state copied", Toast.LENGTH_SHORT).show();
        }
    }

    private void copyCurrentStatusLine() {
        String txt = statusBar == null ? "" : String.valueOf(statusBar.getText());
        if (txt == null || txt.trim().isEmpty()) txt = "(no status)";
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null) {
            cm.setPrimaryClip(ClipData.newPlainText("Agent Deck status", txt));
            Toast.makeText(this, "Status line copied", Toast.LENGTH_SHORT).show();
        }
    }

    private void copyLastError() {
        String err = prefs().getString("last_error", "");
        long ms = prefs().getLong("last_error_ms", 0);
        String text = (err == null || err.isEmpty()) ? "(no last error)" : (err + "\n age=" + lastErrorAgeLabel() + (ms > 0 ? "\n ts=" + ms : ""));
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null) {
            cm.setPrimaryClip(ClipData.newPlainText("Agent Deck last error", text));
            Toast.makeText(this, err == null || err.isEmpty() ? "No last error" : "Last error copied", Toast.LENGTH_SHORT).show();
        }
    }

    private void copyDiagnosticsJson() {
        try {
            String body = diagnosticsJson();
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("JARVIS diagnostics", body));
                Toast.makeText(this, "Diagnostics copied", Toast.LENGTH_SHORT).show();
            }
        } catch (Exception e) {
            Toast.makeText(this, "Copy failed: " + e, Toast.LENGTH_LONG).show();
        }
    }

    private void exportDiagnostics() {
        try {
            String body = diagnosticsJson();
            String name = "agent-deck-diagnostics-" + System.currentTimeMillis() + ".json";
            boolean ok = saveToDownloads(name, body);
            Toast.makeText(this, ok ? ("Saved " + name) : "Export failed", Toast.LENGTH_LONG).show();
        } catch (Exception e) {
            Toast.makeText(this, "Export failed: " + e, Toast.LENGTH_LONG).show();
        }
    }


    private void saveCurrentServer() {
        String u = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        rememberServer(u);
        recordConnEvent("setting", "saved_server_added=" + hostLabel(u));
        Toast.makeText(this, "Saved: " + u, Toast.LENGTH_SHORT).show();
    }

    private void copySavedServersJson() {
        String json = prefs().getString("saved_servers", "[]");
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null) {
            cm.setPrimaryClip(ClipData.newPlainText("Agent Deck saved servers", json));
            Toast.makeText(this, "Saved servers JSON copied", Toast.LENGTH_SHORT).show();
        }
    }

    private void confirmClearSavedServers() {
        int count = getSavedServers().size();
        new AlertDialog.Builder(this)
                .setTitle("Clear saved servers?")
                .setMessage("Remove " + count + " saved server(s) from this app? Current server URL is not changed.")
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Clear", (d, w) -> {
                    prefs().edit().putString("saved_servers", "[]").apply();
                    recordConnEvent("setting", "saved_servers=cleared");
                    Toast.makeText(this, "Saved servers cleared", Toast.LENGTH_SHORT).show();
                })
                .show();
    }

    private void showSavedServersTools() {
        final String[] items = new String[]{"Add current server", "Export servers to clipboard", "Import servers from clipboard"};
        new AlertDialog.Builder(this)
                .setTitle("Saved servers tools")
                .setItems(items, (d, which) -> {
                    if (which == 0) {
                        rememberServer(currentUrl);
                        Toast.makeText(this, "Saved: " + normalizeUrl(currentUrl), Toast.LENGTH_SHORT).show();
                    } else if (which == 1) {
                        String json = prefs().getString("saved_servers", "[]");
                        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                        if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("Agent Deck servers", json));
                        Toast.makeText(this, "Saved servers copied", Toast.LENGTH_SHORT).show();
                    } else if (which == 2) {
                        try {
                            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                            String text = (cm != null && cm.getPrimaryClip() != null && cm.getPrimaryClip().getItemCount() > 0)
                                    ? String.valueOf(cm.getPrimaryClip().getItemAt(0).getText()) : "[]";
                            org.json.JSONArray arr = new org.json.JSONArray(text);
                            java.util.List<String> next = getSavedServers();
                            for (int i = 0; i < arr.length(); i++) {
                                String u = normalizeUrl(arr.optString(i, ""));
                                if (u != null && !u.isEmpty() && !next.contains(u)) next.add(u);
                            }
                            saveServers(next);
                            Toast.makeText(this, "Imported servers: " + arr.length(), Toast.LENGTH_SHORT).show();
                        } catch (Exception e) {
                            Toast.makeText(this, "Import failed: clipboard must be JSON array", Toast.LENGTH_LONG).show();
                        }
                    }
                })
                .setNegativeButton("Close", null)
                .show();
    }

    private void showSavedServers() {
        final java.util.List<String> servers = getSavedServers();
        final String current = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        final String[] labels = new String[servers.size()];
        for (int i = 0; i < servers.size(); i++) {
            String u = servers.get(i);
            String suffix = "";
            if (u.equals(current)) suffix = "  (current, health " + healthAgeLabel() + ")";
            labels[i] = (u.equals(current) ? "● " : "  ") + u + suffix;
        }
        new AlertDialog.Builder(this)
                .setTitle("Saved servers")
                .setItems(labels, (d, which) -> {
                    final String selected = servers.get(which);
                    new AlertDialog.Builder(this)
                            .setTitle(selected)
                            .setItems(new String[]{"Use this server", "Remove", "Copy"}, (d2, action) -> {
                                if (action == 0) {
                                    rememberServer(selected);
                                    currentUrl = selected;
                                    setStatus("Server set to " + selected, "#60D394");
                                    web.loadUrl(selected);
                                } else if (action == 1) {
                                    java.util.List<String> next = getSavedServers();
                                    next.remove(selected);
                                    if (next.isEmpty()) next.add(DEFAULT_URL);
                                    saveServers(next);
                                    if (selected.equals(normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL)))) {
                                        rememberServer(next.get(0));
                                        currentUrl = next.get(0);
                                        web.loadUrl(currentUrl);
                                    }
                                    Toast.makeText(MainActivity.this, "Removed server", Toast.LENGTH_SHORT).show();
                                } else {
                                    ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                                    if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("Agent Deck URL", selected));
                                }
                            })
                            .show();
                })
                .setNeutralButton("Add/Export/Import", (d, w) -> showSavedServersTools())
                .setNegativeButton("Close", null)
                .show();
    }
    private void showServerPresets() {
        final String[] labels = new String[]{
                "Local Termux (127.0.0.1:8099)",
                "Local Termux (127.0.0.1:8080)",
                "Android emulator host (10.0.2.2:8099)",
                "LAN template (192.168.1.2:8099)"
        };
        final String[] urls = new String[]{
                "http://127.0.0.1:8099/",
                "http://127.0.0.1:8080/",
                "http://10.0.2.2:8099/",
                "http://192.168.1.2:8099/"
        };
        new AlertDialog.Builder(this)
                .setTitle("Server presets")
                .setItems(labels, (d, which) -> {
                    if (which == 3) {
                        // LAN template: open dialog prefilled so user can edit IP
                        prefs().edit().putString(KEY_URL, urls[which]).apply();
                        showUrlDialog(false);
                        return;
                    }
                    String u = normalizeUrl(urls[which]);
                    rememberServer(u);
                    currentUrl = u;
                    setStatus("Server set to " + u, "#60D394");
                    web.loadUrl(u);
                })
                .setNegativeButton("Cancel", null)
                .show();
    }

    private void useCurrentPageAsServer() {
        String candidate = currentUrl;
        if (candidate == null || candidate.trim().isEmpty()) candidate = web == null ? DEFAULT_URL : web.getUrl();
        if (candidate == null || candidate.trim().isEmpty()) {
            Toast.makeText(this, "No current page URL", Toast.LENGTH_SHORT).show();
            return;
        }
        try {
            Uri u = Uri.parse(candidate);
            String scheme = u.getScheme();
            String host = u.getHost();
            if ((!"http".equals(scheme) && !"https".equals(scheme)) || host == null || host.isEmpty()) {
                Toast.makeText(this, "Current page is not a valid server URL", Toast.LENGTH_LONG).show();
                return;
            }
            String base = scheme + "://" + host + ((u.getPort() > 0) ? (":" + u.getPort()) : "") + "/";
            final String normalized = normalizeUrl(base);
            new AlertDialog.Builder(this)
                .setTitle("Use this page as server?")
                .setMessage(normalized)
                .setPositiveButton("Save", (d, w) -> {
                    rememberServer(normalized);
                    currentUrl = normalized;
                    setStatus("Server set to " + normalized, "#60D394");
                    web.loadUrl(normalized);
                })
                .setNegativeButton("Cancel", null)
                .show();
        } catch (Exception e) {
            Toast.makeText(this, "Could not use current page: " + e, Toast.LENGTH_LONG).show();
        }
    }

    private void testConnection() {
        final String base = normalizeUrl(prefs().getString(KEY_URL, DEFAULT_URL));
        Toast.makeText(this, "Testing connection...", Toast.LENGTH_SHORT).show();
        new Thread(() -> {
            String result;
            boolean ok = false;
            try {
                java.net.URL url = new java.net.URL(base + "api/health");
                java.net.HttpURLConnection c = (java.net.HttpURLConnection) url.openConnection();
                c.setConnectTimeout(8000);
                c.setReadTimeout(8000);
                c.setRequestMethod("GET");
                c.setRequestProperty("Accept", "application/json");
                int code = c.getResponseCode();
                java.io.InputStream is = (code >= 200 && code < 400) ? c.getInputStream() : c.getErrorStream();
                java.io.ByteArrayOutputStream bos = new java.io.ByteArrayOutputStream();
                if (is != null) {
                    byte[] buf = new byte[1024];
                    int n;
                    int total = 0;
                    while ((n = is.read(buf)) >= 0 && total < 8192) { bos.write(buf, 0, n); total += n; }
                    is.close();
                }
                c.disconnect();
                String body = bos.toString("UTF-8");
                ok = code >= 200 && code < 300 && (body.contains("\"ok\":true") || body.contains("\"ok\": true"));
                result = "HTTP " + code + (ok ? " OK" : "") + "\n" + base + "api/health";
                if (body.length() > 180) body = body.substring(0, 180) + "...";
                result += "\n\n" + body;
            } catch (Exception e) {
                result = "Connection failed\n" + base + "api/health\n\n" + e;
            }
            final String msg = result;
            final boolean okFinal = ok;
            runOnUiThread(() -> new AlertDialog.Builder(MainActivity.this)
                    .setTitle(okFinal ? "Connection OK" : "Connection issue")
                    .setMessage(msg)
                    .setPositiveButton("OK", null)
                    .show());
        }).start();
    }

    private void showUrlDialog() { showUrlDialog(false); }

    private void showUrlDialog(boolean firstRun) {
        final EditText input = new EditText(this);
        input.setInputType(InputType.TYPE_TEXT_VARIATION_URI);
        String existing = prefs().getString(KEY_URL, DEFAULT_URL);
        input.setText(existing == null || existing.isEmpty() ? DEFAULT_URL : existing);
        input.setSelectAllOnFocus(true);
        AlertDialog.Builder b = new AlertDialog.Builder(this)
            .setTitle(firstRun ? "Set Agent Deck server" : "Agent Deck server URL")
            .setMessage("Enter the Agent Deck server URL.\n\nLocal (Termux): http://127.0.0.1:8099/\nLAN: http://<phone-ip>:8099/\n\nStart server: cd ~/agent-deck && python3 server.py --port 8099")
            .setView(input)
            .setPositiveButton("Save", (d, w) -> {
                String u = normalizeUrl(input.getText().toString());
                rememberServer(u);
                currentUrl = u;
                web.loadUrl(u);
            })
            .setNeutralButton("Use default", (d, w) -> {
                rememberServer(DEFAULT_URL);
                currentUrl = DEFAULT_URL;
                web.loadUrl(DEFAULT_URL);
            });
        if (!firstRun) {
            b.setNegativeButton("Cancel", null);
        } else {
            b.setCancelable(false);
        }
        b.show();
    }

    private int dp(int value) {
        float density = getResources().getDisplayMetrics().density;
        return Math.round(value * density);
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack()) {
            web.goBack();
            return;
        }
        long now = System.currentTimeMillis();
        if (now - lastBackMs < 1500) {
            super.onBackPressed();
        } else {
            lastBackMs = now;
            Toast.makeText(this, "Press back again to exit", Toast.LENGTH_SHORT).show();
        }
    }

    @Override
    protected void onDestroy() {
        healthHandler.removeCallbacks(healthTick);
        if (web != null) {
            web.stopLoading();
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }
}
