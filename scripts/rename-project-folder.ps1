# Закройте Cursor/терминалы с открытым проектом, затем выполните из PowerShell:
$parent = "c:\Users\alex\Downloads\Library\projects"
$old = Join-Path $parent "lego_star_wars"
$new = Join-Path $parent "sw_arena_board_game"
if (-not (Test-Path $old)) { Write-Error "Нет $old"; exit 1 }
if (Test-Path $new) { Write-Error "Уже существует $new"; exit 1 }
Rename-Item -LiteralPath $old -NewName "sw_arena_board_game"
Write-Host "Готово: $new"