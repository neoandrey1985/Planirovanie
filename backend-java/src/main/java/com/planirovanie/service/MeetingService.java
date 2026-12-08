package com.planirovanie.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;

/** Access tokens for the in-app LiveKit room and names of stored recordings. */
@Service
public class MeetingService {

    public static final Set<String> RITUALS = Set.of("daily", "grooming", "demo", "retro", "pi");

    private final ObjectMapper json = new ObjectMapper();
    private final String apiKey;
    private final String apiSecret;
    private final long ttlSeconds;
    private final Path recordingsDir;

    public MeetingService(
            @Value("${app.meetings.api-key:planirovanie}") String apiKey,
            @Value("${app.meetings.api-secret:planirovanie-livekit-dev-secret-32b}") String apiSecret,
            @Value("${app.meetings.ttl-seconds:14400}") long ttlSeconds,
            @Value("${app.meetings.recordings-dir:data/recordings}") String recordingsDir) {
        this.apiKey = apiKey;
        this.apiSecret = apiSecret;
        this.ttlSeconds = ttlSeconds;
        this.recordingsDir = Path.of(recordingsDir).toAbsolutePath().normalize();
    }

    public static String roomName(String ritual) {
        if (ritual == null || !RITUALS.contains(ritual)) {
            throw new IllegalArgumentException("unknown ritual");
        }
        return "ritual-" + ritual;
    }

    /** Ritual id or a user-created room id (`c` + lowercase letters and digits). */
    public static String roomKey(String ritual, String room) {
        if (ritual != null && !ritual.isBlank()) return roomName(ritual);
        if (room != null && room.matches("c[a-z0-9]{4,24}")) return "custom-" + room;
        throw new IllegalArgumentException("unknown room");
    }

    public static void checkRoomId(String id) {
        if (id != null && (RITUALS.contains(id) || id.matches("c[a-z0-9]{4,24}"))) return;
        throw new IllegalArgumentException("unknown room");
    }

    public String token(String room, String identity, String displayName, boolean canPublish, boolean roomAdmin) {
        String who = (identity == null || identity.isBlank()) ? "user" : identity.trim();
        long now = System.currentTimeMillis() / 1000L;
        Map<String, Object> video = new LinkedHashMap<>();
        video.put("roomJoin", true);
        video.put("room", room);
        video.put("canPublish", canPublish);
        video.put("canSubscribe", true);
        video.put("canPublishData", true);
        video.put("roomAdmin", roomAdmin);
        Map<String, Object> claims = new LinkedHashMap<>();
        claims.put("iss", apiKey);
        claims.put("sub", who);
        claims.put("nbf", now - 10);
        claims.put("exp", now + ttlSeconds);
        if (displayName != null && !displayName.isBlank()) claims.put("name", displayName.trim());
        claims.put("video", video);
        return sign(claims);
    }

    public Path recordingsDir() {
        return recordingsDir;
    }

    public static boolean recordingNameOk(String name) {
        return name != null && name.matches("(?:daily|grooming|demo|retro|pi|c[a-z0-9]{4,24})-s\\d+-\\d+\\.webm");
    }

    String sign(Map<String, Object> claims) {
        try {
            String header = b64("{\"alg\":\"HS256\",\"typ\":\"JWT\"}".getBytes(StandardCharsets.UTF_8));
            String payload = b64(json.writeValueAsBytes(claims));
            String input = header + "." + payload;
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(apiSecret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
            String sig = b64(mac.doFinal(input.getBytes(StandardCharsets.UTF_8)));
            return input + "." + sig;
        } catch (Exception e) {
            throw new IllegalStateException("meeting token", e);
        }
    }

    private static String b64(byte[] data) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(data);
    }

    public void ensureDir() throws java.io.IOException {
        Files.createDirectories(recordingsDir);
    }
}
