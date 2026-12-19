using System;
using System.Windows.Automation;
var root = AutomationElement.RootElement;
var kids = root.FindAll(TreeScope.Children, Condition.TrueCondition);
Console.WriteLine($"top-level windows: {kids.Count}");
foreach (AutomationElement k in kids) Console.WriteLine($"  {k.Current.ControlType.ProgrammaticName} | {k.Current.Name}");
