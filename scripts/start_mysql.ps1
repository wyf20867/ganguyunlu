<# 启动项目自带 MySQL 8 实例（端口 3307，数据目录为 ASCII 路径，避免中文路径兼容问题）
# 用法：
#   powershell -ExecutionPolicy Bypass -File scripts/start_mysql.ps1
#   powershell -ExecutionPolicy Bypass -File scripts/start_mysql.ps1 -Foreground   # 前台调试，Ctrl+C 停止
#
# 说明：
#   - 默认只监听 127.0.0.1，避免把开发库（root 无密码）暴露到局域网。
#   - 启动后会轮询端口，只有端口真正监听才打印成功；进程提前退出会打印错误日志尾部并以非 0 退出。
#>
param(
  [switch]$Foreground
)

$ErrorActionPreference = "Stop"
$MysqlHome = "D:\mysql-8.0.33-winx64"
$DataDir = Join-Path $env:USERPROFILE "bma_workspaces\gangu_mysql"
$LogFile = Join-Path $DataDir "m.err"
$Mysqld = Join-Path $MysqlHome "bin\mysqld.exe"
$Mysql = Join-Path $MysqlHome "bin\mysql.exe"
$Port = 3307

if (-not (Test-Path $Mysqld)) {
  Write-Host "未找到 mysqld：$Mysqld，请修改脚本中的 MysqlHome 或改用 SQLite/Docker" -ForegroundColor Red
  exit 1
}

$running = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($running) {
  Write-Host "MySQL $Port 已在运行（PID $($running.OwningProcess)）" -ForegroundColor Green
  exit 0
}

if (-not (Test-Path (Join-Path $DataDir "mysql"))) {
  Write-Host "初始化数据目录 $DataDir ..."
  New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
  & $Mysqld --no-defaults --initialize-insecure --basedir=$MysqlHome --datadir=$DataDir --log-error=$LogFile
  if ($LASTEXITCODE -ne 0) {
    Write-Host "数据目录初始化失败，请查看 $LogFile" -ForegroundColor Red
    exit 1
  }
}

$serverArgs = @(
  "--no-defaults",
  "--basedir=$MysqlHome",
  "--datadir=$DataDir",
  "--port=$Port",
  "--bind-address=127.0.0.1",
  "--log-error=$LogFile"
)

if ($Foreground) {
  Write-Host "前台启动 MySQL $Port（Ctrl+C 停止）..." -ForegroundColor Yellow
  & $Mysqld @serverArgs
  exit $LASTEXITCODE
}

Write-Host "启动 MySQL $Port ..."

# 用 WMI 创建进程：父进程是 WmiPrvSE，不挂在当前控制台作业上，
# 关闭终端/结束本会话时不会被一起回收（Start-Process 曾出现“刚起就被杀”）。
$quoted = ($serverArgs | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) -join ' '
$commandLine = '"' + $Mysqld + '" ' + $quoted
$procId = $null
try {
  $created = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
    CommandLine    = $commandLine
    CurrentDirectory = $MysqlHome
  }
  if ($created.ReturnValue -eq 0) { $procId = $created.ProcessId }
} catch {
  Write-Host "WMI 启动失败，回退到 Start-Process：$($_.Exception.Message)" -ForegroundColor Yellow
}

if (-not $procId) {
  $proc = Start-Process -FilePath $Mysqld -ArgumentList $serverArgs -WindowStyle Hidden -PassThru
  $procId = $proc.Id
}

# 轮询端口，最长等 30 秒；只看初始化输出或固定 sleep 会把“启动失败”误报为成功
$ready = $false
for ($i = 0; $i -lt 30; $i++) {
  Start-Sleep -Seconds 1
  if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    $ready = $true
    break
  }
}

if (-not $ready) {
  Write-Host "MySQL 启动失败（PID $procId）。$LogFile 末尾：" -ForegroundColor Red
  if (Test-Path $LogFile) { Get-Content $LogFile -Tail 20 | ForEach-Object { Write-Host "  $_" } }
  Write-Host "可改用前台模式排查：powershell -ExecutionPolicy Bypass -File scripts/start_mysql.ps1 -Foreground" -ForegroundColor Yellow
  exit 1
}

& $Mysql -h 127.0.0.1 -P $Port -u root --protocol=TCP -e "SELECT VERSION();"
if ($LASTEXITCODE -ne 0) {
  Write-Host "端口已监听但 root 连接失败，请检查数据目录与账号初始化" -ForegroundColor Red
  exit 1
}

Write-Host "MySQL 已启动：127.0.0.1:$Port（仅监听本机，root 无密码，仅开发用）" -ForegroundColor Green
