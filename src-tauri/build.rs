use std::{env, fs, path::PathBuf};

/// Generate the embedded-backend declaration, or keep the two-file launch mode.
fn prepare_backend() -> Result<(), Box<dyn std::error::Error>> {
    const BACKEND_ENV: &str = "SIGNAL_EMBED_BACKEND";
    println!("cargo:rerun-if-env-changed={BACKEND_ENV}");

    let declaration = match env::var_os(BACKEND_ENV) {
        Some(path) => {
            let path = fs::canonicalize(path)?;
            if !path.is_file() {
                return Err("The embedded backend must be a file".into());
            }
            let path = path.to_str().ok_or("The backend path must be valid UTF-8")?;
            println!("cargo:rerun-if-changed={path}");
            format!("const EMBEDDED_BACKEND: Option<&[u8]> = Some(include_bytes!({path:?}));")
        }
        None => "const EMBEDDED_BACKEND: Option<&[u8]> = None;".to_owned(),
    };

    let out = PathBuf::from(env::var_os("OUT_DIR").ok_or("Cargo did not set OUT_DIR")?);
    fs::write(out.join("embedded_backend.rs"), declaration)?;
    Ok(())
}

/// Generate application resources and configure the optional embedded backend.
fn main() {
    prepare_backend().expect("Could not prepare Signal backend");
    tauri_build::build();
}
