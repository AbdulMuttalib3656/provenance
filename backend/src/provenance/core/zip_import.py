from __future__ import annotations
import io
import os
import re
import stat
import zipfile
from pathlib import Path
from ..config import ROOT_DIR
from ..security.sandbox import validate_safe_path

# Configurable limits
MAX_ARCHIVE_BYTES = 10 * 1024 * 1024      # 10 MB
MAX_EXTRACTED_BYTES = 50 * 1024 * 1024    # 50 MB
MAX_FILE_COUNT = 150

ALLOWED_EXTENSIONS = {
    ".py", ".yaml", ".yml", ".json", ".md", ".txt", ".toml", ".ini", ".cfg", ".csv"
}

DISALLOWED_EXTENSIONS = {
    ".exe", ".dll", ".so", ".dylib", ".bin", ".sh", ".bat", ".cmd", ".ps1", ".vbs", ".jar", ".class", ".pyc"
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
        raise ZipValidationError(f"Invalid or corrupted ZIP archive: {e}")

    infolist = archive.infolist()
    if not infolist:
        raise ZipValidationError("ZIP archive is empty.")

    total_extracted_size = 0
    file_count = 0
    validated_entries: list[zipfile.ZipInfo] = []

    for entry in infolist:
        norm_name = entry.filename.replace("\\", "/")

        # 1. Reject parent directory traversal
        parts = norm_name.split("/")
        if ".." in parts:
            raise ZipValidationError(f"Archive entry contains path traversal sequence: {entry.filename}")

        # 2. Reject absolute paths
        if norm_name.startswith("/") or re.match(r"^[a-zA-Z]:", norm_name):
            raise ZipValidationError(f"Archive entry contains absolute path: {entry.filename}")

        # 3. Reject null bytes
        if "\0" in entry.filename:
            raise ZipValidationError(f"Archive entry contains null byte in filename: {entry.filename}")

        # 4. Check for symlinks
        mode = entry.external_attr >> 16
        if stat.S_ISLNK(mode):
            raise ZipValidationError(f"Archive entry is an unsafe symbolic link: {entry.filename}")

        # If it's a directory, skip file checks
        if entry.is_dir() or norm_name.endswith("/"):
            continue

        file_count += 1
        if file_count > MAX_FILE_COUNT:
            raise ZipValidationError(f"Archive exceeds maximum file count limit ({MAX_FILE_COUNT} files).")

        total_extracted_size += entry.file_size
        if total_extracted_size > MAX_EXTRACTED_BYTES:
            raise ZipValidationError(
                f"Archive extracted size ({total_extracted_size} bytes) exceeds limit ({MAX_EXTRACTED_BYTES} bytes)."
            )

        # 5. Extension policy
        ext = Path(norm_name).suffix.lower()
        if ext in DISALLOWED_EXTENSIONS:
            raise ZipValidationError(f"Archive entry '{entry.filename}' has disallowed executable/binary type: {ext}")

        # Ignore hidden files like .DS_Store
        if any(part.startswith(".") for part in parts):
            continue

        if ext and ext not in ALLOWED_EXTENSIONS:
            # Skip unsupported file extensions rather than failing, unless dangerous
            continue

        validated_entries.append(entry)

    if not validated_entries:
        raise ZipValidationError("Archive contains no valid source files (.py, .yaml, .json, .md).")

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

    try:
        for entry in validated_entries:
            norm_name = entry.filename.replace("\\", "/").lstrip("/")
            dest_file = validate_safe_path(norm_name, target_dir)
            dest_file.parent.mkdir(parents=True, exist_ok=True)

            with archive.open(entry) as src, open(dest_file, "wb") as dst:
                content = src.read()
                dst.write(content)

            rel_path = str(dest_file.relative_to(target_dir)).replace("\\", "/")
            extracted_files.append(rel_path)

            if rel_path.endswith("provenance.yaml") or rel_path.endswith("contract.yaml"):
                has_contract = True
            if rel_path.endswith(".py") and not default_file:
                default_file = rel_path

        extracted_files.sort()

        # If no provenance.yaml exists, create a starter draft specification
        if not has_contract:
            starter_spec = (
                f"# Behavioral Contract Draft for {project_name or 'Uploaded Project'}\n"
                f"version: '1.0'\n"
                f"service: '{project_id}'\n"
                f"invariants:\n"
                f"  # Define discrete state or contract invariants here\n"
                f"  - id: sample_safety_invariant\n"
                f"    description: Sample requirement for inspection\n"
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
            "description": f"User-imported project containing {len(extracted_files)} files.",
            "file_count": len(extracted_files),
            "total_size": total_extracted_size,
            "files": extracted_files,
            "default_file": default_file or (extracted_files[0] if extracted_files else "provenance.yaml"),
            "has_contract": has_contract,
            "type": "imported",
            "verification_supported": False,
            "support_notice": "Import and source inspection are fully active. Automated multi-engine verification pipeline for arbitrary custom ZIP uploads is currently in development.",
        }

    except Exception as e:
        if target_dir.exists():
            import shutil
            shutil.rmtree(target_dir, ignore_errors=True)
        raise ZipValidationError(f"Failed to extract archive safely: {e}")
