# Setzt den Resend API Key als Windows-Benutzervariable (dauerhaft + sofort aktiv)
[System.Environment]::SetEnvironmentVariable("RESEND_API_KEY", "re_6gyMoZ5v_7BfAe9tZhoZPv8Pepg36zjC4", "User")
$env:RESEND_API_KEY = "re_6gyMoZ5v_7BfAe9tZhoZPv8Pepg36zjC4"
Write-Host "RESEND_API_KEY wurde gesetzt. Bitte dieses Script jetzt loeschen."
