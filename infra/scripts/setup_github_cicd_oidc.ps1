<#
.SYNOPSIS
  Show the ABsquareHR GitHub Actions deploy role.
#>
$ErrorActionPreference = "Stop"
aws iam get-role --role-name absquarehr-github-actions-role --query "Role.Arn" --output text
Write-Host "Trust accepts repo:sumiteagle007/ABsquareHR and the immutable subject repo:sumiteagle007@371767532/ABsquareHR@1510024454."
Write-Host "The role can deploy only absquarehr-uat-server."
