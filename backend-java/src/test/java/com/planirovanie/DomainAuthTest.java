package com.planirovanie;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.planirovanie.service.AuthService;
import com.planirovanie.service.DirectoryIdentity;
import com.planirovanie.service.KerberosAuthenticator;
import com.planirovanie.service.LdapAuthenticator;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.MediaType;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@TestPropertySource(properties = {
        "app.auth.enabled=true",
        "app.auth.seed-defaults=true",
        "app.auth.local-users=admin-only",
        "app.auth.ldap.url=ldaps://ldap.test:636",
        "app.auth.ldap.base-dn=DC=test,DC=local",
        "app.auth.ldap.group-editor=Planirovanie-Editors",
        "app.auth.ldap.default-role=VIEWER",
        "app.auth.kerberos.service-principal=HTTP/app.test.local@TEST.LOCAL",
        "app.auth.kerberos.keytab=/tmp/does-not-exist.keytab",
        "spring.datasource.url=jdbc:h2:mem:planirovanie_domain;MODE=PostgreSQL;DB_CLOSE_DELAY=-1"
})
class DomainAuthTest {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper om;
    @Autowired AuthService auth;

    @MockBean LdapAuthenticator ldap;
    @MockBean KerberosAuthenticator kerberos;

    @Test
    void providersAdvertiseLdapAndHybrid() throws Exception {
        when(ldap.enabled()).thenReturn(true);
        when(kerberos.enabled()).thenReturn(false);
        mvc.perform(get("/api/auth/providers"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.local").value(true))
                .andExpect(jsonPath("$.ldap").value(true))
                .andExpect(jsonPath("$.kerberos").value(false))
                .andExpect(jsonPath("$.hybrid").value(true))
                .andExpect(jsonPath("$.localUsers").value("admin-only"));
    }

    @Test
    void hybridKeepsLocalAdminAndAllowsLdapUser() throws Exception {
        when(ldap.enabled()).thenReturn(true);
        when(kerberos.enabled()).thenReturn(false);
        when(ldap.authenticate("alice", "Secret1!"))
                .thenReturn(Optional.of(new DirectoryIdentity(
                        "alice", "Alice A", "CN=Alice,OU=Users,DC=test,DC=local",
                        List.of("CN=Planirovanie-Editors,OU=Groups,DC=test,DC=local"), "LDAP")));

        // Local admin still works (hybrid option 6 / admin-only)
        MvcResult adminLogin = mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"admin\",\"password\":\"admin123\",\"provider\":\"local\"}"))
                .andExpect(status().isOk()).andReturn();
        assertEquals("LOCAL", om.readTree(adminLogin.getResponse().getContentAsString()).get("provider").asText());

        // Demo editor is LOCAL but local-users=admin-only → blocked when domain on
        mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"editor\",\"password\":\"editor123\",\"provider\":\"local\"}"))
                .andExpect(status().isUnauthorized());

        // LDAP user is provisioned as EDITOR via group map
        MvcResult r = mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"alice\",\"password\":\"Secret1!\",\"provider\":\"ldap\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.username").value("alice"))
                .andExpect(jsonPath("$.role").value("EDITOR"))
                .andExpect(jsonPath("$.provider").value("LDAP"))
                .andReturn();
        String token = om.readTree(r.getResponse().getContentAsString()).get("token").asText();
        mvc.perform(get("/api/auth/me").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.provider").value("LDAP"));

        assertTrue(auth.findUser("alice").isPresent());
        assertEquals("LDAP", auth.findUser("alice").get().authProvider);
    }

    @Test
    void negotiateChallengesWhenKerberosEnabledWithoutToken() throws Exception {
        when(ldap.enabled()).thenReturn(false);
        when(kerberos.enabled()).thenReturn(true);
        when(kerberos.acceptNegotiateHeader(any())).thenReturn(Optional.empty());

        mvc.perform(get("/api/auth/negotiate"))
                .andExpect(status().isUnauthorized())
                .andExpect(header().string("WWW-Authenticate", "Negotiate"))
                .andExpect(jsonPath("$.error").value("negotiate_required"));
    }

    @Test
    void negotiateIssuesSessionOnValidTicket() throws Exception {
        when(ldap.enabled()).thenReturn(false);
        when(kerberos.enabled()).thenReturn(true);
        when(kerberos.acceptNegotiateHeader("Negotiate dGVzdA=="))
                .thenReturn(Optional.of(new DirectoryIdentity(
                        "bob", "Bob", "bob@TEST.LOCAL", List.of(), "KERBEROS")));

        mvc.perform(get("/api/auth/negotiate").header("Authorization", "Negotiate dGVzdA=="))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.username").value("bob"))
                .andExpect(jsonPath("$.provider").value("KERBEROS"))
                .andExpect(jsonPath("$.token").isString());
    }

    @Test
    void domainAccountCannotChangeLocalPassword() throws Exception {
        when(ldap.enabled()).thenReturn(true);
        when(kerberos.enabled()).thenReturn(false);
        when(ldap.authenticate(anyString(), anyString()))
                .thenReturn(Optional.of(new DirectoryIdentity(
                        "carol", "Carol", "CN=Carol", List.of(), "LDAP")));

        MvcResult r = mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"carol\",\"password\":\"x\",\"provider\":\"ldap\"}"))
                .andExpect(status().isOk()).andReturn();
        JsonNode n = om.readTree(r.getResponse().getContentAsString());
        String token = n.get("token").asText();

        mvc.perform(put("/api/auth/me/password")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"oldPassword\":\"x\",\"newPassword\":\"newpass12\"}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.error").value("domain_account"));
    }
}
