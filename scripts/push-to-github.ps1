<#
.SYNOPSIS
  Add Git remote origin and push the develop branch to GitHub (first-time setup).

.PARAMETER Owner
  GitHub username or organization name.

.PARAMETER Repo
  Repository name (as shown in the GitHub URL).

.PARAMETER UseSsh
  If set, use git@github.com:Owner/Repo.git instead of HTTPS.

.EXAMPLE
  .\scripts\push-to-github.ps1 -Owner Aitzgorri -Repo rMoney_cursor

.EXAMPLE
  .\scripts\push-to-github.ps1 -Owner Aitzgorri -Repo rMoney_cursor -UseSsh
#>
param(
  [Parameter(Mandatory = $true)]
  [string] $Owner,

  [Parameter(Mandatory = $true)]
  [string] $Repo,

  [switch] $UseSsh
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $root

$url = if ($UseSsh) {
  "git@github.com:${Owner}/${Repo}.git"
} else {
  "https://github.com/${Owner}/${Repo}.git"
}

$existing = git remote get-url origin 2>$null
if ($LASTEXITCODE -eq 0) {
  Write-Host "Remote 'origin' already exists: $existing"
  $replace = Read-Host "Remove and replace with $url ? (y/N)"
  if ($replace -eq 'y' -or $replace -eq 'Y') {
    git remote remove origin
  } else {
    Write-Host "Aborted."
    exit 1
  }
}

git remote add origin $url
Write-Host "Added origin -> $url"
git push -u origin develop
Write-Host "Done. Default branch on GitHub can be set to 'develop' in repo Settings if needed."
