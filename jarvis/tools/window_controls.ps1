$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$r = [Console]::ReadLine() | ConvertFrom-Json
$element = [Windows.Automation.AutomationElement]
$root = $element::FromHandle([IntPtr][long]$r.handle)
if ($root.Current.ProcessId -ne $r.pid -or $root.Current.Name -cne $r.title) {throw 'stale'}
$control = [Windows.Automation.ControlType]
$conditions = foreach ($type in ($control::Button,$control::Edit,$control::Document)) {
    [Windows.Automation.PropertyCondition]::new($element::ControlTypeProperty,$type)
}
$filter = [Windows.Automation.OrCondition]::new([Windows.Automation.Condition[]]$conditions)
$items = $root.FindAll([Windows.Automation.TreeScope]::Descendants,$filter)
$rows = @()
foreach ($item in $items) {
    $c = $item.Current
    if (!$c.IsEnabled -or $c.IsOffscreen -or $c.IsPassword) {continue}
    $kind = if ($c.ControlType -eq $control::Button) {'click'} else {'fill'}
    if ($kind -eq 'click' -and !$c.Name) {continue}
    if ($kind -eq 'fill' -and $c.ControlType -eq $control::Document -and $r.editor -ne $true) {continue}
    $id = $item.GetRuntimeId() -join '.'
    if ($r.mode -eq 'list') {
        $rows += @{name=$c.Name;kind=$kind;id=$id}
        continue
    }
    if ($id -cne $r.id -or $kind -ne $r.mode -or $c.Name -cne $r.name) {continue}
    if ($kind -eq 'click') {
        $button = $item.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern)
        $button.Invoke()
    } else {
        $field = $item.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern)
        if ($field.Current.IsReadOnly -or $field.Current.Value.Length -ne 0) {throw 'occupied'}
        $field.SetValue($r.text)
        if ($field.Current.Value -cne $r.text) {throw 'unverified'}
    }
    [Console]::WriteLine('true')
    exit 0
}
if ($r.mode -ne 'list') {throw 'missing'}
[Console]::WriteLine((ConvertTo-Json -InputObject $rows -Depth 3 -Compress))

