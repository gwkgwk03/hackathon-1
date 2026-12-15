"""Security helpers: CSRF protection, RBAC decorators, and safe image uploads."""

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
        session_token = session.get("_csrf_token", "")
        submitted_token = (
            request.form.get("csrf_token")
            or request.headers.get("X-CSRF-Token")
            or ""
        )
        if not session_token or not submitted_token or not hmac.compare_digest(
            session_token, submitted_token
        ):
            abort(400, description="Invalid or missing security (CSRF) token.")


def login_required(view):
    """Ensure the user is authenticated before accessing a protected route."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def roles_required(*allowed_roles: str):
    """Ensure the authenticated user holds one of the specified roles."""

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("auth.login", next=request.path))
            if g.user["role"] not in allowed_roles:
                abort(403, description="You do not have permission to access this resource.")
            return view(*args, **kwargs)

        return wrapped

    return decorator


def _detect_image_extension(header: bytes) -> str | None:
    """Verify image type by magic bytes rather than trusting user-supplied headers."""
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
    """Validate and safely store an uploaded image; returns (filename, error_message)."""
    if not file_storage or not file_storage.filename:
        return None, None

    raw_name = file_storage.filename.strip()
    if "." not in raw_name:
        return None, "Uploaded file must have a valid image extension (.png, .jpg, .jpeg, .gif, .webp)."

    ext = raw_name.rsplit(".", 1)[1].lower()
    allowed = current_app.config["ALLOWED_IMAGE_EXTENSIONS"]
    if ext not in allowed:
        return None, "Unsupported image type. Please upload PNG, JPG, JPEG, GIF, or WEBP."

    data = file_storage.read(current_app.config["MAX_CONTENT_LENGTH"] + 1)
    if len(data) == 0:
        return None, "Uploaded image file is empty."
    if len(data) > current_app.config["MAX_CONTENT_LENGTH"]:
        return None, "Image file exceeds the 2 MB size limit."

    detected_ext = _detect_image_extension(data[:16])
    if detected_ext is None:
        return None, "File content does not match a supported image format."

    safe_filename = f"{uuid.uuid4().hex}.{detected_ext}"
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    target_path = (upload_dir / safe_filename).resolve()

    # Defense-in-depth against path traversal
    if upload_dir.resolve() not in target_path.parents:
        return None, "Invalid upload path."

    target_path.write_bytes(data)
    return safe_filename, None
