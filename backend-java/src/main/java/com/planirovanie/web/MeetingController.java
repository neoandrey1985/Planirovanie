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
import java.util.Map;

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
                                     HttpServletRequest req) {
        UserSession session = session(req);
        String role = session == null ? "VIEWER" : session.role;
        boolean canPublish = !"0".equals(publish) && ("EDITOR".equals(role) || "ADMIN".equals(role));
        boolean admin = "ADMIN".equals(role);
        String identity = session == null ? "guest" : session.username;
        String liveRoom;
        String token;
        try {
            liveRoom = MeetingService.roomKey(ritual, room);
            token = meetings.token(liveRoom, identity, identity, canPublish, admin);
        } catch (IllegalArgumentException e) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "unknown room");
        }
        String proto = header(req, "X-Forwarded-Proto");
        boolean secure = req.isSecure() || "https".equalsIgnoreCase(proto);
        String host = header(req, "Host");
        if (host == null || host.isBlank()) host = req.getServerName();
        String url = (secure ? "wss://" : "ws://") + host;
        return Map.of(
                "url", url,
                "token", token,
                "room", liveRoom,
                "canPublish", canPublish,
                "canAdmin", admin,
                "identity", identity);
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
}
