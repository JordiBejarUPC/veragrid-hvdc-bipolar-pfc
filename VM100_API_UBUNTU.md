# VM100 access and compute API from Ubuntu

This note records what we verified on 6 November 2026. The full client kit and
current operating instructions are in `~/Desktop/Pablo/`. Keep the personal
Guacamole password and compute API token files private and out of this repository,
job ZIPs, logs, and chats.

## Two ways to use VM100

- **Remote desktop:** On the eRoots network, open
  `https://eroots-ci.local/remote/`, sign in with your personal Guacamole account,
  and open **VM100 - PowerFactory and PSCAD**. Only one person can use the
  desktop at a time. If prompted to disconnect someone else, decline and arrange
  a handover. Save work and use `Ctrl+Alt+Shift` → **Disconnect** when finished.
- **Compute API:** Submit a ZIP containing `manifest.json`, a script under
  `scripts/`, and optional files under `data/`. The server runs the script without
  an interactive desktop and returns files written under `output/`. The API uses
  a separate personal bearer token. The supplied `.ps1` clients are for Windows;
  they do not run directly in Ubuntu's default shell.

The API is at `https://DESKTOP-5D08EBM/api/v1`. Its public health route is
`/health`; authenticated routes include `/jobs`, `/jobs/{id}`, `/jobs/{id}/logs`,
`/jobs/{id}/result`, and `/jobs/{id}/cancel`. See
`VM100_ACCESS_AND_API_GUIDE_2026-11-06.md` inside the client kit for the ZIP
format and full workflow.

## Ubuntu name resolution and TLS

On the Ubuntu machine we checked, the Windows single-label name
`DESKTOP-5D08EBM` did not resolve. The mDNS name `DESKTOP-5D08EBM.local` did
resolve and reached the gateway. The gateway certificate, however, identifies
`DESKTOP-5D08EBM`, so requesting the `.local` URL directly fails TLS name
verification. The certificate is self-signed and is not in Ubuntu's default
trust store.

We fetched the public gateway certificate and checked its SHA-1 thumbprint
against the value published in the kit:

```bash
openssl s_client -connect DESKTOP-5D08EBM.local:443 \
  -servername DESKTOP-5D08EBM -showcerts </dev/null 2>/dev/null \
  | openssl x509 -out vm100-gateway.pem
openssl x509 -in vm100-gateway.pem -noout -fingerprint -sha1 \
  -subject -ext subjectAltName
```

The expected thumbprint is
`50:CF:06:83:C2:27:B4:83:D9:A2:93:98:D7:DE:E0:ED:07:A6:ED:8C`.
**Compare it before trusting or using the certificate.** If it differs, stop and
contact the VM100 administrator. Once it matches, the following health check
keeps the certificate's host name in the URL while connecting through mDNS:

```bash
curl --cacert ./vm100-gateway.pem \
  --connect-to DESKTOP-5D08EBM:443:DESKTOP-5D08EBM.local:443 \
  https://DESKTOP-5D08EBM/api/v1/health
```

This returned `"status":"ready"` on 6 November 2026. It avoids a fixed IP
address and does not disable TLS verification. The certificate file contains
only the public certificate; the personal API token is separate.

## Using the compute API (verified 2 to 3 December 2026)

These points come from about twenty jobs run from Ubuntu. What runs inside a
job (PowerFactory, its Python binding and DGS import) is described in
`trunk/power_factory_validation/POWERFACTORY_2024_JOBS.md`.

### Calling the API

- Read the bearer token from the private credential file into a temporary header
  file with mode 0600, pass it with `curl -H @file`, and delete it straight after
  the call. That keeps the token out of command lines, shell history and logs.
- Use the same `--cacert` and `--connect-to` options as in the health check.
- Submit a job by posting the ZIP body itself, not a multipart form:
  `POST /jobs -H "Content-Type: application/zip" --data-binary @job.zip`.
  The reply holds `JobId` and `State` (`queued`, `running`, `succeeded`, `failed`).
- `GET /jobs/{id}` returns the state, `GET /jobs/{id}/logs` the console output and
  `GET /jobs/{id}/result` the ZIP of `output/`.
- `POST /jobs/{id}/cancel` needs an explicit `-H "Content-Length: 0"`.
- **On timeout the gateway returns no output files**, only the state. Make the
  job stop itself before `TimeoutSeconds`.
- Poll every 15 s or so, with a short `timeout` on each call, instead of one
  long blocking request.

### Job layout

`manifest.json` with `"Runtime": "powershell"`, `"Entrypoint": "scripts\\run.ps1"`,
the Python file name in `Arguments`, `TimeoutSeconds` and `"Outputs": ["output/**"]`.
Files under `data/` arrive below the job's `input` folder, so a script should find
them by searching from its working directory rather than by a fixed path.

### Shared machine

- The gateway runs four job slots, and jobs from all users share them.
- Python processes left over from earlier jobs run under the gateway's service
  account. A job cannot stop them: `Stop-Process` returns *Access denied*. Ask the
  VM100 administrator.
