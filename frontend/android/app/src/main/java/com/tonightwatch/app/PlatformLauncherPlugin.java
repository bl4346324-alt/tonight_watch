package com.tonightwatch.app;

import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.net.Uri;
import android.util.Log;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * 平台唤起插件：先试平台深链，再试已安装应用/选择器，最后回落 https 网页。
 * 返回 { opened: boolean, via: 'deeplink' | 'chooser' | 'https' | 'none' }。
 */
@CapacitorPlugin(name = "PlatformLauncher")
public class PlatformLauncherPlugin extends Plugin {
    private static final String TAG = "PlatformLauncher";

    /** platform -> { scheme, host, packageName }，host / packageName 可为空字符串。 */
    private static final Map<String, String[]> PLATFORM_TARGETS = new HashMap<>();

    static {
        PLATFORM_TARGETS.put("bilibili", new String[] { "bilibili", "video", "tv.danmaku.bili" });
        PLATFORM_TARGETS.put("xiaoyuzhou", new String[] { "xiaoyuzhou", "episode", "fm.xiaoyuzhou.app" });
        PLATFORM_TARGETS.put("douban", new String[] { "douban", "subject", "com.douban.frodo" });
        PLATFORM_TARGETS.put("youtube", new String[] { "vnd.youtube", "", "com.google.android.youtube" });
        PLATFORM_TARGETS.put("iqiyi", new String[] { "iqiyi", "", "com.qiyi.video" });
        PLATFORM_TARGETS.put("youku", new String[] { "youku", "", "com.youku.phone" });
        PLATFORM_TARGETS.put("tencent", new String[] { "tenvideo", "", "com.tencent.qqlive" });
        PLATFORM_TARGETS.put("netease", new String[] { "orpheus", "", "com.netease.cloudmusic" });
        // Android 无 Apple Podcasts 客户端，深链不可达时自然回落 https(Apple Podcasts 网页)。
        PLATFORM_TARGETS.put("apple_podcasts", new String[] { "podcasts", "", "" });
    }

    @PluginMethod
    public void openMedia(PluginCall call) {
        String platform = normalize(call.getString("platform"));
        String playUrl = normalize(call.getString("playUrl"));
        String fallbackUrl = normalize(call.getString("fallbackUrl"));

        // 1. 已知平台：先试平台深链（含已安装目标包的显式 Intent）。
        String[] target = platform == null ? null : PLATFORM_TARGETS.get(platform.toLowerCase(Locale.ROOT));
        if (target != null) {
            String deepLink = buildDeepLink(target[0], target[1], playUrl);
            Intent deepIntent = viewIntent(deepLink, null);
            if (deepIntent != null && canHandle(deepIntent) && start(deepIntent)) {
                resolve(call, true, "deeplink");
                return;
            }
            String packageName = target[2];
            if (!packageName.isEmpty() && isInstalled(packageName)) {
                Intent packageIntent = viewIntent(deepLink, packageName);
                if (packageIntent != null && canHandle(packageIntent) && start(packageIntent)) {
                    resolve(call, true, "deeplink");
                    return;
                }
            }
        }

        // 2. 用 playUrl 查包管理器：多个可处理应用弹选择器，唯一应用直接打开。
        Intent playIntent = viewIntent(playUrl, null);
        if (playIntent != null && canHandle(playIntent) && startWithChooserIfNeeded(playIntent)) {
            resolve(call, true, "chooser");
            return;
        }

        // 3. 回落 https 网页。
        Intent webIntent = viewIntent(httpUrl(fallbackUrl), null);
        if (webIntent != null && canHandle(webIntent) && start(webIntent)) {
            resolve(call, true, "https");
            return;
        }

        // 4. 全部失败。
        resolve(call, false, "none");
    }

    private static String buildDeepLink(String scheme, String host, String playUrl) {
        String prefix = scheme + "://";
        if (playUrl == null || playUrl.isEmpty()) {
            return prefix;
        }
        if (playUrl.regionMatches(true, 0, prefix, 0, prefix.length())) {
            return playUrl;
        }
        String encoded = Uri.encode(playUrl);
        if (host == null || host.isEmpty()) {
            return prefix + "?url=" + encoded;
        }
        return prefix + host + "/?url=" + encoded;
    }

    private static String httpUrl(String url) {
        if (url == null) {
            return null;
        }
        String lower = url.toLowerCase(Locale.ROOT);
        return lower.startsWith("http://") || lower.startsWith("https://") ? url : null;
    }

    private static Intent viewIntent(String url, String packageName) {
        if (url == null || url.isEmpty()) {
            return null;
        }
        Intent intent = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
        intent.addCategory(Intent.CATEGORY_BROWSABLE);
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        if (packageName != null && !packageName.isEmpty()) {
            intent.setPackage(packageName);
        }
        return intent;
    }

    private boolean canHandle(Intent intent) {
        try {
            List<ResolveInfo> matches = getContext().getPackageManager().queryIntentActivities(intent, 0);
            return matches != null && !matches.isEmpty();
        } catch (Exception ex) {
            Log.w(TAG, "queryIntentActivities failed", ex);
            return false;
        }
    }

    private boolean isInstalled(String packageName) {
        try {
            getContext().getPackageManager().getPackageInfo(packageName, 0);
            return true;
        } catch (PackageManager.NameNotFoundException ex) {
            return false;
        }
    }

    private boolean start(Intent intent) {
        try {
            getContext().startActivity(intent);
            return true;
        } catch (ActivityNotFoundException | SecurityException ex) {
            Log.w(TAG, "startActivity failed: " + intent, ex);
            return false;
        }
    }

    private boolean startWithChooserIfNeeded(Intent intent) {
        List<ResolveInfo> matches = getContext().getPackageManager().queryIntentActivities(intent, 0);
        Intent target = matches != null && matches.size() > 1
                ? Intent.createChooser(intent, "选择应用打开")
                : intent;
        return start(target);
    }

    private static void resolve(PluginCall call, boolean opened, String via) {
        JSObject result = new JSObject();
        result.put("opened", opened);
        result.put("via", via);
        call.resolve(result);
    }

    private static String normalize(String value) {
        if (value == null) {
            return null;
        }
        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }
}
