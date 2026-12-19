using System;
using System.Windows.Automation;
Console.OutputEncoding = System.Text.Encoding.UTF8;
var h = FindWindow(null, "試験の窓");
Console.WriteLine($"hwnd={h}");
var w = h == IntPtr.Zero ? null : AutomationElement.FromHandle(h);
if (w == null) { Console.WriteLine("窓なし"); return; }
foreach (AutomationElement e in w.FindAll(TreeScope.Descendants, Condition.TrueCondition))
  Console.WriteLine($"{e.Current.ControlType.ProgrammaticName} | {e.Current.Name}");
var edit = w.FindFirst(TreeScope.Descendants, new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Edit));
((ValuePattern)edit.GetCurrentPattern(ValuePattern.Pattern)).SetValue("こんにちは");
var btn = w.FindFirst(TreeScope.Descendants, new PropertyCondition(AutomationElement.NameProperty, "押す"));
((InvokePattern)btn.GetCurrentPattern(InvokePattern.Pattern)).Invoke();
System.Threading.Thread.Sleep(500);
var lab = w.FindFirst(TreeScope.Descendants, new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Text));
Console.WriteLine("結果: " + lab?.Current.Name);

[System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode)]
static extern IntPtr FindWindow(string? c, string n);
