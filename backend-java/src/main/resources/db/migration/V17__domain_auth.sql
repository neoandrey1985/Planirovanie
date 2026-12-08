-- Domain authentication (LDAP / Kerberos): track how the account was provisioned.
-- Version 17: the first copy of this script was also named V14 and stopped the API
-- (nginx then answered 502). V14 remains the task-stage columns.
-- LOCAL = password in pass_hash; LDAP/KERBEROS = external IdP, pass_hash is a non-verifiable sentinel.

ALTER TABLE app_users ADD COLUMN IF NOT EXISTS auth_provider VARCHAR(16) NOT NULL DEFAULT 'LOCAL';
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS external_dn TEXT;

CREATE INDEX IF NOT EXISTS idx_app_users_provider ON app_users (auth_provider);
