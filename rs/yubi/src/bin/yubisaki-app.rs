//! 常駐アプリの入口。黒い窓を出さない
#![windows_subsystem = "windows"]
#[cfg(windows)] fn main() { let v: Vec<String> = std::env::args().collect(); let s = |k: &str| v.iter().position(|a| a == k).and_then(|i| v.get(i + 1)).cloned().unwrap_or_default(); let on = |k: &str| v.iter().any(|a| a == k); yubi::app::main(yubi::app::Args { ask: s("--ask"), exit: on("--exit-when-done"), transcript: s("--transcript"), model: s("--model"), effort: s("--effort"), demo: on("--demo") }) }
#[cfg(not(windows))] fn main() {}
