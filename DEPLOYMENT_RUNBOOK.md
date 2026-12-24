# ABsquareHR deployment runbook

ABsquareHR runs on its own host, database, bucket, IAM roles, and DNS name.

## Live site

| Item | Value |
|---|---|
| Public URL | `https://hrms.joinabsquare.com` |
| Health | `https://hrms.joinabsquare.com/health` |
| Host | `absquarehr-uat-server` |
| Region | `ap-south-1` |
| Elastic IP | `3.7.43.67` |
| Upload bucket | `absquarehr-uploads-717958780642` |
| Host role | `absquarehr-uat-ec2-role` |
| Deploy role | `absquarehr-github-actions-role` |
| Database | `absquarehr` |
| Runtime role | `absquarehr_app` |
| Migrator role | `absquarehr_migrator` |

Public DNS for `hrms.joinabsquare.com` is an A record to `3.7.43.67`. Caddy serves HTTPS for that name. `www.joinabsquare.com` and `docs.joinabsquare.com` stay on their current records.

A leftover Squarespace record for `hrms.joinabsquare.com.joinabsquare.com` can be deleted. The site uses `hrms`.

## DNS still needed for mail

SES domain identity `joinabsquare.com` is pending. Add these records in Squarespace, then wait until SES shows the domain as verified.

| Type | Name | Value |
|---|---|---|
| CNAME | `pdckkxio73gwysofegdefa4dipwwqw7t._domainkey` | `pdckkxio73gwysofegdefa4dipwwqw7t.dkim.amazonses.com` |
| CNAME | `iszfzxwcjjovzv3lnsgkf6nkeza2brz3._domainkey` | `iszfzxwcjjovzv3lnsgkf6nkeza2brz3.dkim.amazonses.com` |
| CNAME | `v5laxob5uqeck5asaihthsdvyu5afuzm._domainkey` | `v5laxob5uqeck5asaihthsdvyu5afuzm.dkim.amazonses.com` |
| TXT | `@` | Add `include:amazonses.com` to the existing SPF record and keep `-all` |

Leave the Google MX records unchanged. The sender will be `rcm.inquiry@joinabsquare.com`. Until SES is verified, the application stays on `EMAIL_TRANSPORT=log`.

Squarespace adds `.joinabsquare.com` to the Name field. Enter only the left-hand name, such as `hrms` or `pdckkxio73gwysofegdefa4dipwwqw7t._domainkey`.

## Application defaults

- Public URL: `https://hrms.joinabsquare.com`
- Auth: local password and TOTP MFA
- Upload bucket: `absquarehr-uploads-717958780642`
- Terraform name prefix: `absquarehr`
- Terraform VPC CIDR: `10.50.0.0/16`

## GitHub Actions

CI runs on the ABsquareHR repository. The UAT deploy workflow is manual and targets only `absquarehr-uat-server` through `absquarehr-github-actions-role`.
