# Starts the user-space Postgres (with pgvector) used for local development on this machine.
$b = "$PSScriptRoot\.tools\pg\Library\bin"; $d = "$PSScriptRoot\.tools\pgdata"
Start-Process -FilePath "$b\postgres.exe" -ArgumentList "-D", "`"$d`"", "-p", "5433" -WindowStyle Hidden
