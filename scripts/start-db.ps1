# Starts PostgreSQL in Ubuntu (WSL) and keeps it running until this window is closed.
# Without an open session, Windows shuts Ubuntu down after a short idle period.
Write-Host "Knowra's database is available on 127.0.0.1:5432. Press Ctrl+C to stop holding it open."
wsl -d Ubuntu --exec sleep infinity
