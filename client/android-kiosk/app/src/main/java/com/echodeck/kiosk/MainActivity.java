package com.echodeck.kiosk;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {

    private static final String GOOGLE_HOME_PACKAGE = "com.google.android.apps.chromecast.app";
    private static final int MAX_ICS_BYTES = 2 * 1024 * 1024;

    private WebView webView;
    private final ExecutorService networkExecutor = Executors.newSingleThreadExecutor();

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        requestWindowFeature(Window.FEATURE_NO_TITLE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE);

        webView = new WebView(this);
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE);
        settings.setCacheMode(WebSettings.LOAD_DEFAULT);

        webView.setWebViewClient(new WebViewClient());
        webView.addJavascriptInterface(new AndroidBridge(), "AndroidBridge");

        setContentView(webView);
        applyImmersiveMode();
        webView.loadUrl("file:///android_asset/web/index.html");
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) {
            applyImmersiveMode();
        }
    }

    @Override
    protected void onDestroy() {
        networkExecutor.shutdownNow();
        if (webView != null) {
            webView.destroy();
        }
        super.onDestroy();
    }

    @SuppressWarnings("deprecation")
    private void applyImmersiveMode() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            WindowInsetsController controller = getWindow().getInsetsController();
            if (controller != null) {
                controller.hide(WindowInsets.Type.statusBars() | WindowInsets.Type.navigationBars());
                controller.setSystemBarsBehavior(
                    WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                );
            }
        } else {
            getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                    | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                    | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                    | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                    | View.SYSTEM_UI_FLAG_FULLSCREEN
            );
        }
    }

    public class AndroidBridge {

        @JavascriptInterface
        public void openGoogleHome() {
            Intent launchIntent = getPackageManager().getLaunchIntentForPackage(GOOGLE_HOME_PACKAGE);
            if (launchIntent != null) {
                launchIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                startActivity(launchIntent);
            } else {
                runOnUiThread(() -> Toast.makeText(
                    MainActivity.this,
                    "Google Home no está instalado",
                    Toast.LENGTH_SHORT
                ).show());
            }
        }

        @JavascriptInterface
        public void fetchTextAsync(final String urlString, final String callbackId) {
            if (urlString == null || (!urlString.startsWith("https://") && !urlString.startsWith("http://"))) {
                deliverFetchResult(callbackId, false, "URL no permitida");
                return;
            }

            networkExecutor.execute(() -> {
                HttpURLConnection conn = null;
                try {
                    URL url = new URL(urlString);
                    conn = (HttpURLConnection) url.openConnection();
                    conn.setRequestMethod("GET");
                    conn.setConnectTimeout(8000);
                    conn.setReadTimeout(8000);
                    conn.setInstanceFollowRedirects(true);

                    int code = conn.getResponseCode();
                    if (code < 200 || code >= 300) {
                        deliverFetchResult(callbackId, false, "HTTP " + code);
                        return;
                    }

                    try (InputStream in = conn.getInputStream();
                         ByteArrayOutputStream out = new ByteArrayOutputStream()) {
                        byte[] buf = new byte[4096];
                        int total = 0;
                        int n;
                        while ((n = in.read(buf)) != -1) {
                            total += n;
                            if (total > MAX_ICS_BYTES) {
                                deliverFetchResult(callbackId, false, "Respuesta demasiado grande");
                                return;
                            }
                            out.write(buf, 0, n);
                        }
                        String body = out.toString(StandardCharsets.UTF_8.name());
                        deliverFetchResult(callbackId, true, body);
                    }
                } catch (Exception ex) {
                    deliverFetchResult(callbackId, false, ex.getMessage() != null ? ex.getMessage() : "Error de red");
                } finally {
                    if (conn != null) {
                        conn.disconnect();
                    }
                }
            });
        }
    }

    private void deliverFetchResult(final String callbackId, final boolean ok, final String payload) {
        if (webView == null) return;
        final String js = "window.__onAndroidFetchResult && window.__onAndroidFetchResult("
            + JSONObject.quote(callbackId)
            + ", "
            + ok
            + ", "
            + JSONObject.quote(payload != null ? payload : "")
            + ");";
        webView.post(() -> webView.evaluateJavascript(js, null));
    }
}
