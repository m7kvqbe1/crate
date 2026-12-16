use std::error::Error;

use objc2::runtime::AnyObject;
use objc2::{MainThreadMarker, msg_send};
use tauri::{UserAttentionType, WebviewWindow};

use crate::terminate;

pub fn without_activating(window: &WebviewWindow) -> Result<(), Box<dyn Error>> {
    MainThreadMarker::new().ok_or("it isn't on the main thread")?;
    let app = terminate::application()?;
    let ns_window = unsafe { window.ns_window()?.cast::<AnyObject>().as_ref() }.ok_or("it has no NSWindow")?;
    unsafe {
        let _: () = msg_send![&*app, unhideWithoutActivation];
        // orderFrontRegardless also restores a minimised window, and unlike deminiaturize: keeps it in front of the active app
        let _: () = msg_send![ns_window, orderFrontRegardless];
    }
    Ok(window.request_user_attention(Some(UserAttentionType::Critical))?)
}
