Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

Set-Location -LiteralPath $PSScriptRoot
Write-Host "Menjalankan Telegram cleanup..."
Write-Host "Login pertama kali akan meminta nomor Telegram dan kode login dari aplikasi Telegram."
Write-Host "Mode: hapus chat pribadi, keluar dari grup/channel orang lain, skip grup/channel milik sendiri."
python .\telegram_cleanup.py --delete --yes --revoke-private
