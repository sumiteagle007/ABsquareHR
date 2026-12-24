<#
.SYNOPSIS
  Show the ABsquareHR GitHub Actions deploy role.
#>
$ErrorActionPreference = "Stop"
aws iam get-role --role-name absquarehr-github-actions-role --query "Role.Arn" --output text
Write-Host "Trust is limited to repo:sumiteagle007/ABsquareHR."
Write-Host "The role can deploy only absquarehr-uat-server."
