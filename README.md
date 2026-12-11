# API-Driven Interface/VLAN Provisioner

Reads pending network tickets from a REST API over HTTPS, validates them, applies them
to a Cisco IOS XE device with NETCONF, verifies the result, updates each ticket and
posts a summary to Webex. IT26210 (DEVASC) alternative assessment.

## Layout and owners

| Path | Purpose | Owner | Stories |
| --- | --- | --- | --- |
| `mock_api/` | Flask ticket API and sample tickets | Member 1 | US-01, 06 |
| `provisioner/api_client.py`, `main.py` | API calls and command line | Member 1 | US-01, 06 |
| `provisioner/builder.py`, `netconf_client.py` | XML, apply, read-back | Member 2 | US-03, 04 |
| `Jenkinsfile`, `.gitignore`, `.env.example` | CI and secrets | Member 3 | US-08, 09 |
| `provisioner/validator.py`, `processor.py`, `notifier.py` | Rules, batch, Webex | Member 4 | US-02, 05, 07 |
| `tests/` | One test file per component | Each owner | |

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # fill in, never commit
openssl req -x509 -newkey rsa:2048 -nodes -days 30 \
  -keyout key.pem -out cert.pem -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost"
```

On Windows, activate with `.venv\Scripts\activate` and run these commands in Git Bash
(activate there with `source .venv/Scripts/activate`).
Git Bash rewrites `/CN=localhost` into a file path, so put `MSYS_NO_PATHCONV=1` in front of `openssl`.

On the device (lab only): `netconf-yang`, with a privilege 15 user.

## Run

```bash
python -m mock_api.app                 # terminal 1
set -a; source .env; set +a            # terminal 2 (quote values with spaces or symbols)
python -m provisioner.main --dry-run   # no device or Webex needed
python -m provisioner.main
python -m pytest
```

Restart the mock API to reset the tickets.

The client accepts only `https://` URLs, always checks the certificate and waits 10 seconds
per call. Only pending tickets are processed.
Each ticket is marked `completed`, `rejected` or `failed` as soon as it is done,
and a ticket with a final status is not processed again. If the device cannot be reached,
tickets stay `pending`.

## Environment variables

`API_URL`, `API_CA_CERT`, `DEVICE_HOST`, `DEVICE_USER`, `DEVICE_PASS`, `WEBEX_TOKEN`,
`WEBEX_ROOM_ID`, `PROTECTED_INTERFACES`. See `.env.example`.

## Workflow

- `main` is always demo-ready; no direct pushes.
- Branches: `feature/US-03-netconf-vlan`, `fix/US-05-status`.
- Commits: `feat(US-02): reject reserved VLANs`.
- Pull requests need one approval and a passing Jenkins build.
- Reviewers: Members 1 and 2 review each other, as do Members 3 and 4.
- Tag `v1.0` after the final rehearsal.

## Board

Columns: Backlog, Ready, In progress, In review, Done. One issue per story, US-01 to US-13.
Labels: `day-1` to `day-4`, `code`, `report`, `blocker`.

## Limitations

Lab use only (SSH host key checking is off). Mock ticketing API. No delete or rollback.
One device per run. Changes are not saved to startup-config.
