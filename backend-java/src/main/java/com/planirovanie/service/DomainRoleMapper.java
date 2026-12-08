package com.planirovanie.service;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.util.List;
import java.util.Locale;

/** Maps directory group DNs/CNs to application roles VIEWER | EDITOR | ADMIN. */
@Component
public class DomainRoleMapper {

    @Value("${app.auth.ldap.group-admin:}")
    private String groupAdmin;
    @Value("${app.auth.ldap.group-editor:}")
    private String groupEditor;
    @Value("${app.auth.ldap.group-viewer:}")
    private String groupViewer;
    @Value("${app.auth.ldap.default-role:VIEWER}")
    private String defaultRole;

    public String map(List<String> groups) {
        if (groups != null) {
            if (matches(groups, groupAdmin)) return "ADMIN";
            if (matches(groups, groupEditor)) return "EDITOR";
            if (matches(groups, groupViewer)) return "VIEWER";
        }
        return AuthService.ROLES.contains(defaultRole.toUpperCase(Locale.ROOT))
                ? defaultRole.toUpperCase(Locale.ROOT) : "VIEWER";
    }

    private static boolean matches(List<String> groups, String needle) {
        if (needle == null || needle.isBlank()) return false;
        String n = needle.trim().toLowerCase(Locale.ROOT);
        for (String g : groups) {
            if (g == null) continue;
            String gl = g.toLowerCase(Locale.ROOT);
            if (gl.contains(n) || gl.startsWith("cn=" + n + ",")) return true;
        }
        return false;
    }
}
