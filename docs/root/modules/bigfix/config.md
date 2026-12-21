# BigFix Configuration

## Authentication

Prepare a read-only BigFix username and password. Store the password in an
environment variable.

## Configure Cartography

Pass the username with `--bigfix-username`, the password environment variable
name with `--bigfix-password-env-var`, and the BigFix API URL with
`--bigfix-root-url`.

## Verify the server certificate

For an `https://` root URL, Cartography checks BigFix's server certificate and
hostname on every request, against the CA bundle Requests uses by default: the
`certifi` bundle, or the file named by the `REQUESTS_CA_BUNDLE` environment
variable. A CA installed only
in the operating system's trust store is not used. If your BigFix root uses a
certificate from a private CA, pass a PEM file of that CA's certificates with
`--bigfix-ca-bundle`. The certificate must name the host in
`--bigfix-root-url` in its subject alternative name.

If Cartography cannot verify the certificate, the sync stops with
`requests.exceptions.SSLError` and `CERTIFICATE_VERIFY_FAILED`. Cartography
never falls back to an unverified connection.

## Run Cartography

```bash
cartography \
  --selected-modules bigfix \
  --bigfix-username "$BIGFIX_USERNAME" \
  --bigfix-password-env-var BIGFIX_PASSWORD \
  --bigfix-root-url "$BIGFIX_ROOT_URL" \
  --bigfix-ca-bundle /path/to/bigfix-ca.pem
```

Leave out `--bigfix-ca-bundle` when the certificate chains to a public CA.
