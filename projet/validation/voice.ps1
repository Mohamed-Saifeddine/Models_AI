param([string]$TranscriptPath, [string]$WavPath, [int]$Rate = 0)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$speaker = [System.Speech.Synthesis.SpeechSynthesizer]::new()
try {
    $voice = $speaker.GetInstalledVoices() | Where-Object {
        $_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq 'fr'
    } | Select-Object -First 1
    if (-not $voice) { throw 'Aucune voix francaise System.Speech disponible.' }
    $speaker.SelectVoice($voice.VoiceInfo.Name)
    $speaker.Rate = $Rate
    $speaker.SetOutputToWaveFile($WavPath)
    $speaker.Speak((Get-Content -LiteralPath $TranscriptPath -Raw))
    $speaker.SetOutputToNull()
} finally {
    $speaker.Dispose()
}

