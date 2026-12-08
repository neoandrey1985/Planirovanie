package com.planirovanie.service;

import com.planirovanie.entity.AppUser;
import com.planirovanie.entity.UserSession;
import com.planirovanie.repo.AppUserRepo;
import com.planirovanie.repo.UserSessionRepo;
import jakarta.annotation.PostConstruct;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.security.SecureRandom;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Server-side authentication and role management.
 * Roles live in {@code app_users.role}; opaque bearer tokens live in {@code app_sessions}.
 * Supports hybrid local + LDAP + Kerberos/SPNEGO (options 3/4/6).
 */
@Service
public class AuthService {

    public static final Set<String> ROLES = Set.of("VIEWER", "EDITOR", "ADMIN");
    /** Non-verifiable sentinel stored for directory-provisioned accounts (no local password). */
    public static final String EXTERNAL_PASSWORD = "{EXTERNAL}";
    private static final Logger log = LoggerFactory.getLogger(AuthService.class);

    private final AppUserRepo users;
    private final UserSessionRepo sessions;
    private final PasswordHasher hasher;
    private final LdapAuthenticator ldap;
    private final KerberosAuthenticator kerberos;
    private final DomainRoleMapper roleMapper;
    private final SecureRandom rng = new SecureRandom();
    /** In-memory login throttle: key (user|ip) -> [failCount, windowStartMs, lockUntilMs]. */
    private final Map<String, long[]> attempts = new ConcurrentHashMap<>();

    @Value("${app.auth.session-hours:12}")
    private long sessionHours;

    /** Seed the three weak demo accounts (admin/editor/viewer). Opt-in — off by default;
     *  intended only for local demos. Real installs get a single admin (see {@link #seed()}). */
    @Value("${app.auth.seed-defaults:false}")
    private boolean seedDefaults;

    /** Password for the bootstrap admin created on a fresh DB when demo seeding is off.
     *  If blank, a strong random password is generated and logged once. */
    @Value("${app.auth.admin-password:${APP_ADMIN_PASSWORD:}}")
    private String adminPassword;

    /** Login brute-force protection: lock a (user|ip) after N failures for M seconds. */
    @Value("${app.auth.max-attempts:8}")
    private int maxAttempts;
    @Value("${app.auth.lockout-seconds:300}")
    private long lockoutSeconds;

    /**
     * Hybrid policy (option 6):
     *  - {@code all} — local password login for any LOCAL user (default);
     *  - {@code admin-only} — when LDAP/Kerberos enabled, only LOCAL accounts with role ADMIN
     *    may use password login (emergency bootstrap); everyone else uses the directory.
     */
    @Value("${app.auth.local-users:all}")
    private String localUsersMode;

    public AuthService(AppUserRepo users, UserSessionRepo sessions, PasswordHasher hasher,
                       LdapAuthenticator ldap, KerberosAuthenticator kerberos, DomainRoleMapper roleMapper) {
        this.users = users; this.sessions = sessions; this.hasher = hasher;
        this.ldap = ldap; this.kerberos = kerberos; this.roleMapper = roleMapper;
    }

    /** Bootstrap accounts on a fresh database.
     *  - {@code seed-defaults=true}: create the three demo users with weak passwords (LOCAL DEMO ONLY);
     *  - otherwise: create a single {@code admin} whose password comes from {@code APP_ADMIN_PASSWORD},
     *    or a strong random password logged once when that is unset.
     *  Never runs if any user already exists. */
    @PostConstruct
    @Transactional
    public void seed() {
        if (users.count() > 0) return;
        if (seedDefaults) {
            create("admin", "admin123", "ADMIN", "Администратор");
            create("editor", "editor123", "EDITOR", "Редактор");
            create("viewer", "viewer123", "VIEWER", "Наблюдатель");
            log.warn("app.auth.seed-defaults=true — созданы демо-пользователи со СЛАБЫМИ паролями " +
                    "(admin/editor/viewer). Отключите (AUTH_SEED_DEFAULTS=false) для реальных развёртываний.");
            return;
        }
        boolean provided = adminPassword != null && !adminPassword.isBlank();
        String pw = provided ? adminPassword.trim() : randomPassword();
        AppUser admin = create("admin", pw, "ADMIN", "Администратор");
        admin.authProvider = "LOCAL";
        users.save(admin);
        if (provided) {
            log.info("Создан первичный администратор «admin» (пароль из APP_ADMIN_PASSWORD).");
        } else {
            log.warn("Создан первичный администратор «admin» со СГЕНЕРИРОВАННЫМ паролем: {}\n" +
                    "Задайте APP_ADMIN_PASSWORD и смените пароль после первого входа.", pw);
        }
        if (ldap.enabled() || kerberos.enabled()) {
            log.info("Доменная аутентификация: LDAP={} Kerberos/SPNEGO={} localUsers={}",
                    ldap.enabled(), kerberos.enabled(), localUsersMode);
        }
    }

    public Map<String, Object> providers() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("local", true);
        m.put("ldap", ldap.enabled());
        m.put("kerberos", kerberos.enabled());
        m.put("hybrid", ldap.enabled() || kerberos.enabled());
        m.put("localUsers", localUsersMode == null ? "all" : localUsersMode);
        m.put("negotiatePath", "/api/auth/negotiate");
        return m;
    }

    private String randomPassword() {
        byte[] b = new byte[12];
        rng.nextBytes(b);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(b);
    }

    // ---- user management (ADMIN) ----

    @Transactional
    public AppUser create(String username, String password, String role, String displayName) {
        String r = normalizeRole(role);
        AppUser u = new AppUser();
        u.username = username.trim();
        u.passHash = hasher.hash(password);
        u.role = r;
        u.displayName = (displayName == null || displayName.isBlank()) ? username : displayName;
        u.authProvider = "LOCAL";
        u.active = true;
        u.createdAt = Instant.now();
        return users.save(u);
    }

    public List<AppUser> listUsers() {
        return users.findAllByOrderByUsernameAsc();
    }

    @Transactional
    public boolean updateUser(String username, String role, String password, Boolean active, String displayName) {
        Optional<AppUser> o = users.findByUsername(username);
        if (o.isEmpty()) return false;
        AppUser u = o.get();
        if (role != null && !role.isBlank()) u.role = normalizeRole(role);
        if (password != null && !password.isBlank()) {
            u.passHash = hasher.hash(password);
            sessions.deleteByUsername(username);   // force re-login after a password change
        }
        if (active != null) {
            u.active = active;
            if (!active) sessions.deleteByUsername(username);
        }
        if (displayName != null && !displayName.isBlank()) u.displayName = displayName;
        users.save(u);
        return true;
    }

    @Transactional
    public boolean deleteUser(String username) {
        Optional<AppUser> o = users.findByUsername(username);
        if (o.isEmpty()) return false;
        sessions.deleteByUsername(username);
        users.delete(o.get());
        return true;
    }

    public boolean isLastAdmin(String username) {
        Optional<AppUser> o = users.findByUsername(username);
        if (o.isEmpty() || !"ADMIN".equals(o.get().role)) return false;
        long admins = users.findAll().stream().filter(u -> "ADMIN".equals(u.role) && u.active).count();
        return admins <= 1;
    }

    // ---- authentication ----

    /**
     * Hybrid password login (local + LDAP).
     * {@code providerHint}: {@code local} | {@code ldap} | {@code auto} (default).
     */
    @Transactional
    public Optional<UserSession> login(String username, String password) {
        return login(username, password, "auto");
    }

    @Transactional
    public Optional<UserSession> login(String username, String password, String providerHint) {
        if (username == null || password == null) return Optional.empty();
        String hint = providerHint == null ? "auto" : providerHint.trim().toLowerCase(Locale.ROOT);
        String raw = username.trim();
        String key = normalizeLoginName(raw);

        // 1) Local account path
        Optional<AppUser> existing = users.findByUsername(key)
                .or(() -> users.findByUsername(raw));
        if (!"ldap".equals(hint) && existing.isPresent()) {
            AppUser u = existing.get();
            if (!u.active) return Optional.empty();
            String provider = u.authProvider == null ? "LOCAL" : u.authProvider.toUpperCase(Locale.ROOT);
            if ("LOCAL".equals(provider)) {
                if (!localPasswordAllowed(u)) return Optional.empty();
                if (hasher.verify(password, u.passHash)) return Optional.of(openSession(u));
                // wrong local password: fall through to LDAP only if auto and LDAP on
                if (!"auto".equals(hint) || !ldap.enabled()) return Optional.empty();
            } else {
                // Domain-provisioned users cannot use a local password
                if ("local".equals(hint)) return Optional.empty();
            }
        } else if ("local".equals(hint)) {
            return Optional.empty();
        }

        // 2) LDAP bind (options 3 + 6)
        if (!"local".equals(hint) && ldap.enabled()) {
            Optional<DirectoryIdentity> id = ldap.authenticate(raw, password);
            if (id.isPresent()) return Optional.of(openSession(provision(id.get())));
        }
        return Optional.empty();
    }

    /** Kerberos / SPNEGO login (option 4) — Negotiate token already validated. */
    @Transactional
    public Optional<UserSession> loginKerberos(DirectoryIdentity identity) {
        if (identity == null) return Optional.empty();
        return Optional.of(openSession(provision(identity)));
    }

    public Optional<DirectoryIdentity> acceptNegotiate(String authorizationHeader) {
        return kerberos.acceptNegotiateHeader(authorizationHeader);
    }

    private boolean localPasswordAllowed(AppUser u) {
        boolean domainOn = ldap.enabled() || kerberos.enabled();
        if (!domainOn) return true;
        String mode = localUsersMode == null ? "all" : localUsersMode.trim().toLowerCase(Locale.ROOT);
        if ("admin-only".equals(mode)) return "ADMIN".equalsIgnoreCase(u.role);
        return true; // all
    }

    @Transactional
    public AppUser provision(DirectoryIdentity id) {
        String username = normalizeLoginName(id.username());
        String role = roleMapper.map(id.groups());
        Optional<AppUser> o = users.findByUsername(username);
        AppUser u;
        if (o.isPresent()) {
            u = o.get();
            u.active = true;
            u.authProvider = id.provider();
            u.externalDn = id.externalDn();
            if (id.displayName() != null && !id.displayName().isBlank()) u.displayName = id.displayName();
            // Keep manually assigned role if user already exists and was LOCAL admin? Prefer group map on each login.
            u.role = role;
            if (u.passHash == null || !u.passHash.startsWith("pbkdf2$")) u.passHash = EXTERNAL_PASSWORD;
            return users.save(u);
        }
        u = new AppUser();
        u.username = username;
        u.passHash = EXTERNAL_PASSWORD;
        u.role = role;
        u.displayName = id.displayName() == null || id.displayName().isBlank() ? username : id.displayName();
        u.authProvider = id.provider();
        u.externalDn = id.externalDn();
        u.active = true;
        u.createdAt = Instant.now();
        return users.save(u);
    }

    private UserSession openSession(AppUser u) {
        UserSession s = new UserSession();
        s.token = newToken();
        s.username = u.username;
        s.role = u.role;
        s.createdAt = Instant.now();
        s.expiresAt = s.createdAt.plus(sessionHours, ChronoUnit.HOURS);
        return sessions.save(s);
    }

    private static String normalizeLoginName(String username) {
        String u = username.trim();
        int at = u.indexOf('@');
        if (at > 0) u = u.substring(0, at);
        int slash = Math.max(u.lastIndexOf('\\'), u.lastIndexOf('/'));
        if (slash >= 0 && slash < u.length() - 1) u = u.substring(slash + 1);
        return u.toLowerCase(Locale.ROOT);
    }

    /** Resolve a bearer token to a live session, or empty if missing/expired. */
    @Transactional
    public Optional<UserSession> resolve(String token) {
        if (token == null || token.isBlank()) return Optional.empty();
        Optional<UserSession> o = sessions.findById(token.trim());
        if (o.isEmpty()) return Optional.empty();
        UserSession s = o.get();
        if (s.expiresAt != null && s.expiresAt.isBefore(Instant.now())) {
            sessions.deleteById(token);
            return Optional.empty();
        }
        return o;
    }

    @Transactional
    public void logout(String token) {
        if (token != null && !token.isBlank()) sessions.deleteById(token.trim());
    }

    // ---- login brute-force throttle (in-memory) ----

    /** @return true if this key is currently locked out (too many recent failures). */
    public boolean isLocked(String key) {
        long[] a = attempts.get(key);
        return a != null && a[2] > System.currentTimeMillis();
    }

    /** Record a login outcome for throttling: clears the counter on success, locks after N failures. */
    public void noteLogin(String key, boolean success) {
        if (key == null) return;
        if (success) { attempts.remove(key); return; }
        long now = System.currentTimeMillis();
        attempts.compute(key, (k, a) -> {
            if (a == null || now - a[1] > lockoutSeconds * 1000L) a = new long[]{0, now, 0};
            a[0]++;
            if (a[0] >= maxAttempts) a[2] = now + lockoutSeconds * 1000L;
            return a;
        });
        // keep the in-memory map bounded under key churn (distinct user|ip spray)
        if (attempts.size() > 1000) pruneAttempts();
    }

    public long lockoutSeconds() { return lockoutSeconds; }

    @Transactional
    public int purgeExpired() {
        pruneAttempts();
        return sessions.deleteExpired(Instant.now());
    }

    /** Drop throttle entries that are no longer locked and whose failure window has elapsed,
     *  so the in-memory {@link #attempts} map stays bounded under key churn (user|ip spray). */
    public void pruneAttempts() {
        long now = System.currentTimeMillis();
        attempts.entrySet().removeIf(e -> {
            long[] a = e.getValue();
            return a[2] <= now && (now - a[1]) > lockoutSeconds * 1000L;
        });
    }

    public Optional<AppUser> findUser(String username) {
        return users.findByUsername(username);
    }

    // ---- «Мой профиль»: действия пользователя над своей учётной записью ----

    public static final int MIN_PASSWORD = 8;

    /** Смена своего пароля. Возвращает null при успехе или код ошибки (wrong_password, weak_password, same_password,
     *  not_found, domain_account). Остальные сессии пользователя закрываются, текущая остаётся. */
    @Transactional
    public String changeOwnPassword(String username, String currentToken, String oldPassword, String newPassword) {
        Optional<AppUser> o = users.findByUsername(username);
        if (o.isEmpty()) return "not_found";
        AppUser u = o.get();
        String provider = u.authProvider == null ? "LOCAL" : u.authProvider.toUpperCase(Locale.ROOT);
        if (!"LOCAL".equals(provider) || EXTERNAL_PASSWORD.equals(u.passHash)) return "domain_account";
        if (oldPassword == null || !hasher.verify(oldPassword, u.passHash)) return "wrong_password";
        if (newPassword == null || newPassword.length() < MIN_PASSWORD || newPassword.length() > 128) return "weak_password";
        if (hasher.verify(newPassword, u.passHash)) return "same_password";
        u.passHash = hasher.hash(newPassword);
        users.save(u);
        sessions.deleteOthers(username, currentToken);
        return null;
    }

    /** Привязка учётной записи к участнику команды; пустое имя снимает привязку. */
    @Transactional
    public boolean setMember(String username, String member) {
        Optional<AppUser> o = users.findByUsername(username);
        if (o.isEmpty()) return false;
        String m = member == null ? "" : member.trim();
        o.get().memberName = m.isEmpty() ? null : (m.length() > 120 ? m.substring(0, 120) : m);
        users.save(o.get());
        return true;
    }

    private String newToken() {
        byte[] b = new byte[32];
        rng.nextBytes(b);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(b);
    }

    private static String normalizeRole(String role) {
        String r = role == null ? "VIEWER" : role.trim().toUpperCase();
        return ROLES.contains(r) ? r : "VIEWER";
    }
}
