# Rust without the internet

- Only Rust's own library is here, so there is no crate rand. Make a small generator of your own and begin it with the time: SystemTime::now, duration_since UNIX_EPOCH, as_nanos.
- print! shows its text only after io::stdout().flush(), for which std::io::Write is imported.
- A line read with read_line still has its end on it: trim it before parse, and handle what parse gives with match.
- Read the first error of the compiler and correct that one before the others.
