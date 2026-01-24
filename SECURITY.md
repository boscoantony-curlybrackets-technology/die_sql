# Security Policy

## Supported Versions
This project is currently in early development. Security fixes are provided on the `main` branch.

## Reporting a Vulnerability
If you believe you have found a security vulnerability, please do **not** open a public issue.

Instead, open a private report by contacting the maintainers through GitHub Security Advisories
(or create a draft advisory in the repository once enabled).

## Security Design Notes
- The API is designed to be **read-only**.
- Endpoints only allow access to objects within `norm.*` and `bi.*`.
- Object names are validated to prevent SQL injection through identifier manipulation.
- If you add a generic SQL execution endpoint, implement an allow-list and parameter binding.
