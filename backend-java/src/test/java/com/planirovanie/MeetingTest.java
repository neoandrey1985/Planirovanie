package com.planirovanie;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.nio.charset.StandardCharsets;
import java.util.Base64;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@TestPropertySource(properties = {
        "app.auth.enabled=true",
        "app.auth.seed-defaults=true",
        "app.meetings.api-key=planirovanie",
        "app.meetings.api-secret=planirovanie-livekit-dev-secret-32b",
        "app.meetings.recordings-dir=target/meet-recordings-test",
        "spring.datasource.url=jdbc:h2:mem:planirovanie_meet;MODE=PostgreSQL;DB_CLOSE_DELAY=-1"
})
class MeetingTest {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper om;

    private String login(String user, String pass) throws Exception {
        MvcResult r = mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"" + user + "\",\"password\":\"" + pass + "\"}"))
                .andExpect(status().isOk()).andReturn();
        return om.readTree(r.getResponse().getContentAsString()).get("token").asText();
    }

    private static String payload(String jwt) {
        String[] p = jwt.split("\\.");
        return new String(Base64.getUrlDecoder().decode(p[1]), StandardCharsets.UTF_8);
    }

    @Test
    void tokenMatchesRoleAndRecordingRoundTrip() throws Exception {
        JsonNode guest = om.readTree(mvc.perform(get("/api/meetings/token")
                        .param("ritual", "daily").param("name", "Анна"))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        assertTrue(guest.get("guest").asBoolean());
        assertTrue(guest.get("canPublish").asBoolean());
        assertFalse(guest.get("canAdmin").asBoolean());
        String guestId = guest.get("identity").asText();
        assertTrue(guestId.startsWith("guest-"), guestId);
        assertTrue(payload(guest.get("token").asText()).contains("\"room\":\"ritual-daily\""), payload(guest.get("token").asText()));

        JsonNode guest2 = om.readTree(mvc.perform(get("/api/meetings/token")
                        .param("ritual", "daily").param("name", "Анна"))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        assertNotEquals(guestId, guest2.get("identity").asText());

        JsonNode heldGuest = om.readTree(mvc.perform(get("/api/meetings/token")
                        .param("room", "cmeet01").param("publish", "0").param("name", "Bob"))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        assertFalse(heldGuest.get("canPublish").asBoolean());
        assertTrue(payload(heldGuest.get("token").asText()).contains("\"canPublish\":false"));

        String viewer = login("viewer", "viewer123");
        JsonNode view = om.readTree(mvc.perform(get("/api/meetings/token").param("ritual", "daily")
                        .header("Authorization", "Bearer " + viewer))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        String viewClaim = payload(view.get("token").asText());
        assertTrue(viewClaim.contains("\"room\":\"ritual-daily\""), viewClaim);
        assertTrue(viewClaim.contains("\"canPublish\":false"), viewClaim);
        assertTrue(view.get("url").asText().startsWith("ws"), view.get("url").asText());
        assertFalse(view.get("canPublish").asBoolean());
        assertFalse(view.get("guest").asBoolean());

        String editor = login("editor", "editor123");
        JsonNode ed = om.readTree(mvc.perform(get("/api/meetings/token").param("ritual", "pi")
                        .header("Authorization", "Bearer " + editor))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        String edClaim = payload(ed.get("token").asText());
        assertTrue(edClaim.contains("\"room\":\"ritual-pi\""), edClaim);
        assertTrue(edClaim.contains("\"canPublish\":true"), edClaim);
        assertTrue(ed.get("canPublish").asBoolean());
        assertFalse(ed.get("canAdmin").asBoolean());

        JsonNode hostEd = om.readTree(mvc.perform(get("/api/meetings/token").param("ritual", "pi").param("host", "1")
                        .header("Authorization", "Bearer " + editor))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        assertTrue(hostEd.get("canAdmin").asBoolean());
        assertTrue(payload(hostEd.get("token").asText()).contains("\"roomAdmin\":true"));

        // Guests cannot escalate to roomAdmin via host=1
        JsonNode guestHost = om.readTree(mvc.perform(get("/api/meetings/token")
                        .param("ritual", "daily").param("host", "1").param("name", "Eve"))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        assertFalse(guestHost.get("canAdmin").asBoolean());

        String admin = login("admin", "admin123");
        JsonNode ad = om.readTree(mvc.perform(get("/api/meetings/token").param("ritual", "demo")
                        .header("Authorization", "Bearer " + admin))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        assertTrue(payload(ad.get("token").asText()).contains("\"roomAdmin\":true"));
        assertTrue(ad.get("canAdmin").asBoolean());

        mvc.perform(get("/api/meetings/token").param("ritual", "nope")
                        .header("Authorization", "Bearer " + editor))
                .andExpect(status().isBadRequest());

        byte[] body = new byte[]{0x1a, 0x45, 0x3f, 0x7a, 9, 8, 7};
        MockMultipartFile file = new MockMultipartFile("file", "a.webm", "video/webm", body);
        JsonNode saved = om.readTree(mvc.perform(multipart("/api/meetings/recordings")
                        .file(file).param("ritual", "daily").param("sprint", "4")
                        .header("Authorization", "Bearer " + editor))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        String name = saved.get("name").asText();
        assertTrue(name.startsWith("daily-s4-") && name.endsWith(".webm"), name);
        byte[] got = mvc.perform(get("/api/meetings/recordings/" + name)
                        .header("Authorization", "Bearer " + viewer))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsByteArray();
        assertTrue(got.length == body.length && got[0] == 0x1a);

        mvc.perform(multipart("/api/meetings/recordings").file(file).param("ritual", "daily").param("sprint", "4")
                        .header("Authorization", "Bearer " + viewer))
                .andExpect(status().isForbidden());
        mvc.perform(get("/api/meetings/recordings/not-a-recording.txt")
                        .header("Authorization", "Bearer " + editor))
                .andExpect(status().isBadRequest());
        // Guests cannot upload recordings
        mvc.perform(multipart("/api/meetings/recordings").file(file).param("ritual", "daily").param("sprint", "4"))
                .andExpect(status().isUnauthorized());

        JsonNode custom = om.readTree(mvc.perform(get("/api/meetings/token").param("room", "cmeet01")
                        .header("Authorization", "Bearer " + editor))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        assertTrue(payload(custom.get("token").asText()).contains("\"room\":\"custom-cmeet01\""));
        assertTrue(custom.get("canPublish").asBoolean());

        JsonNode held = om.readTree(mvc.perform(get("/api/meetings/token").param("room", "cmeet01").param("publish", "0")
                        .header("Authorization", "Bearer " + editor))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        assertFalse(held.get("canPublish").asBoolean());
        assertTrue(payload(held.get("token").asText()).contains("\"canPublish\":false"));

        mvc.perform(get("/api/meetings/token").param("room", "../etc")
                        .header("Authorization", "Bearer " + editor))
                .andExpect(status().isBadRequest());

        JsonNode customFile = om.readTree(mvc.perform(multipart("/api/meetings/recordings")
                        .file(file).param("ritual", "cmeet01").param("sprint", "2")
                        .header("Authorization", "Bearer " + editor))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        assertTrue(customFile.get("name").asText().startsWith("cmeet01-s2-"), customFile.get("name").asText());
    }
}
