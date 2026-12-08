$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$restoreMap = @{
    'image_theme.py' = 'backend\app\services\image_theme.py'
    'image_pipeline.py' = 'backend\app\services\image_pipeline.py'
    'diary_draft_service.py' = 'backend\app\services\diary_draft_service.py'
    'diary.py' = 'backend\app\api\diary.py'
    'theme.py' = 'backend\app\api\theme.py'
    'test_image_theme.py' = 'backend\app\test_image_theme.py'
}

foreach ($source in $restoreMap.Keys) {
    $backupPath = Join-Path $PSScriptRoot $source
    $destinationPath = Join-Path $repoRoot $restoreMap[$source]
    Copy-Item -LiteralPath $backupPath -Destination $destinationPath -Force
}

Write-Output 'Theme type_style files restored to their pre-change copies.'
