use std::ffi::c_void;
use tauri::WebviewWindow;

#[link(name = "dwmapi")]
extern "system" {
    /// Set a single Desktop Window Manager attribute with a caller-owned value buffer.
    fn DwmSetWindowAttribute(hwnd: *mut c_void, attr: u32, value: *const u32, size: u32) -> i32;
}

#[link(name = "user32")]
extern "system" {
    /// Read Windows system settings into a caller-owned high-contrast structure.
    fn SystemParametersInfoW(action: u32, size: u32, data: *mut Contrast, flags: u32) -> i32;
}

#[repr(C)]
/// Match the Windows HIGHCONTRASTW structure for the native appearance check.
struct Contrast {
    size: u32,
    flags: u32,
    scheme: *mut u16,
}

// COLORREF uses BGR byte order. Windows 10 ignores unsupported color attributes.
/// Convert a 24-bit RGB theme color into Windows COLORREF byte order.
fn color(rgb: u32) -> u32 {
    rgb.swap_bytes() >> 8
}

/// Apply the selected theme to the native caption while preserving the system high-contrast palette.
pub fn apply(window: &WebviewWindow, theme: &str) {
    let Ok(hwnd) = window.hwnd() else { return };
    let mut hc = Contrast {
        size: std::mem::size_of::<Contrast>() as u32,
        flags: 0,
        scheme: std::ptr::null_mut(),
    };
    // SPI_GETHIGHCONTRAST. Preserve the user's system contrast palette.
    if unsafe { SystemParametersInfoW(0x0042, hc.size, &mut hc, 0) } == 0 || hc.flags & 1 != 0 {
        return;
    }
    let (background, text, border) = match theme {
        "Light" => (0xedf2f7, 0x163044, 0xccdae6),
        "OLED" => (0x000000, 0xe7fff8, 0x24292f),
        _ => (0x0a1019, 0xe0edf9, 0x253447),
    };
    // Native system caption buttons, drag region, system menu and Snap stay intact.
    for (attr, value) in [
        (20, u32::from(theme != "Light")),
        (34, color(border)),
        (35, color(background)),
        (36, color(text)),
    ] {
        // The HWND belongs to this webview and the four-byte value lives through the call.
        unsafe { DwmSetWindowAttribute(hwnd.0 as *mut c_void, attr, &value, 4); }
    }
}
