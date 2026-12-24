<#
.SYNOPSIS
  Deploy ABsquareHR to absquarehr-uat-server.
#>
$ErrorActionPreference = "Stop"
$InstanceId = "i-0e4015801d6f8a939"
$Region = "ap-south-1"

$command = @'
set -euo pipefail
cd /opt/absquarehr
git fetch origin cursor/absquarehr-rebrand-3f8c
git checkout cursor/absquarehr-rebrand-3f8c
git pull --ff-only origin cursor/absquarehr-rebrand-3f8c
docker compose -f docker-compose.uat.yml --env-file .env up -d --build
curl -fsS https://hrms.joinabsquare.com/health
'@

$commandId = aws ssm send-command `
  --region $Region `
  --instance-ids $InstanceId `
  --document-name "AWS-RunShellScript" `
  --comment "Deploy ABsquareHR UAT" `
  --parameters "commands=$command" `
  --query "Command.CommandId" `
  --output text

Write-Host "Started ABsquareHR deploy command $commandId on $InstanceId"
