from __future__ import annotations

import io
import re
import stat
import zipfile
from pathlib import Path

from ..config import ROOT_DIR
from ..security.sandbox import validate_safe_path

# Configurable limits
MAX_ARCHIVE_BYTES = 10 * 1024 * 1024      # 10 MB
MAX_EXTRACTED_BYTES = 50 * 1024 * 1024    # 50 MB
MAX_FILE_COUNT = 250

ALLOWED_EXTENSIONS = {
    ".py", ".yaml", ".yml", ".json", ".md", ".txt", ".toml", ".ini", ".cfg", ".csv",
    ".html", ".css", ".js", ".xml", ".sql", ".rst", ".sh", ".bat", ".cmd", ".ps1",
    ".example", ".task", ".gitkeep", ".gitignore"
}

DISALLOWED_BINARY_EXTENSIONS = {
    ".exe", ".dll", ".so", ".dylib", ".bin", ".msi", ".com", ".class", ".pyc", ".o", ".a"
}

class ZipValidationError(Exception):
    """Raised when an uploaded zip violates safety policies or resource limits."""
    pass

def sanitize_project_name(name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]", "-", name).strip("-").lower()
    return slug[:32] or "project"

def get_imported_projects_dir() -> Path:
    d = ROOT_DIR / "projects" / "imported"
    d.mkdir(parents=True, exist_ok=True)
    return d

def validate_and_extract_zip(
    zip_bytes: bytes,
    project_name: str | None = None
) -> dict:
    if len(zip_bytes) > MAX_ARCHIVE_BYTES:
        raise ZipValidationError(
            f"Archive size ({len(zip_bytes)} bytes) exceeds the maximum allowed limit ({MAX_ARCHIVE_BYTES} bytes)."
        )

    try:
        archive = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile as e:
        raise ZipValidationError(f"Invalid or corrupted ZIP archive: {e}") from e

    infolist = archive.infolist()
    if not infolist:
        raise ZipValidationError("ZIP archive is empty.")

    total_extracted_size = 0
    file_count = 0
    validated_entries: list[tuple[zipfile.ZipInfo, str]] = []

    for entry in infolist:
        # Decode filename handling UTF-8 flag or CP437 fallback
        filename = entry.filename
        if not (entry.flag_bits & 0x800):
            try:
                filename = filename.encode('cp437').decode('utf-8')
            except Exception:
                pass

        raw_name = filename.replace(chr(92), '/').strip()
        if raw_name.startswith('/') or raw_name.startswith(chr(92)):
            raise ZipValidationError(f'Archive entry contains absolute path: {entry.filename}')
        if re.match(r'^[a-zA-Z]:', raw_name):
            raise ZipValidationError(f'Archive entry contains absolute drive path: {entry.filename}')

        norm_name = raw_name
        while norm_name.startswith('./'):
            norm_name = norm_name[2:]

        if not norm_name:
            continue

        # 1. Reject parent directory traversal
        parts = norm_name.split('/')
        if '..' in parts:
            raise ZipValidationError(f'Archive entry contains path traversal sequence: {entry.filename}')

        # 3. Reject null bytes
        if "\0" in entry.filename:
            raise ZipValidationError(f"Archive entry contains null byte in filename: {entry.filename}")

        # 4. Check for symlinks
        mode = entry.external_attr >> 16
        if stat.S_ISLNK(mode):
            raise ZipValidationError(f"Archive entry is an unsafe symbolic link: {entry.filename}")

        # Skip directory entries
        if entry.is_dir() or norm_name.endswith("/"):
            continue

        # Skip macOS resource forks and metadata
        if norm_name.startswith("__MACOSX/") or Path(norm_name).name.startswith("._"):
            continue

        # Skip hidden metadata files (e.g. .DS_Store), while keeping useful config like .gitignore
        base_name = Path(norm_name).name
        if base_name in (".DS_Store", "Thumbs.db"):
            continue

        ext = Path(norm_name).suffix.lower()
        if ext in DISALLOWED_BINARY_EXTENSIONS:
            raise ZipValidationError(
                f"Archive entry '{entry.filename}' contains disallowed/forbidden compiled binary: {ext}. "
                "Executable binaries are prohibited in isolated verification workspaces."
            )

        file_count += 1
        if file_count > MAX_FILE_COUNT:
            raise ZipValidationError(
                f"Archive exceeds maximum file count limit ({MAX_FILE_COUNT} files). "
                f"Received at least {file_count} files."
            )

        total_extracted_size += entry.file_size
        if total_extracted_size > MAX_EXTRACTED_BYTES:
            raise ZipValidationError(
                f"Archive extracted size ({total_extracted_size} bytes) exceeds limit ({MAX_EXTRACTED_BYTES} bytes)."
            )

        validated_entries.append((entry, norm_name))

    # Check if archive has at least one source, test, or documentation file
    has_python_or_contract = any(
        n.endswith((".py", ".yaml", ".yml", ".json", ".md", ".txt", ".toml"))
        for _, n in validated_entries
    )
    if not has_python_or_contract:
        raise ZipValidationError(
            "Archive contains no supported Python source (.py) or specification (.yaml) files. "
            "PROVENANCE requires Python candidate code or behavioral contracts."
        )

    # Generate isolated project ID
    import uuid
    slug = sanitize_project_name(project_name or "uploaded-project")
    project_id = f"custom-{slug}-{uuid.uuid4().hex[:6]}"

    imported_dir = get_imported_projects_dir()
    target_dir = imported_dir / project_id
    if target_dir.exists():
        raise ZipValidationError(f"Project workspace '{project_id}' already exists.")

    target_dir.mkdir(parents=True, exist_ok=True)

    extracted_files: list[str] = []
    has_contract = False
    default_file = None
    discovered_tests: list[str] = []

    try:
        for entry, norm_name in validated_entries:
            dest_file = validate_safe_path(norm_name, target_dir)
            dest_file.parent.mkdir(parents=True, exist_ok=True)

            with archive.open(entry) as src, open(dest_file, "wb") as dst:
                content = src.read()
                dst.write(content)

            rel_path = str(dest_file.relative_to(target_dir)).replace("\\", "/")
            extracted_files.append(rel_path)

            if rel_path.endswith("provenance.yaml") or rel_path.endswith("contract.yaml"):
                has_contract = True
            if (rel_path.startswith("tests/") or Path(rel_path).name.startswith("test_")) and rel_path.endswith(".py"):
                discovered_tests.append(rel_path)
            if rel_path.endswith(".py") and not default_file and not rel_path.startswith("tests/"):
                default_file = rel_path

        extracted_files.sort()
        discovered_tests.sort()

        # If no provenance.yaml exists, create an explicit starter draft specification
        if not has_contract:
            starter_spec = (
                f"# Behavioral Contract Specification for {project_name or 'Uploaded Project'}\n"
                f"version: '1.0'\n"
                f"service: '{project_id}'\n"
                f"invariants:\n"
                f"  - id: input_validation_invariant\n"
                f"    description: State transitions must satisfy boundary preconditions\n"
                f"    formula: 'forall s: s.valid == True'\n"
            )
            spec_file = target_dir / "provenance.yaml"
            spec_file.write_text(starter_spec, encoding="utf-8")
            extracted_files.append("provenance.yaml")
            extracted_files.sort()
            has_contract = True

        return {
            "project_id": project_id,
            "name": (project_name or "Uploaded Project").strip(),
            "description": f"User-imported project containing {len(extracted_files)} files ({len(discovered_tests)} tests detected).",
            "file_count": len(extracted_files),
            "total_size": total_extracted_size,
            "files": extracted_files,
            "tests": discovered_tests,
            "default_file": default_file or (discovered_tests[0] if discovered_tests else extracted_files[0]),
            "has_contract": has_contract,
            "type": "imported",
            "verification_supported": True,
            "support_notice": (
                f"Project imported into isolated workspace. Discovered {len(discovered_tests)} test file(s). "
                "T1 Conventional Testing is ready for execution."
                if discovered_tests else
                "Project imported. No test files detected (e.g. tests/test_*.py). T1 requires test suite."
            ),
        }

    except Exception as e:
        if target_dir.exists():
            import shutil
            shutil.rmtree(target_dir, ignore_errors=True)
        raise ZipValidationError(f"Failed to extract archive safely: {e}") from e
