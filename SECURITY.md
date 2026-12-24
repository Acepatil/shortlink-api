# Security policy

## Reporting a vulnerability

Please do not open a public issue. Use
[private vulnerability reporting](https://github.com/Acepatil/shortlink-api/security/advisories/new)
and include the steps to reproduce the problem and its impact.

Only the latest commit on `main` is supported.

## How the project is protected

- **Secrets** come from environment variables and are never committed. The service refuses to
  start without an `API_TOKEN` of at least 16 characters. The credentials in `compose.yaml` and
  the workflow are throwaway values for local and CI use.
- **Access:** creating, reading and deleting links, and reading metrics, need the token, which
  is compared in constant time.
- **Input:** only `http` and `https` targets are accepted, and all SQL uses bound parameters.
- **Container:** it runs as a non-root user. The Compose setup also makes the filesystem
  read-only and drops all Linux capabilities.
- **Supply chain:** dependencies are locked with hashes, GitHub Actions are pinned to commits,
  Dependabot proposes updates, and CI blocks images with fixable high or critical
  vulnerabilities.

## Known limits

- Anyone holding the shared token can manage every link.
- There is no rate limiting. Put the service behind a proxy that provides it before heavy
  public use.
