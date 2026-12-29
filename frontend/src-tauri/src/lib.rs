pub fn endpoint(line: &str) -> Option<&str> {
    let url = line.trim().strip_prefix("READY ")?;
    let (port, secret) = url.strip_prefix("http://127.0.0.1:")?.split_once('/')?;
    if port.parse::<u16>().ok()? == 0 || secret.len() != 64 || !secret.bytes().all(|b| b.is_ascii_hexdigit()) {
        return None;
    }
    Some(url)
}

#[cfg(test)]
mod tests {
    use super::endpoint;
    #[test]
    fn accept_only_local_endpoint() {
        let line = format!("READY http://127.0.0.1:1234/{}", "a".repeat(64));
        assert!(endpoint(&line).is_some());
        assert!(endpoint(&line.replace("127.0.0.1", "example.org")).is_none());
        assert!(endpoint(&(line + "'")).is_none());
    }
}
