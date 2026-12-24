<#
.SYNOPSIS
  Disabled. This script previously trusted the KaryaHR GitHub repository and AWS role.
#>
throw "ABsquareHR must not reuse the KaryaHR GitHub OIDC role. Create a separate role only after the isolated deploy is approved."
