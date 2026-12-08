package com.planirovanie.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import javax.naming.Context;
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;
import java.util.ArrayList;
import java.util.Hashtable;
import java.util.List;
import java.util.Locale;
import java.util.Optional;

/**
 * Active Directory / LDAP bind authenticator (option 3).
 * Off until {@code app.auth.ldap.url} is set. Uses JDK JNDI only (no extra deps).
 */
@Component
public class LdapAuthenticator {

    private static final Logger log = LoggerFactory.getLogger(LdapAuthenticator.class);

    @Value("${app.auth.ldap.url:}")
    private String url;
    @Value("${app.auth.ldap.base-dn:}")
    private String baseDn;
    /** Pattern with {0} = username, e.g. {0}@corp.local or CN={0},OU=Users,DC=corp,DC=local */
    @Value("${app.auth.ldap.user-dn-pattern:}")
    private String userDnPattern;
    /** If pattern empty: search filter, default (&(objectClass=user)(sAMAccountName={0})) */
    @Value("${app.auth.ldap.user-search-filter:(&(objectClass=user)(sAMAccountName={0}))}")
    private String userSearchFilter;
    /** Optional service account for user search (when not using user-dn-pattern bind). */
    @Value("${app.auth.ldap.bind-dn:}")
    private String bindDn;
    @Value("${app.auth.ldap.bind-password:}")
    private String bindPassword;
    @Value("${app.auth.ldap.domain:}")
    private String domain;   // if set and username has no @, try user@domain
    @Value("${app.auth.ldap.connect-timeout-ms:5000}")
    private int connectTimeoutMs;

    public boolean enabled() {
        return url != null && !url.isBlank();
    }

    public Optional<DirectoryIdentity> authenticate(String username, String password) {
        if (!enabled() || username == null || username.isBlank() || password == null || password.isEmpty())
            return Optional.empty();
        String user = username.trim();
        try {
            String bindUser;
            String userDn;
            if (userDnPattern != null && !userDnPattern.isBlank()) {
                bindUser = userDnPattern.replace("{0}", user);
                userDn = bindUser;
                if (!bindAs(bindUser, password)) return Optional.empty();
            } else {
                // UPN-style bind common for AD: user@domain
                bindUser = user.contains("@") || domain == null || domain.isBlank()
                        ? user : user + "@" + domain.trim();
                if (!bindAs(bindUser, password)) return Optional.empty();
                userDn = findUserDn(user, bindUser, password).orElse(bindUser);
            }
            List<String> groups = lookupGroups(userDn, user, password);
            String display = lookupDisplayName(userDn, user, password).orElse(user);
            return Optional.of(new DirectoryIdentity(sanitizeUsername(user), display, userDn, groups, "LDAP"));
        } catch (Exception e) {
            log.debug("LDAP auth failed for {}: {}", user, e.toString());
            return Optional.empty();
        }
    }

    private boolean bindAs(String principal, String password) {
        DirContext ctx = null;
        try {
            ctx = context(principal, password);
            return true;
        } catch (Exception e) {
            return false;
        } finally {
            close(ctx);
        }
    }

    private Optional<String> findUserDn(String sam, String bindPrincipal, String password) {
        if (baseDn == null || baseDn.isBlank()) return Optional.empty();
        DirContext ctx = null;
        try {
            // Prefer searching with the authenticated user; fall back to service bind if configured.
            String searchPrincipal = (bindDn != null && !bindDn.isBlank()) ? bindDn : bindPrincipal;
            String searchPassword = (bindDn != null && !bindDn.isBlank()) ? bindPassword : password;
            ctx = context(searchPrincipal, searchPassword);
            SearchControls sc = new SearchControls();
            sc.setSearchScope(SearchControls.SUBTREE_SCOPE);
            sc.setReturningAttributes(new String[]{"distinguishedName", "dn"});
            sc.setCountLimit(1);
            String filter = userSearchFilter.replace("{0}", escapeFilter(sam));
            NamingEnumeration<SearchResult> en = ctx.search(baseDn, filter, sc);
            if (en.hasMore()) {
                SearchResult sr = en.next();
                return Optional.of(sr.getNameInNamespace());
            }
        } catch (Exception e) {
            log.debug("LDAP user DN search failed: {}", e.toString());
        } finally {
            close(ctx);
        }
        return Optional.empty();
    }

    private List<String> lookupGroups(String userDn, String sam, String password) {
        List<String> out = new ArrayList<>();
        if (baseDn == null || baseDn.isBlank()) return out;
        DirContext ctx = null;
        try {
            String searchPrincipal = (bindDn != null && !bindDn.isBlank()) ? bindDn
                    : (userDnPattern != null && !userDnPattern.isBlank() ? userDn : (sam.contains("@") ? sam : sam + (domain.isBlank() ? "" : "@" + domain)));
            String searchPassword = (bindDn != null && !bindDn.isBlank()) ? bindPassword : password;
            ctx = context(searchPrincipal, searchPassword);
            SearchControls sc = new SearchControls();
            sc.setSearchScope(SearchControls.SUBTREE_SCOPE);
            sc.setReturningAttributes(new String[]{"memberOf", "cn"});
            String filter = userSearchFilter.replace("{0}", escapeFilter(sam));
            NamingEnumeration<SearchResult> en = ctx.search(baseDn, filter, sc);
            if (en.hasMore()) {
                Attributes attrs = en.next().getAttributes();
                Attribute memberOf = attrs.get("memberOf");
                if (memberOf != null) {
                    NamingEnumeration<?> vals = memberOf.getAll();
                    while (vals.hasMore()) out.add(String.valueOf(vals.next()));
                }
            }
        } catch (Exception e) {
            log.debug("LDAP group lookup failed: {}", e.toString());
        } finally {
            close(ctx);
        }
        return out;
    }

    private Optional<String> lookupDisplayName(String userDn, String sam, String password) {
        if (baseDn == null || baseDn.isBlank()) return Optional.empty();
        DirContext ctx = null;
        try {
            String searchPrincipal = (bindDn != null && !bindDn.isBlank()) ? bindDn : userDn;
            String searchPassword = (bindDn != null && !bindDn.isBlank()) ? bindPassword : password;
            ctx = context(searchPrincipal, searchPassword);
            SearchControls sc = new SearchControls();
            sc.setSearchScope(SearchControls.SUBTREE_SCOPE);
            sc.setReturningAttributes(new String[]{"displayName", "cn", "name"});
            sc.setCountLimit(1);
            String filter = userSearchFilter.replace("{0}", escapeFilter(sam.contains("@") ? sam.substring(0, sam.indexOf('@')) : sam));
            NamingEnumeration<SearchResult> en = ctx.search(baseDn, filter, sc);
            if (en.hasMore()) {
                Attributes attrs = en.next().getAttributes();
                for (String a : List.of("displayName", "cn", "name")) {
                    Attribute at = attrs.get(a);
                    if (at != null && at.get() != null) return Optional.of(String.valueOf(at.get()));
                }
            }
        } catch (Exception ignore) {
        } finally {
            close(ctx);
        }
        return Optional.empty();
    }

    private DirContext context(String principal, String password) throws Exception {
        Hashtable<String, String> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY, "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL, url.trim());
        env.put(Context.SECURITY_AUTHENTICATION, "simple");
        env.put(Context.SECURITY_PRINCIPAL, principal);
        env.put(Context.SECURITY_CREDENTIALS, password);
        env.put("com.sun.jndi.ldap.connect.timeout", String.valueOf(connectTimeoutMs));
        env.put("com.sun.jndi.ldap.read.timeout", String.valueOf(connectTimeoutMs));
        return new InitialDirContext(env);
    }

    private static void close(DirContext ctx) {
        if (ctx != null) try { ctx.close(); } catch (Exception ignore) {}
    }

    private static String escapeFilter(String s) {
        StringBuilder b = new StringBuilder();
        for (char c : s.toCharArray()) {
            switch (c) {
                case '\\' -> b.append("\\5c");
                case '*' -> b.append("\\2a");
                case '(' -> b.append("\\28");
                case ')' -> b.append("\\29");
                case 0 -> b.append("\\00");
                default -> b.append(c);
            }
        }
        return b.toString();
    }

    private static String sanitizeUsername(String user) {
        String u = user.trim();
        int at = u.indexOf('@');
        if (at > 0) u = u.substring(0, at);
        // strip DOMAIN + backslash + user
        int slash = Math.max(u.lastIndexOf('\\'), u.lastIndexOf('/'));
        if (slash >= 0 && slash < u.length() - 1) u = u.substring(slash + 1);
        return u.toLowerCase(Locale.ROOT);
    }
}
