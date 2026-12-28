package deck.agent.app;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.media.MediaRecorder;
import android.os.Build;
import android.os.IBinder;
import android.util.Base64;

import java.io.File;
import java.io.FileInputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/**
 * Foreground service that records short microphone chunks and streams them to
 * {@code POST /api/voice/wake-watch/feed-audio} so the server-side
 * {@link deck.agent.app.WakeWatcher} (via {@code WakeWatcher.feed}) can run
 * continuously without the wake-watch web page being open.
 *
 * Each recorded chunk is base64-encoded and posted together with the elapsed
 * sim time (dt) so the watcher's cooldown / command window advance correctly.
 * Feed failures never stop the loop; permission errors surface via status toasts
 * from MainActivity.
 */
public class MicFeedService extends Service {
    public static final String ACTION_START = "deck.agent.app.ACTION_START_MIC_FEED";
    public static final String ACTION_STOP = "deck.agent.app.ACTION_STOP_MIC_FEED";

    private static final int NOTIF_ID = 9001;
    private static final String CHANNEL_ID = "deck.micfeed";
    private static final String CHANNEL_NAME = "Agent Deck microphone feed";
    private static final long CHUNK_MS = 1000;

    private static final String PREFS = "deck";
    private static final String KEY_URL = "server_url";
    private static final String DEFAULT_URL = "http://127.0.0.1:8099/";

    private volatile boolean running = false;
    private Thread loop;
    private MediaRecorder recorder;
    private File chunkFile;
    private long lastFeedMs = 0;

    @Override
    public void onCreate() {
        super.onCreate();
        ensureNotificationChannel();
        chunkFile = new File(getCacheDir(), "deck_mic_chunk.m4a");
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent != null ? intent.getAction() : null;
        if (ACTION_STOP.equals(action)) {
            stopLoop();
            stopForeground(true);
            stopSelf();
            return Service.START_NOT_STICKY;
        }
        if (!running) {
            startLoop();
        }
        return Service.START_NOT_STICKY;
    }

    @Override
    public void onDestroy() {
        stopLoop();
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    private void startLoop() {
        if (running) return;
        running = true;
        lastFeedMs = System.currentTimeMillis();
        postJson("/api/voice/wake-watch", "{\"action\":\"start\"}");
        loop = new Thread(this::feedLoop, "deck-mic-feed");
        loop.start();
        Notification notif = buildNotification("Mic feed running",
                "Recording chunks to /api/voice/wake-watch/feed-audio");
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(NOTIF_ID, notif, android.content.pm.ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE);
        } else {
            startForeground(NOTIF_ID, notif);
        }
    }

    private void stopLoop() {
        if (!running) return;
        running = false;
        try {
            if (loop != null) loop.join(2000);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        loop = null;
        releaseRecorder();
        postJson("/api/voice/wake-watch", "{\"action\":\"stop\"}");
        stopForeground(true);
    }

    private void feedLoop() {
        while (running) {
            long now = System.currentTimeMillis();
            double dt = (now - lastFeedMs) / 1000.0;
            lastFeedMs = now;
            if (dt <= 0) dt = 0.2;
            if (recordChunk()) {
                postJson("/api/voice/wake-watch/feed-audio",
                        "{\"audio_b64\":\"" + readB64(chunkFile) + "\",\"format\":\"audio/mp4\",\"dt\":" + dt + "}");
            }
        }
    }

    private boolean recordChunk() {
        releaseRecorder();
        recorder = new MediaRecorder();
        try {
            recorder.setAudioSource(MediaRecorder.AudioSource.MIC);
            recorder.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4);
            recorder.setAudioEncoder(MediaRecorder.AudioEncoder.AAC);
            recorder.setOutputFile(chunkFile.getAbsolutePath());
            recorder.prepare();
            recorder.start();
        } catch (Exception e) {
            releaseRecorder();
            return false;
        }
        sleepUninterruptibly(CHUNK_MS);
        releaseRecorder();
        return chunkFile.exists() && chunkFile.length() > 0;
    }

    private void releaseRecorder() {
        if (recorder != null) {
            try {
                recorder.reset();
            } catch (Exception ignored) {
            }
            try {
                recorder.release();
            } catch (Exception ignored) {
            }
            recorder = null;
        }
    }

    private String readB64(File f) {
        try {
            byte[] data = new byte[(int) f.length()];
            FileInputStream in = new FileInputStream(f);
            try {
                int n = in.read(data);
                if (n < data.length) {
                    byte[] tmp = new byte[n];
                    System.arraycopy(data, 0, tmp, 0, n);
                    data = tmp;
                }
            } finally {
                in.close();
            }
            return Base64.encodeToString(data, Base64.NO_WRAP);
        } catch (Exception e) {
            return "";
        }
    }

    private boolean postJson(String path, String json) {
        try {
            SharedPreferences p = getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            String base = p.getString(KEY_URL, DEFAULT_URL);
            if (base == null || base.trim().isEmpty()) base = DEFAULT_URL;
            String target = base.endsWith("/") ? base + path.substring(1) : base + path;
            URL url = new URL(target);
            HttpURLConnection conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("POST");
            conn.setRequestProperty("Content-Type", "application/json");
            conn.setConnectTimeout(8000);
            conn.setReadTimeout(10000);
            conn.setDoOutput(true);
            OutputStream os = conn.getOutputStream();
            os.write(json.getBytes("UTF-8"));
            os.flush();
            os.close();
            int code = conn.getResponseCode();
            try { if (conn.getInputStream() != null) conn.getInputStream().close(); } catch (Exception ignored) {}
            try { if (conn.getErrorStream() != null) conn.getErrorStream().close(); } catch (Exception ignored) {}
            conn.disconnect();
            p.edit().putLong("mic_feed_last_ok_ms", System.currentTimeMillis())
                    .putInt("mic_feed_last_code", code)
                    .remove("mic_feed_last_error").apply();
            return code >= 200 && code < 300;
        } catch (Exception e) {
            try {
                SharedPreferences p = getSharedPreferences(PREFS, Context.MODE_PRIVATE);
                p.edit().putLong("mic_feed_last_error_ms", System.currentTimeMillis())
                        .putString("mic_feed_last_error", String.valueOf(e)).apply();
            } catch (Exception ignored) {}
            return false;
        }
    }

    private void sleepUninterruptibly(long ms) {
        long end = System.currentTimeMillis() + ms;
        while (running && System.currentTimeMillis() < end) {
            try {
                Thread.sleep(200);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return;
            }
        }
    }

    private void ensureNotificationChannel() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return;
        NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return;
        if (nm.getNotificationChannel(CHANNEL_ID) == null) {
            NotificationChannel ch = new NotificationChannel(CHANNEL_ID, CHANNEL_NAME,
                    NotificationManager.IMPORTANCE_LOW);
            ch.setDescription("Agent Deck continuous microphone feed to the wake watcher.");
            nm.createNotificationChannel(ch);
        }
    }

    private Notification buildNotification(String title, String text) {
        Notification.Builder b = new Notification.Builder(getApplicationContext(), CHANNEL_ID)
                .setContentTitle(title)
                .setContentText(text)
                .setSmallIcon(android.R.drawable.stat_notify_sync)
                .setOngoing(true);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            b.setChannelId(CHANNEL_ID);
        }
        return b.build();
    }
}
