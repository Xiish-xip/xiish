# Security policy

XIISH is a local command center. It does not include a server, telemetry, or
automatic uploads. Logs and artifacts stay in the data directory chosen by the
user.

## Intended use

The project includes offensive security tooling. Use it only on systems you
own or have explicit written permission to test. The maintainers do not
support unauthorized access, and users are responsible for applicable law.

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting for the repository rather
than a public issue. Include the affected version, a minimal reproduction, and
the impact. Do not include secrets, personal data, or third-party data in the
report.

## Data handling

- `~/.xiish` can contain scan results, captured packets, hostnames, and
  credentials-like material produced by external tools. Treat it as sensitive.
- The repository `.gitignore` excludes runtime data, logs, captures, and
  generated reports. Check `git status` before committing.
- Plugin files execute with the same privileges as XIISH. Review plugins before
  installing them.
