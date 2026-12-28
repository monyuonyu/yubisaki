//! 指先の部品。画面のほかの部分（通信・窓）には関わらない。yubisaki（単体）と tsh（遠隔）の両方から使う
pub mod re; pub mod safety; pub mod tree; pub mod keys; pub mod watch; pub mod png; #[cfg(windows)] pub mod com; #[cfg(windows)] pub mod win; #[cfg(windows)] pub mod shot; #[cfg(windows)] pub mod uia;
