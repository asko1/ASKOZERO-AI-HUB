//! ASKO PROTECTOR backend primitives.
//!
//! These checks enforce filesystem boundaries independently of frontend
//! confirmations. They do not monitor hardware or override user intent; they
//! reject only paths that cannot safely be used for the requested operation.
use std::path::{Path, PathBuf};

pub(crate) fn canonical_file_inside_roots(
    raw_path: &str,
    roots: &[PathBuf],
    operation: &str,
) -> Result<PathBuf, String> {
    let candidate = PathBuf::from(raw_path.trim());
    let canonical = candidate.canonicalize().map_err(|error| {
        format!("Не удалось найти файл для операции «{operation}»: {error}")
    })?;
    if !canonical.is_file() || !roots.iter().any(|root| canonical.starts_with(root)) {
        return Err(format!(
            "ASKO PROTECTOR остановил операцию «{operation}»: файл находится вне разрешённых каталогов ASKOZERO."
        ));
    }
    Ok(canonical)
}

pub(crate) fn existing_directory_without_symlink(
    raw_path: &Path,
    description: &str,
) -> Result<Option<PathBuf>, String> {
    match std::fs::symlink_metadata(raw_path) {
        Ok(metadata) if metadata.file_type().is_symlink() => Err(format!(
            "ASKO PROTECTOR остановил операцию: папка {description} является символической ссылкой."
        )),
        Ok(metadata) if !metadata.is_dir() => Err(format!(
            "ASKO PROTECTOR остановил операцию: путь {description} не является папкой."
        )),
        Ok(_) => raw_path.canonicalize().map(Some).map_err(|error| {
            format!("Не удалось проверить папку {description}: {error}")
        }),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(None),
        Err(error) => Err(format!("Не удалось проверить папку {description}: {error}")),
    }
}

pub(crate) fn validate_cache_directory(workspace: &Path) -> Result<PathBuf, String> {
    let workspace = workspace.canonicalize().map_err(|error| {
        format!("ASKO PROTECTOR не смог проверить корень Workspace: {error}")
    })?;
    let cache = workspace.join("Cache");
    match std::fs::symlink_metadata(&cache) {
        Ok(metadata) if metadata.file_type().is_symlink() => Err(
            "ASKO PROTECTOR остановил очистку: папка Cache является символической ссылкой.".into(),
        ),
        Ok(metadata) if !metadata.is_dir() => Err(
            "ASKO PROTECTOR остановил очистку: Cache существует, но не является каталогом.".into(),
        ),
        Ok(_) => Ok(cache),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(cache),
        Err(error) => Err(format!("Не удалось проверить Cache: {error}")),
    }
}

#[cfg(test)]
mod tests {
    use super::{canonical_file_inside_roots, existing_directory_without_symlink};
    #[cfg(unix)]
    use super::validate_cache_directory;
    use std::{fs, path::PathBuf};
    use uuid::Uuid;

    fn temp_root(label: &str) -> PathBuf {
        std::env::temp_dir().join(format!("asko-protector-{label}-{}", Uuid::new_v4().simple()))
    }

    #[test]
    fn allows_files_inside_configured_media_root() {
        let root = temp_root("allowed");
        fs::create_dir_all(&root).unwrap();
        let file = root.join("result.png");
        fs::write(&file, b"image").unwrap();
        let canonical_root = root.canonicalize().unwrap();
        let result = canonical_file_inside_roots(file.to_str().unwrap(), &[canonical_root], "delete").unwrap();
        assert_eq!(result, file.canonicalize().unwrap());
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn blocks_files_outside_configured_media_roots() {
        let allowed = temp_root("allowed-root");
        let outside = temp_root("outside");
        fs::create_dir_all(&allowed).unwrap();
        fs::create_dir_all(&outside).unwrap();
        let file = outside.join("keep.txt");
        fs::write(&file, b"keep").unwrap();
        let roots = vec![allowed.canonicalize().unwrap()];
        let error = canonical_file_inside_roots(file.to_str().unwrap(), &roots, "delete").unwrap_err();
        assert!(error.contains("ASKO PROTECTOR"));
        assert!(file.exists());
        fs::remove_dir_all(allowed).unwrap();
        fs::remove_dir_all(outside).unwrap();
    }


    #[test]
    fn accepts_missing_optional_journal_directory_without_creating_it() {
        let root = temp_root("missing-journal");
        fs::create_dir_all(&root).unwrap();
        let journal = root.join("logs");
        assert_eq!(existing_directory_without_symlink(&journal, "journal").unwrap(), None);
        assert!(!journal.exists());
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn rejects_a_file_where_a_journal_directory_is_expected() {
        let root = temp_root("journal-file");
        fs::create_dir_all(&root).unwrap();
        let journal = root.join("logs");
        fs::write(&journal, b"keep").unwrap();
        let error = existing_directory_without_symlink(&journal, "journal").unwrap_err();
        assert!(error.contains("ASKO PROTECTOR"));
        assert!(journal.is_file());
        fs::remove_dir_all(root).unwrap();
    }

    #[cfg(unix)]
    #[test]
    fn rejects_symbolic_linked_journal_directory() {
        let root = temp_root("journal-link");
        let outside = temp_root("journal-outside");
        fs::create_dir_all(&root).unwrap();
        fs::create_dir_all(&outside).unwrap();
        std::os::unix::fs::symlink(&outside, root.join("logs")).unwrap();
        let error = existing_directory_without_symlink(&root.join("logs"), "journal").unwrap_err();
        assert!(error.contains("ASKO PROTECTOR"));
        assert!(outside.exists());
        fs::remove_file(root.join("logs")).unwrap();
        fs::remove_dir_all(root).unwrap();
        fs::remove_dir_all(outside).unwrap();
    }

    #[test]
    fn blocks_cache_symlink_instead_of_following_it() {
        let workspace = temp_root("cache-link");
        fs::create_dir_all(&workspace).unwrap();
        #[cfg(unix)] {
            let outside = temp_root("outside-cache");
            fs::create_dir_all(&outside).unwrap();
            std::os::unix::fs::symlink(&outside, workspace.join("Cache")).unwrap();
            assert!(validate_cache_directory(&workspace).unwrap_err().contains("ASKO PROTECTOR"));
            fs::remove_dir_all(workspace).unwrap();
            fs::remove_dir_all(outside).unwrap();
        }
        #[cfg(windows)] {
            fs::remove_dir_all(workspace).unwrap();
        }
    }
}
