-- Domain authentication (LDAP / Kerberos): track how the account was provisioned.
-- LOCAL = password in pass_hash; LDAP/KERBEROS = external IdP, pass_hash is a non-verifiable sentinel.

ALTER TABLE app_users ADD COLUMN IF NOT EXISTS auth_provider VARCHAR(16) NOT NULL DEFAULT 'LOCAL';
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS external_dn TEXT;

CREATE INDEX IF NOT EXISTS idx_app_users_provider ON app_users (auth_provider);
