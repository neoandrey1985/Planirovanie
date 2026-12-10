package com.planirovanie.web;

import com.planirovanie.entity.UserSession;
import com.planirovanie.service.MeetingService;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;

/** In-app ritual rooms: LiveKit token and a stored recording of the meeting. */
@RestController
@RequestMapping("/api/meetings")
public class MeetingController {

    private final MeetingService meetings;

    public MeetingController(MeetingService meetings) {
        this.meetings = meetings;
    }

    @GetMapping("/token")
    public Map<String, Object> token(@RequestParam(required = false) String ritual,
                                     @RequestParam(required = false) String room,
                                     @RequestParam(defaultValue = "1") String publish,
                                     @RequestParam(defaultValue = "0") String host,
                                     @RequestParam(required = false) String name,
                                     HttpServletRequest req) {
        UserSession session = session(req);
        String role = session == null ? "GUEST" : session.role;
        boolean held = "0".equals(publish);
        boolean editorish = "EDITOR".equals(role) || "ADMIN".equals(role);
        // Guests may publish after admit / when wait is off; signed-in VIEWER stays observer.
        boolean canPublish = !held && (session == null || editorish);
        boolean wantHost = "1".equals(host) || "true".equalsIgnoreCase(host);
        boolean admin = "ADMIN".equals(role) || (wantHost && editorish);
        String display = cleanName(name);
        String identity;
        if (session != null) {
            identity = session.username;
            if (display.isBlank()) display = identity;
        } else {
            String slug = display.isBlank() ? "guest" : slug(display);
            identity = "guest-" + slug + "-" + UUID.randomUUID().toString().replace("-", "").substring(0, 8);
            if (display.isBlank()) display = "Гость";
        }
        String liveRoom;
        String token;
        try {
            liveRoom = MeetingService.roomKey(ritual, room);
            token = meetings.token(liveRoom, identity, display, canPublish, admin);
        } catch (IllegalArgumentException e) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "unknown room");
        }
        String proto = header(req, "X-Forwarded-Proto");
        boolean secure = req.isSecure() || "https".equalsIgnoreCase(proto);
        String hostHdr = header(req, "Host");
        if (hostHdr == null || hostHdr.isBlank()) hostHdr = req.getServerName();
        String url = (secure ? "wss://" : "ws://") + hostHdr;
        return Map.of(
                "url", url,
                "token", token,
                "room", liveRoom,
                "canPublish", canPublish,
                "canAdmin", admin,
                "identity", identity,
                "name", display,
                "guest", session == null);
    }

    @PostMapping(value = "/recordings", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public Map<String, Object> upload(@RequestParam String ritual,
                                      @RequestParam(defaultValue = "0") int sprint,
                                      @RequestParam("file") MultipartFile file) throws Exception {
        try {
            MeetingService.checkRoomId(ritual);
        } catch (IllegalArgumentException e) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "unknown room");
        }
        if (file == null || file.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "empty file");
        }
        if (sprint < 0 || sprint > 999) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "sprint");
        }
        meetings.ensureDir();
        String name = ritual + "-s" + sprint + "-" + (System.currentTimeMillis() / 1000L) + ".webm";
        Path dest = meetings.recordingsDir().resolve(name).normalize();
        if (!dest.startsWith(meetings.recordingsDir())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "path");
        }
        file.transferTo(dest);
        return Map.of("name", name, "path", "api/meetings/recordings/" + name, "bytes", file.getSize());
    }

    @GetMapping("/recordings/{name}")
    public ResponseEntity<Resource> download(@PathVariable String name) {
        if (!MeetingService.recordingNameOk(name)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "name");
        }
        Path dest = meetings.recordingsDir().resolve(name).normalize();
        if (!dest.startsWith(meetings.recordingsDir()) || !Files.isRegularFile(dest)) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "missing");
        }
        return ResponseEntity.ok()
                .contentType(MediaType.parseMediaType("video/webm"))
                .header("Content-Disposition", "attachment; filename=\"" + name + "\"")
                .body(new FileSystemResource(dest));
    }

    private static UserSession session(HttpServletRequest req) {
        Object s = req.getAttribute("session");
        return s instanceof UserSession us ? us : null;
    }

    private static String header(HttpServletRequest req, String name) {
        return req.getHeader(name);
    }

    private static String cleanName(String name) {
        if (name == null) return "";
        String s = name.trim().replaceAll("\\s+", " ");
        if (s.length() > 40) s = s.substring(0, 40).trim();
        return s;
    }

    private static String slug(String name) {
        String s = name.toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9а-яё]+", "-");
        s = s.replaceAll("^-+|-+$", "");
        if (s.isBlank()) s = "guest";
        if (s.length() > 24) s = s.substring(0, 24);
        // LiveKit identity prefers ASCII; keep letters/digits/hyphen only after latin fold-ish.
        s = s.replaceAll("[^a-z0-9-]", "x");
        if (s.isBlank() || s.matches("-+")) s = "guest";
        return s;
    }
}
