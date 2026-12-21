<#
.SYNOPSIS
  Configures passwordless GitHub Actions -> AWS OIDC Federation and EC2 SSM Run Command
  for KaryaHR CI/CD (zero long-lived AWS keys or SSH keys stored in GitHub Secrets).
#>
param(
    [string]$Region = "ap-south-1",
    [string]$GitHubRepo = "sumiteagle007/KaryaHR"
)

$ErrorActionPreference = "Stop"

Write-Host "==> [1/4] Verifying AWS Caller Identity..." -ForegroundColor Cyan
$caller = aws sts get-caller-identity --region $Region --output json | ConvertFrom-Json
$accountId = $caller.Account
Write-Host "    AWS Account: $accountId" -ForegroundColor Green

Write-Host "==> [2/4] Ensuring GitHub Actions IAM OIDC Identity Provider..." -ForegroundColor Cyan
$oidcArn = "arn:aws:iam::${accountId}:oidc-provider/token.actions.githubusercontent.com"
$providers = (aws iam list-open-id-connect-providers --output json | ConvertFrom-Json).OpenIDConnectProviderList
$hasOidc = $false
foreach ($p in $providers) {
    if ($p.Arn -eq $oidcArn) { $hasOidc = $true }
}
if (-not $hasOidc) {
    aws iam create-open-id-connect-provider `
        --url "https://token.actions.githubusercontent.com" `
        --client-id-list "sts.amazonaws.com" `
        --thumbprint-list "6938fd4d98bab03faadb97b34396831e3780aea1" | Out-Null
    Write-Host "    Created OIDC Provider: $oidcArn" -ForegroundColor Green
} else {
    Write-Host "    OIDC Provider Exists: $oidcArn" -ForegroundColor Green
}

Write-Host "==> [3/4] Configuring EC2 SSM Instance Profile (karyahr-uat-ec2-ssm-profile)..." -ForegroundColor Cyan
$ec2RoleName = "karyahr-uat-ec2-ssm-role"
$ec2ProfileName = "karyahr-uat-ec2-ssm-profile"
$ec2TrustFile = Join-Path $env:TEMP "karyahr_ec2_trust.json"
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$ec2TrustJson = @"
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": { "Service": "ec2.amazonaws.com" },
      "Action": "sts:AssumeRole"
    }
  ]
}
"@
[System.IO.File]::WriteAllText($ec2TrustFile, $ec2TrustJson, $utf8NoBom)

$prevEap = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$null = aws iam get-role --role-name $ec2RoleName 2>$null
$roleExists = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = $prevEap

if (-not $roleExists) {
    aws iam create-role --role-name $ec2RoleName --assume-role-policy-document "file://$ec2TrustFile" | Out-Null
}
aws iam attach-role-policy --role-name $ec2RoleName --policy-arn "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore" | Out-Null

$ErrorActionPreference = "Continue"
$null = aws iam get-instance-profile --instance-profile-name $ec2ProfileName 2>$null
$profileExists = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = $prevEap

if (-not $profileExists) {
    aws iam create-instance-profile --instance-profile-name $ec2ProfileName | Out-Null
    aws iam add-role-to-instance-profile --instance-profile-name $ec2ProfileName --role-name $ec2RoleName | Out-Null
    Start-Sleep -Seconds 8
}

$instId = (aws ec2 describe-instances --region $Region --filters "Name=tag:Name,Values=karyahr-uat-server" "Name=instance-state-name,Values=running,stopped" --query "Reservations[0].Instances[0].InstanceId" --output text).Trim()
if ($instId -and $instId -ne "None") {
    $assocId = (aws ec2 describe-iam-instance-profile-associations --region $Region --filters "Name=instance-id,Values=$instId" --query "IamInstanceProfileAssociations[0].AssociationId" --output text).Trim()
    if (-not $assocId -or $assocId -eq "None") {
        aws ec2 associate-iam-instance-profile --region $Region --instance-id $instId --iam-instance-profile "Name=$ec2ProfileName" | Out-Null
        Write-Host "    Attached SSM profile to EC2 instance $instId" -ForegroundColor Green
    } else {
        Write-Host "    EC2 instance $instId already has IAM instance profile ($assocId)" -ForegroundColor Green
    }
}

Write-Host "==> [4/4] Configuring Least-Privilege GitHub Actions OIDC Role (karyahr-github-actions-cicd-role)..." -ForegroundColor Cyan
$ghRoleName = "karyahr-github-actions-cicd-role"
$ghTrustFile = Join-Path $env:TEMP "karyahr_gh_oidc_trust.json"
$ghPolicyFile = Join-Path $env:TEMP "karyahr_gh_cicd_policy.json"

$ghTrustJson = @"
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": { "Federated": "$oidcArn" },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": [
            "repo:${GitHubRepo}:ref:refs/heads/main",
            "repo:${GitHubRepo}:ref:refs/tags/v*",
            "repo:${GitHubRepo}:environment:uat",
            "repo:${GitHubRepo}:environment:production",
            "repo:sumiteagle007@371767532/KaryaHR@1505371939:ref:refs/heads/main",
            "repo:sumiteagle007@371767532/KaryaHR@1505371939:ref:refs/tags/v*",
            "repo:sumiteagle007@371767532/KaryaHR@1505371939:environment:uat",
            "repo:sumiteagle007@371767532/KaryaHR@1505371939:environment:production"
          ]
        }
      }
    }
  ]
}
"@
[System.IO.File]::WriteAllText($ghTrustFile, $ghTrustJson, $utf8NoBom)

$ghPolicyJson = @"
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "UatEc2DiscoveryAndSsmDeploy",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeInstances",
        "ssm:DescribeInstanceInformation",
        "ssm:GetCommandInvocation",
        "ssm:ListCommandInvocations"
      ],
      "Resource": "*"
    },
    {
      "Sid": "SsmSendCommandScopedToUatTag",
      "Effect": "Allow",
      "Action": "ssm:SendCommand",
      "Resource": "arn:aws:ssm:${Region}::document/AWS-RunShellScript"
    },
    {
      "Sid": "SsmSendCommandTargetUatInstances",
      "Effect": "Allow",
      "Action": "ssm:SendCommand",
      "Resource": "arn:aws:ec2:${Region}:${accountId}:instance/*",
      "Condition": {
        "StringEquals": {
          "ssm:resourceTag/Environment": "uat"
        }
      }
    },
    {
      "Sid": "ProductionEcrPushAndEcsDeploy",
      "Effect": "Allow",
      "Action": [
        "ecr:GetAuthorizationToken",
        "ecr:BatchCheckLayerAvailability",
        "ecr:CompleteLayerUpload",
        "ecr:InitiateLayerUpload",
        "ecr:PutImage",
        "ecr:UploadLayerPart",
        "ecr:BatchGetImage",
        "ecr:DescribeRepositories",
        "ecs:DescribeServices",
        "ecs:DescribeTaskDefinition",
        "ecs:DescribeTasks",
        "ecs:RegisterTaskDefinition",
        "ecs:RunTask",
        "ecs:UpdateService",
        "iam:PassRole"
      ],
      "Resource": "*"
    }
  ]
}
"@
[System.IO.File]::WriteAllText($ghPolicyFile, $ghPolicyJson, $utf8NoBom)

$ErrorActionPreference = "Continue"
$null = aws iam get-role --role-name $ghRoleName 2>$null
$ghRoleExists = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = $prevEap

if (-not $ghRoleExists) {
    aws iam create-role --role-name $ghRoleName --assume-role-policy-document "file://$ghTrustFile" | Out-Null
} else {
    aws iam update-assume-role-policy --role-name $ghRoleName --policy-document "file://$ghTrustFile" | Out-Null
}
aws iam put-role-policy --role-name $ghRoleName --policy-name "karyahr-github-cicd-policy" --policy-document "file://$ghPolicyFile" | Out-Null

$roleArn = (aws iam get-role --role-name $ghRoleName --query "Role.Arn" --output text).Trim()
Write-Host "    GitHub Actions OIDC Role Ready: $roleArn" -ForegroundColor Green
