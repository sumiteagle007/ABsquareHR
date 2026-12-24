# ABsquareHR deployment runbook

ABsquareHR is a separate application from KaryaHR. It may use the same AWS account, and it must use separate hosts, databases, buckets, Redis, secrets, security groups, and deploy roles.

## Do not touch

- KaryaHR UAT host `karyahr-uat-server`
- KaryaHR databases, buckets, IAM roles, and GitHub OIDC trust
- `www.joinabsquare.com` and `docs.joinabsquare.com`
- Squarespace DNS, until the record owner adds the records below

## Current public DNS

Queried through Google Public DNS on 24 Dec 2026:

| Name | Result |
|---|---|
| `joinabsquare.com` NS | `nsc1`–`nsc4.squarespacedns.com` |
| `www.joinabsquare.com` | CloudFront `dde1dgfvqhinn.cloudfront.net` |
| `docs.joinabsquare.com` | CloudFront `dt3febimkgh06.cloudfront.net` |
| `hrms.joinabsquare.com` | No A, AAAA, or CNAME record |
| MX | Google Workspace |
| SPF | `v=spf1 include:secureserver.net include:_spf.google.com -all` |
| DMARC | `v=DMARC1; p=none` |
| CAA | No CAA record published |

`hrms.joinabsquare.com` is not currently served by the KaryaHR AWS account. That account has no Route 53 zone.

## ABsquareHR host

Created on 24 Dec 2026, separate from `karyahr-uat-server`:

| Item | Value |
|---|---|
| Name | `absquarehr-uat-server` |
| Region | `ap-south-1` |
| Elastic IP | `3.7.43.67` |
| Current URL | `http://3.7.43.67` |
| Health | `http://3.7.43.67/health` |

The stack is running over HTTP on that address. HTTPS waits until the Squarespace `hrms` record points at `3.7.43.67`. After that record resolves, set `UAT_SITE_ADDRESS=hrms.joinabsquare.com` and `COOKIE_SECURE=true`, then restart the stack.

## Records to add

| Type | Name | Value | Purpose |
|---|---|---|---|
| A | `hrms` | `3.7.43.67` | HRMS site |
| TXT | `@` | Add `include:amazonses.com` to the existing SPF record, keeping `-all` | Allow the automated sender |
| CNAME | SES DKIM tokens | Values issued by SES for `joinabsquare.com` | Sign mail from `rcm.inquiry@joinabsquare.com` |

Leave the Google MX records unchanged. Do not change `www` or `docs`.

## Mail

The approved automated sender is `rcm.inquiry@joinabsquare.com`. The application stays on `EMAIL_TRANSPORT=log` until SES is verified and the SPF record includes SES. No mail credentials belong in this repository.

## Application defaults

- Public URL: `https://hrms.joinabsquare.com`
- Auth: local password and TOTP MFA
- Runtime database role: `absquarehr_app`
- Migrator role: `absquarehr_migrator`
- Database name for this clone: `absquarehr`
- Terraform name prefix: `absquarehr`
- Terraform VPC CIDR: `10.50.0.0/16`, separate from the KaryaHR default `10.40.0.0/16`

## GitHub Actions

CI may run. The UAT and production deploy workflows refuse to deploy, so a push or tag cannot target KaryaHR.
