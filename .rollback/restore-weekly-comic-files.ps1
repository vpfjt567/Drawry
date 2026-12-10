$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$archive = Join-Path $PSScriptRoot 'weekly-comic-baseline-0f136d3.zip'
if (-not (Test-Path -LiteralPath $archive)) { throw "Baseline archive not found: $archive" }

$tempRoot = Join-Path $env:TEMP ("drawry-weekly-comic-restore-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tempRoot | Out-Null
try {
    Expand-Archive -LiteralPath $archive -DestinationPath $tempRoot
    $restorePaths = @(
        'backend/app/main.py',
        'backend/app/models/__init__.py',
        'backend/app/models/weekly_comic.py',
        'backend/app/services/theme_image_generator.py',
        'requirements.txt',
        'frontend/src/pages/MyPage.jsx',
        'frontend/src/components/comic/ComicGrid.jsx',
        'frontend/src/components/comic/ComicModal.jsx'
    )
    foreach ($relativePath in $restorePaths) {
        $source = Join-Path $tempRoot $relativePath
        $target = Join-Path $repoRoot $relativePath
        if (-not (Test-Path -LiteralPath $source)) { throw "Baseline file missing: $relativePath" }
        Copy-Item -LiteralPath $source -Destination $target -Force
    }

    $removePaths = @(
        'backend/app/api/weekly_comics.py',
        'backend/app/schemas/weekly_comics.py',
        'backend/app/services/weekly_comic_analyzer.py',
        'backend/app/services/weekly_comic_image.py',
        'backend/app/services/weekly_comic_image_composer.py',
        'backend/app/services/weekly_comic_quality.py',
        'backend/app/services/weekly_comic_prompt.py',
        'backend/app/services/weekly_comic_service.py',
        'backend/migrations/versions/20261210_0015_create_weekly_comic_jobs.py',
        'backend/tests/test_weekly_comic_logic.py',
        'frontend/src/api/weeklyComicApi.js',
        'frontend/src/components/comic/WeeklyComicTab.jsx'
    )
    foreach ($relativePath in $removePaths) {
        $target = Join-Path $repoRoot $relativePath
        if (Test-Path -LiteralPath $target -PathType Leaf) { Remove-Item -LiteralPath $target -Force }
    }
    Write-Host 'Weekly comic source files restored. This script does not alter the database.'
}
finally {
    $resolvedTemp = [System.IO.Path]::GetFullPath($tempRoot)
    $resolvedTempBase = [System.IO.Path]::GetFullPath($env:TEMP) + [System.IO.Path]::DirectorySeparatorChar
    if ($resolvedTemp.StartsWith($resolvedTempBase, [System.StringComparison]::OrdinalIgnoreCase)) {
        Remove-Item -LiteralPath $resolvedTemp -Recurse -Force
    }
}
