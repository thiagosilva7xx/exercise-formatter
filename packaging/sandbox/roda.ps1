# Roda DENTRO do Windows Sandbox. Grava tudo em saida\resultado.txt (ao lado deste script).
# Nenhum caractere fora do ASCII aqui: o caminho "prova c-cedilha a-til o" e montado com [char].
$ErrorActionPreference = 'Continue'
$desktop = 'C:\Users\WDAGUtilityAccount\Desktop'
$saida = Join-Path $desktop 'saida'
$pacotes = Join-Path $desktop 'pacotes'
$log = Join-Path $saida 'resultado.txt'
$resumo = [ordered]@{}

function Log([string]$text) {
    $text | Out-File -FilePath $log -Append -Encoding utf8
}
function Section([string]$title) {
    Log ''
    Log ('=== ' + $title + ' ===')
}
# O texto de um arquivo, ou '' se ele nao existe OU esta vazio. No Windows PowerShell 5.1, ler um arquivo vazio com Get-Content -Raw (mesmo com cast para string) devolve $null
# (nao ''), e o .Trim() seguinte lancava "You cannot call a method on a null-valued expression": os autotestes tem stderr vazio e caiam em FALHOU (excecao).
function Read-Text([string]$path) {
    if (-not (Test-Path $path)) { return '' }
    $raw = Get-Content $path -Raw -Encoding UTF8
    if ($null -eq $raw) { return '' }
    return [string]$raw
}

Remove-Item $log -ErrorAction SilentlyContinue
Log 'Provarq - teste no Windows Sandbox'

# ---------------------------------------------------------------- 1. ambiente
Section '1. AMBIENTE'
try {
    Log ('Data/hora: ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
    $os = Get-CimInstance Win32_OperatingSystem
    Log ('Windows: ' + $os.Caption + ' versao ' + $os.Version + ' compilacao ' + $os.BuildNumber)
    Log ('Usuario: ' + $env:USERNAME)
    foreach ($name in 'python', 'soffice', 'winword') {
        $found = & where.exe $name 2>&1
        if ($LASTEXITCODE -eq 0) { Log ("where $name : ENCONTRADO -> " + ($found -join '; ')) }
        else { Log ("where $name : nao encontrado (esperado)") }
    }
    $keys = 'HKLM:\SOFTWARE\Microsoft\Office', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Office', 'HKCU:\SOFTWARE\Microsoft\Office',
            'HKLM:\SOFTWARE\LibreOffice', 'HKLM:\SOFTWARE\WOW6432Node\LibreOffice', 'HKCU:\SOFTWARE\LibreOffice',
            'HKLM:\SOFTWARE\Python', 'HKLM:\SOFTWARE\WOW6432Node\Python', 'HKCU:\SOFTWARE\Python'
    foreach ($key in $keys) {
        if (Test-Path $key) { Log ("registro $key : PRESENTE") } else { Log ("registro $key : ausente") }
    }
} catch { Log ('ERRO no ambiente: ' + $_.Exception.Message) }

# ---------------------------------------------------------------- 2. hash
Section '2. SHA-256 DO ZIP'
$zip = Join-Path $pacotes 'Provarq_onedir.zip'
try {
    $hash = (Get-FileHash -Path $zip -Algorithm SHA256).Hash.ToUpper()
    $size = (Get-Item $zip).Length
    $sumsText = Get-Content (Join-Path $pacotes 'SHA256SUMS.txt') -Raw
    $expected = [regex]::Match($sumsText, '[0-9A-Fa-f]{64}').Value.ToUpper()
    Log ("Tamanho do zip: $size bytes")
    Log ("SHA-256 calculado: $hash")
    Log ("SHA-256 em SHA256SUMS.txt: $expected")
    $match = ($hash -eq $expected)
    Log ("Confere: $match")
    $resumo['SHA-256 confere com SHA256SUMS.txt'] = $(if ($match) { 'OK' } else { 'FALHOU' })
} catch {
    Log ('ERRO no hash: ' + $_.Exception.Message)
    $resumo['SHA-256 confere com SHA256SUMS.txt'] = 'FALHOU'
}

# ---------------------------------------------------------------- 3. extracao
Section '3. EXTRACAO (caminho com acento e espaco)'
$folderName = 'prova ' + [char]0x00E7 + [char]0x00E3 + 'o'
$dest = Join-Path $desktop $folderName
$exe = Join-Path $dest 'Provarq\Provarq.exe'
try {
    $watch = [Diagnostics.Stopwatch]::StartNew()
    Expand-Archive -Path $zip -DestinationPath $dest -Force
    $watch.Stop()
    $count = (Get-ChildItem $dest -Recurse -File).Count
    Log ("Destino: $dest")
    Log ("Arquivos extraidos: $count")
    Log ("Tempo de extracao: " + [math]::Round($watch.Elapsed.TotalSeconds, 1) + ' s')
    Log ("Executavel existe: " + (Test-Path $exe))
    $resumo['Extracao em "prova c-cedilha-a-til-o"'] = $(if ((Test-Path $exe) -and $count -gt 0) { 'OK' } else { 'FALHOU' })
} catch {
    Log ('ERRO na extracao: ' + $_.Exception.Message)
    $resumo['Extracao em "prova c-cedilha-a-til-o"'] = 'FALHOU'
}

# ---------------------------------------------------------------- 4. autotestes
function Run-Step([string]$label, [string[]]$arguments, [string]$okText, [int]$timeoutSeconds = 180, [int]$headLines = 0) {
    Section $label
    $safe = ($label -replace '[^A-Za-z0-9]+', '_')
    $out = Join-Path $saida ($safe + '.stdout.txt')
    $err = Join-Path $saida ($safe + '.stderr.txt')
    Log ('Comando: Provarq.exe ' + ($arguments -join ' '))
    if (-not (Test-Path $exe)) {
        Log 'Executavel ausente: passo nao executado.'
        return 'FALHOU'
    }
    try {
        $watch = [Diagnostics.Stopwatch]::StartNew()
        $argLine = ($arguments | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) -join ' '
        $process = Start-Process -FilePath $exe -ArgumentList $argLine -PassThru -NoNewWindow `
            -RedirectStandardOutput $out -RedirectStandardError $err
        $null = $process.Handle
        $finished = $process.WaitForExit($timeoutSeconds * 1000)
        $watch.Stop()
        Log ('Tempo: ' + [math]::Round($watch.Elapsed.TotalSeconds, 1) + ' s')
        if (-not $finished) {
            Log ("TIMEOUT: nao terminou em $timeoutSeconds s (processo $($process.Id) deixado como esta).")
            return 'FALHOU (timeout)'
        }
        $code = $process.ExitCode
        Log ("Codigo de retorno: $code")
        $stdout = Read-Text $out
        $stderr = Read-Text $err
        if ($headLines -gt 0) {
            Log ("--- saida padrao (primeiras $headLines linhas; completa em " + (Split-Path $out -Leaf) + ') ---')
            (($stdout -split "`r?`n") | Select-Object -First $headLines) | ForEach-Object { Log $_ }
        } else {
            Log '--- saida padrao ---'
            Log ($stdout.TrimEnd())
        }
        if ($stderr.Trim()) { Log '--- saida de erro ---'; Log ($stderr.TrimEnd()) }
        if ($code -eq 0 -and ($okText -eq '' -or $stdout -match [regex]::Escape($okText))) { return 'OK' }
        return "FALHOU (codigo $code)"
    } catch {
        Log ('ERRO ao executar: ' + $_.Exception.Message)
        return 'FALHOU (excecao)'
    }
}

$sample = Join-Path $pacotes 'amostras\prova_completa_dot.txt'
$dir1 = Join-Path $saida 'autoteste_1'
$dir2 = Join-Path $saida 'autoteste_pdf'
New-Item -ItemType Directory -Force -Path $dir1, $dir2 | Out-Null

$resumo['--self-test'] = Run-Step '4a. --self-test' @('--self-test', $sample, '--self-test-dir', $dir1) 'self-test OK'
$resumo['--self-test-pdf'] = Run-Step '4b. --self-test-pdf' @('--self-test', $sample, '--self-test-dir', $dir2, '--self-test-pdf') 'self-test-pdf OK'
$resumo['--gui-selftest (12 etapas)'] = Run-Step '4c. --gui-selftest' @('--gui-selftest') 'gui-selftest OK'

# --licenses: o programa grava tudo na saida padrao (o arquivo completo fica em saida\); no log, so as 5 primeiras linhas.
$resumo['--licenses'] = Run-Step '4d. --licenses' @('--licenses') '' 180 5

# ---------------------------------------------------------------- 5. arquivos gerados
Section '5. ARQUIVOS GERADOS PELOS AUTOTESTES (ja gravados em saida\)'
foreach ($d in $dir1, $dir2) {
    Log ($d + ':')
    Get-ChildItem $d -Recurse -File -ErrorAction SilentlyContinue | ForEach-Object { Log ('  ' + $_.FullName.Substring($saida.Length + 1) + '  (' + $_.Length + ' bytes)') }
}

# ---------------------------------------------------------------- 6. resumo
Section '6. RESUMO'
foreach ($key in $resumo.Keys) { Log ($key + ' : ' + $resumo[$key]) }
Log ''
Log ('Fim: ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
