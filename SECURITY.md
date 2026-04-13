# Security Policy

## Reporting a vulnerability

Please **do not** open a public issue for security vulnerabilities.

Report privately by opening a [confidential issue](https://gitlab.com/lowercasenumbers/htb-admin/issues/new?confidential=true) on GitLab, or email the maintainer directly (address on the GitLab profile).

Include:
- A description of the vulnerability and its potential impact
- Steps to reproduce
- Any suggested mitigations

You will receive a response within 7 days.

## Scope

- API token handling and keyring storage
- `/etc/hosts` modification logic (injection, privilege escalation)
- Subprocess execution (command injection)
- Download handling (path traversal)

## Out of scope

- Social engineering
- Issues requiring physical access to the machine
- Bugs in HackTheBox's own API or infrastructure
