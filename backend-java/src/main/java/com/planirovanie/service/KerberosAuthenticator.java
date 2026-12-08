package com.planirovanie.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import javax.security.auth.Subject;
import javax.security.auth.kerberos.KerberosPrincipal;
import javax.security.auth.login.AppConfigurationEntry;
import javax.security.auth.login.Configuration;
import javax.security.auth.login.LoginContext;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PrivilegedExceptionAction;
import java.util.Base64;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

import org.ietf.jgss.GSSContext;
import org.ietf.jgss.GSSCredential;
import org.ietf.jgss.GSSManager;
import org.ietf.jgss.Oid;

/**
 * Kerberos / SPNEGO authenticator (option 4) via JDK JGSS + keytab.
 * Off until {@code app.auth.kerberos.service-principal} and keytab path are set.
 */
@Component
public class KerberosAuthenticator {

    private static final Logger log = LoggerFactory.getLogger(KerberosAuthenticator.class);
    private static final Oid SPNEGO = oid("1.3.6.1.5.5.2");
    private static final Oid KRB5 = oid("1.2.840.113554.1.2.2");

    @Value("${app.auth.kerberos.service-principal:}")
    private String servicePrincipal;
    @Value("${app.auth.kerberos.keytab:}")
    private String keytab;
    @Value("${app.auth.kerberos.krb5-conf:}")
    private String krb5Conf;
    @Value("${app.auth.kerberos.debug:false}")
    private boolean debug;

    public boolean enabled() {
        return servicePrincipal != null && !servicePrincipal.isBlank()
                && keytab != null && !keytab.isBlank()
                && Files.isRegularFile(Path.of(keytab));
    }

    /**
     * Accept a raw SPNEGO/Kerberos token (decoded from {@code Authorization: Negotiate …}).
     * Returns the client identity on success.
     */
    public Optional<DirectoryIdentity> accept(byte[] token) {
        if (!enabled() || token == null || token.length == 0) return Optional.empty();
        try {
            if (krb5Conf != null && !krb5Conf.isBlank()) {
                System.setProperty("java.security.krb5.conf", krb5Conf);
            }
            Subject service = loginService();
            return Subject.doAs(service, (PrivilegedExceptionAction<Optional<DirectoryIdentity>>) () -> {
                GSSManager mgr = GSSManager.getInstance();
                GSSCredential cred = mgr.createCredential(null, GSSCredential.INDEFINITE_LIFETIME,
                        new Oid[]{SPNEGO, KRB5}, GSSCredential.ACCEPT_ONLY);
                GSSContext ctx = mgr.createContext(cred);
                ctx.acceptSecContext(token, 0, token.length);
                if (!ctx.isEstablished()) {
                    log.debug("SPNEGO context not yet established (multi-leg not supported in API)");
                    return Optional.empty();
                }
                String name = ctx.getSrcName() != null ? ctx.getSrcName().toString() : null;
                ctx.dispose();
                if (name == null || name.isBlank()) return Optional.empty();
                String user = stripRealm(name);
                return Optional.of(new DirectoryIdentity(user, user, name, List.of(), "KERBEROS"));
            });
        } catch (Exception e) {
            log.debug("Kerberos/SPNEGO failed: {}", e.toString());
            return Optional.empty();
        }
    }

    public Optional<DirectoryIdentity> acceptNegotiateHeader(String authorization) {
        if (authorization == null) return Optional.empty();
        String h = authorization.trim();
        if (!h.regionMatches(true, 0, "Negotiate ", 0, 10)
                && !h.regionMatches(true, 0, "Kerberos ", 0, 9)) {
            return Optional.empty();
        }
        int sp = h.indexOf(' ');
        try {
            byte[] token = Base64.getDecoder().decode(h.substring(sp + 1).trim());
            return accept(token);
        } catch (IllegalArgumentException e) {
            return Optional.empty();
        }
    }

    private Subject loginService() throws Exception {
        Configuration cfg = new Configuration() {
            @Override
            public AppConfigurationEntry[] getAppConfigurationEntry(String name) {
                Map<String, String> opts = new HashMap<>();
                opts.put("useKeyTab", "true");
                opts.put("keyTab", keytab);
                opts.put("principal", servicePrincipal);
                opts.put("storeKey", "true");
                opts.put("doNotPrompt", "true");
                opts.put("isInitiator", "false");
                if (debug) opts.put("debug", "true");
                return new AppConfigurationEntry[]{
                        new AppConfigurationEntry(
                                "com.sun.security.auth.module.Krb5LoginModule",
                                AppConfigurationEntry.LoginModuleControlFlag.REQUIRED,
                                opts)
                };
            }
        };
        LoginContext lc = new LoginContext("PlanirovanieSpnego", null, null, cfg);
        lc.login();
        Subject subject = lc.getSubject();
        // Ensure principal present for GSS
        Set<KerberosPrincipal> principals = subject.getPrincipals(KerberosPrincipal.class);
        if (principals.isEmpty()) {
            subject.getPrincipals().add(new KerberosPrincipal(servicePrincipal));
        }
        return subject;
    }

    private static String stripRealm(String principal) {
        String p = principal.trim();
        int at = p.indexOf('@');
        if (at > 0) p = p.substring(0, at);
        int slash = Math.max(p.lastIndexOf('\\'), p.lastIndexOf('/'));
        if (slash >= 0 && slash < p.length() - 1) p = p.substring(slash + 1);
        return p.toLowerCase(Locale.ROOT);
    }

    private static Oid oid(String s) {
        try { return new Oid(s); } catch (Exception e) { throw new IllegalStateException(e); }
    }
}
