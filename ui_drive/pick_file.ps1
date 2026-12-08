# Answers one native Windows file dialog for a ui_drive run. It refuses paths
# outside a valid run folder and acts only on a dialog owned by a process whose
# command line names that exact run folder. It answers the first matching dialog
# and then exits without touching any other dialog.
param(
    [Parameter(Mandatory = $true)][string]$RunDir,
    [Parameter(Mandatory = $true)][string]$FilePath,
    [Parameter(Mandatory = $true)][int]$TimeoutSeconds
)

function Refuse([string]$Reason) {
    Write-Output $Reason
    exit 2
}

try {
    $runDirFull = [System.IO.Path]::GetFullPath($RunDir)
    $runDirFull = $runDirFull.TrimEnd([char]92, [char]47)
    $filePathFull = [System.IO.Path]::GetFullPath($FilePath)
} catch {
    Refuse "invalid RunDir or FilePath"
}

if ((Split-Path -Leaf $runDirFull) -notmatch '^ui-drive-[0-9a-f]{32}$') {
    Refuse "RunDir leaf is not a ui-drive run folder"
}
if (-not (Test-Path -LiteralPath $runDirFull -PathType Container)) {
    Refuse "RunDir does not exist"
}

$runPrefix = $runDirFull + [System.IO.Path]::DirectorySeparatorChar
if (-not $filePathFull.StartsWith($runPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
    Refuse "FilePath is not inside RunDir"
}
if (-not (Test-Path -LiteralPath $filePathFull -PathType Leaf)) {
    Refuse "FilePath is not an existing file"
}

Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class PickW32 {
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, string l);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
}
"@

$root = [System.Windows.Automation.AutomationElement]::RootElement
$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
while ((Get-Date) -lt $deadline) {
    $dialogs = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants,
        (New-Object System.Windows.Automation.PropertyCondition(
            [System.Windows.Automation.AutomationElement]::ClassNameProperty, "#32770")))
    foreach ($dialog in $dialogs) {
        $procId = $dialog.Current.ProcessId
        $commandLine = (Get-CimInstance Win32_Process -Filter "ProcessId=$procId" -ErrorAction SilentlyContinue).CommandLine
        if ($null -eq $commandLine -or
            $commandLine.IndexOf($runPrefix, [System.StringComparison]::OrdinalIgnoreCase) -lt 0) {
            continue
        }

        # The file name box (id 1148) holds an Edit control. UI Automation's
        # Value and Invoke patterns do not work here, so use WM_SETTEXT and
        # then the dialog's IDOK command instead.
        $combo = $dialog.FindFirst([System.Windows.Automation.TreeScope]::Descendants,
            (New-Object System.Windows.Automation.PropertyCondition(
                [System.Windows.Automation.AutomationElement]::AutomationIdProperty, "1148")))
        if (-not $combo) { continue }
        $edit = $combo.FindFirst([System.Windows.Automation.TreeScope]::Descendants,
            (New-Object System.Windows.Automation.PropertyCondition(
                [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
                [System.Windows.Automation.ControlType]::Edit)))
        if (-not $edit) { $edit = $combo }
        $editHwnd = [IntPtr]$edit.Current.NativeWindowHandle
        $dialogHwnd = [IntPtr]$dialog.Current.NativeWindowHandle
        if ($editHwnd -eq [IntPtr]::Zero -or $dialogHwnd -eq [IntPtr]::Zero) { continue }
        [void][PickW32]::SendMessage($editHwnd, 0x000C, [IntPtr]::Zero, $filePathFull)
        Start-Sleep -Milliseconds 300
        [void][PickW32]::PostMessage($dialogHwnd, 0x0111, [IntPtr]1, [IntPtr]::Zero)
        Write-Output "picked $filePathFull"
        exit 0
    }
    Start-Sleep -Milliseconds 500
}

Write-Output "no matching Open dialog within $TimeoutSeconds s"
exit 1
