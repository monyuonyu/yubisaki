//! 指先の部品。画面のほかの部分（通信・窓）には関わらない。yubisaki（単体）と tsh（遠隔）の両方から使う
#![allow(clashing_extern_declarations)]      // Windows の同じ関数を、使う所ごとに書いている（番号と場所の型の違いだけ。どちらも 8 バイト）
pub mod re; pub mod safety; pub mod tree; pub mod keys; pub mod watch; pub mod png; pub mod json; pub mod progress; #[cfg(windows)] pub mod com; #[cfg(windows)] pub mod win; #[cfg(windows)] pub mod shot; #[cfg(windows)] pub mod beacon; #[cfg(windows)] pub mod launch; #[cfg(windows)] pub mod session; #[cfg(windows)] pub mod ui; #[cfg(windows)] pub mod ask; #[cfg(windows)] pub mod uia;
