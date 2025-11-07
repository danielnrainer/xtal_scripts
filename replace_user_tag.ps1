<#
Replace <__USER__> tags in experiment_results.xmlinfo files and optionally exp_*_sample.ini files

Usage (interactive):
    Run the script and follow prompts.
    It will ask for the directory to search (leave empty for current), the replacement
    user name, whether to create backups (.bak files), and whether to also update
    exp_*_sample.ini files.

Example:
    .\replace_user_tag.ps1

Example (non-interactive):
    pwsh -File .\replace_user_tag.ps1

What it does:
    - Recursively finds files named "experiment_results.xmlinfo" under the given directory
    - Replaces all occurrences of <__USER__>...</__USER__> with <__USER__>New User</__USER__>
    - Optionally also updates exp_*_sample.ini files in the pattern:
      root/exp_XXX/expinfo/exp_XXX_sample.ini
      Changes the line: name="Old Name" to name="New Name" in the [User] section
    - Optionally creates a .bak backup copy of each modified file

This script uses only built-in PowerShell features and should run with pwsh.exe.
#>

param()

# Prompt the user for input
$directory = Read-Host "Enter directory to search (leave empty for current directory)"
if ([string]::IsNullOrWhiteSpace($directory)) {
    $directory = (Get-Location).Path
}

$replacement = Read-Host "Enter replacement value for <__USER__> tag (e.g. 'New User')"
if ($null -eq $replacement) { $replacement = "" }

$updateIniPrompt = Read-Host "Also update exp_*_sample.ini files? (y/N) [N]"
$updateIniFiles = if ($updateIniPrompt -match '^[Yy]') { $true } else { $false }

$backupPrompt = Read-Host "Create .bak backup for each file? (Y/n) [Y]"
$createBackup = if ($backupPrompt -eq "" -or $backupPrompt -match '^[Yy]') { $true } else { $false }

Write-Host "Searching in: $directory"
Write-Host "Replacement text: $replacement"
Write-Host "Update INI files: $updateIniFiles"
Write-Host "Create backups: $createBackup"

# Find files (recursively)
try {
    $files = Get-ChildItem -Path $directory -Recurse -Filter "experiment_results.xmlinfo" -File -ErrorAction SilentlyContinue
} catch {
    Write-Error "Error searching directory: $_"
    exit 1
}

if (-not $files -or $files.Count -eq 0) {
    Write-Host "No 'experiment_results.xmlinfo' files found under: $directory"
    exit 0
}

# Regex pattern: singleline so that newlines within the tag are matched too
$pattern = '<__USER__>.*?</__USER__>'
$regexOptions = [System.Text.RegularExpressions.RegexOptions]::Singleline
$replacementText = "<__USER__>$replacement</__USER__>"

$modifiedCount = 0

foreach ($file in $files) {
    try {
        $content = Get-Content -Path $file.FullName -Raw -Encoding UTF8

        if ([System.Text.RegularExpressions.Regex]::IsMatch($content, $pattern, $regexOptions)) {
            if ($createBackup) {
                Copy-Item -Path $file.FullName -Destination ($file.FullName + ".bak") -Force
            }

            $newContent = [System.Text.RegularExpressions.Regex]::Replace($content, $pattern, $replacementText, $regexOptions)

            # Only write if changed
            if ($newContent -ne $content) {
                Set-Content -Path $file.FullName -Value $newContent -Encoding UTF8
                Write-Host "Replaced in: $($file.FullName)"
                $modifiedCount++
            } else {
                Write-Host "No change needed for: $($file.FullName)"
            }
        } else {
            Write-Host "No <__USER__> tag found in: $($file.FullName)"
        }
    } catch {
        Write-Warning "Error processing $($file.FullName): $_"
    }
}

Write-Host "Done. Modified $modifiedCount experiment_results.xmlinfo file(s)."

# Process exp_*_sample.ini files if requested
if ($updateIniFiles) {
    Write-Host "`nSearching for exp_*_sample.ini files..."
    
    try {
        $iniFiles = Get-ChildItem -Path $directory -Recurse -Filter "exp_*_sample.ini" -File -ErrorAction SilentlyContinue
    } catch {
        Write-Error "Error searching for INI files: $_"
        exit 1
    }

    if (-not $iniFiles -or $iniFiles.Count -eq 0) {
        Write-Host "No 'exp_*_sample.ini' files found under: $directory"
    } else {
        $iniModifiedCount = 0
        # Pattern to match: name="anything" in the [User] section
        $iniPattern = '(name\s*=\s*")[^"]*(")'
        $iniReplacement = "`${1}$replacement`${2}"

        foreach ($iniFile in $iniFiles) {
            try {
                $iniContent = Get-Content -Path $iniFile.FullName -Raw -Encoding UTF8

                # Check if file contains [User] section
                if ($iniContent -match '\[User\]') {
                    # Split by sections to only replace in [User] section
                    $lines = Get-Content -Path $iniFile.FullName -Encoding UTF8
                    $inUserSection = $false
                    $modified = $false
                    $newLines = @()

                    foreach ($line in $lines) {
                        if ($line -match '^\[User\]') {
                            $inUserSection = $true
                            $newLines += $line
                        } elseif ($line -match '^\[.*\]') {
                            $inUserSection = $false
                            $newLines += $line
                        } elseif ($inUserSection -and $line -match '^name\s*=\s*"[^"]*"') {
                            $newLine = $line -replace '^(name\s*=\s*")[^"]*(")', "`${1}$replacement`${2}"
                            if ($newLine -ne $line) {
                                $modified = $true
                            }
                            $newLines += $newLine
                        } else {
                            $newLines += $line
                        }
                    }

                    if ($modified) {
                        if ($createBackup) {
                            Copy-Item -Path $iniFile.FullName -Destination ($iniFile.FullName + ".bak") -Force
                        }
                        $newLines | Set-Content -Path $iniFile.FullName -Encoding UTF8
                        Write-Host "Replaced in: $($iniFile.FullName)"
                        $iniModifiedCount++
                    } else {
                        Write-Host "No change needed for: $($iniFile.FullName)"
                    }
                } else {
                    Write-Host "No [User] section found in: $($iniFile.FullName)"
                }
            } catch {
                Write-Warning "Error processing $($iniFile.FullName): $_"
            }
        }

        Write-Host "Done. Modified $iniModifiedCount exp_*_sample.ini file(s)."
    }
}

