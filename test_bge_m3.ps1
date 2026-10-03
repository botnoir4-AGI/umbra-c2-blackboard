$ollamaPath = "C:\Users\Adiguna\AppData\Local\Programs\Ollama\ollama.exe"
$model = "bge-m3"
$prompt = "Jelaskan apa itu AGI dalam satu kalimat puitis."

Write-Host "=== TESTING MODEL: $model ==="
Write-Host "Prompt: $prompt"
Write-Host ""

try {
    $result = & $ollamaPath run $model $prompt 2>&1
    Write-Host "RESPONSE:"
    Write-Host $result
} catch {
    Write-Host "ERROR: $_"
}
