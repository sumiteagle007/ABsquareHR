# ABsquareHR deployment runbook

ABsquareHR runs on its own host, database, bucket, IAM roles, and DNS name.

## Live site

| Item | Value |
|---|---|
| Public URL | `https://hrms.joinabsquare.com` |
| Health | `https://hrms.joinabsquare.com/health` |
| Host | `absquarehr-uat-server` |
| Instance | `i-021b5d0766a92c61f` (`m6g.medium`, Graviton/arm64) |
| Region | `ap-south-1` |
| Elastic IP | `3.7.43.67` |
| Upload bucket | `absquarehr-uploads-717958780642` |
| Host role | `absquarehr-uat-ec2-role` |
| Deploy role | `absquarehr-github-actions-role` |
| Database | `absquarehr` |
| Runtime role | `absquarehr_app` |
| Migrator role | `absquarehr_migrator` |

Public DNS for `hrms.joinabsquare.com` is an A record to `3.7.43.67`. Caddy serves HTTPS for that name. `www.joinabsquare.com` and `docs.joinabsquare.com` stay on their current records.

The previous x86 host `i-0e4015801d6f8a939` is stopped and kept as rollback. GitHub deploys target `i-021b5d0766a92c61f`.

A leftover Squarespace record for `hrms.joinabsquare.com.joinabsquare.com` can be deleted. The site uses `hrms`.

## Mail

SES domain identity `joinabsquare.com` is verified, and DKIM signing succeeded. The public SPF record is:

`v=spf1 include:secureserver.net include:_spf.google.com include:amazonses.com -all`

Google MX records were left unchanged. The sender is `rcm.inquiry@joinabsquare.com`.

## Application defaults

- Public URL: `https://hrms.joinabsquare.com`
- Auth: local password and TOTP MFA
- Upload bucket: `absquarehr-uploads-717958780642`
- Terraform name prefix: `absquarehr`
- Terraform VPC CIDR: `10.50.0.0/16`

## GitHub Actions

CI runs on the ABsquareHR repository. After CI succeeds on `main` or `cursor/absquarehr-rebrand-3f8c`, the UAT deploy workflow updates only `absquarehr-uat-server` through `absquarehr-github-actions-role`. The host clone originally tracked only `cursor/absquarehr-rebrand-3f8c`, so the deploy fetches every branch and then the target commit before checking it out. GitHub starts that automatic deploy after the workflow file is on `main`. A manual `workflow_dispatch` remains available.

`absquarehr-github-actions-role` trusts GitHub OIDC subjects for this repository in both forms: `repo:sumiteagle007/ABsquareHR:*` and `repo:sumiteagle007@371767532/ABsquareHR@1510024454:*`. The second form is the subject GitHub sends for this repository.
