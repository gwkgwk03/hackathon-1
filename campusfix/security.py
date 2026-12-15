"""Security helpers: CSRF protection, server-side RBAC decorators, and safe image uploads."""

import hmac
import secrets
import uuid
from functools import wraps
from pathlib import Path

from flask import abort, current_app, flash, g, redirect, request, session, url_for


def generate_csrf_token() -> str:
    """Return or create a session-scoped CSRF token."""
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def validate_csrf() -> None:
    """Reject state-changing requests missing a valid CSRF token."""
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        expected = session.get("_csrf_token", "")
        submitted = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
        if not expected or not submitted or not hmac.compare_digest(expected, submitted):
            abort(400, description="Invalid or missing CSRF security token.")


def login_required(view):
    """Redirect logged-out users to the login page."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in to access CampusFix.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def roles_required(*allowed_roles: str):
    """Enforce server-side role checks on protected endpoints."""

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("login", next=request.path))
            if g.user["role"] not in allowed_roles:
                abort(403, description="You do not have permission to perform this action.")
            return view(*args, **kwargs)

        return wrapped

    return decorator


def _detect_image_extension(header: bytes) -> str | None:
    """Inspect magic bytes so spoofed file extensions are rejected."""
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if header.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if header.startswith(b"GIF87a") or header.startswith(b"GIF89a"):
        return "gif"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "webp"
    return None


def save_uploaded_image(file_storage) -> tuple[str | None, str | None]:
    """Validate and safely store one optional image; returns (safe_filename, error)."""
    if not file_storage or not file_storage.filename:
        return None, None

    raw_name = file_storage.filename.strip()
    if "." not in raw_name:
        return None, "Uploaded file must have a valid image extension (.png, .jpg, .jpeg, .gif, .webp)."

    ext = raw_name.rsplit(".", 1)[1].lower()
    if ext not in current_app.config["ALLOWED_IMAGE_EXTENSIONS"]:
        return None, "Unsupported image type. Allowed: PNG, JPG, JPEG, GIF, WEBP."

    data = file_storage.read(current_app.config["MAX_CONTENT_LENGTH"] + 1)
    if len(data) == 0:
        return None, "Uploaded image file is empty."
    if len(data) > current_app.config["MAX_CONTENT_LENGTH"]:
        return None, "Image file exceeds the 2 MB limit."

    detected_ext = _detect_image_extension(data[:16])
    if detected_ext is None:
        return None, "File content does not match a valid image format."

    safe_filename = f"{uuid.uuid4().hex}.{detected_ext}"
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    target_path = (upload_dir / safe_filename).resolve()

    if upload_dir not in target_path.parents:
        return None, "Invalid upload destination."

    target_path.write_bytes(data)
    return safe_filename, None
