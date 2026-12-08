package com.planirovanie.service;

import java.util.List;

/** Identity resolved from LDAP bind or Kerberos/SPNEGO. */
public record DirectoryIdentity(
        String username,
        String displayName,
        String externalDn,
        List<String> groups,
        String provider   // LDAP | KERBEROS
) {
    public DirectoryIdentity {
        if (groups == null) groups = List.of();
        if (provider == null || provider.isBlank()) provider = "LDAP";
    }
}
