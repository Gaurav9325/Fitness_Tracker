"""
Cloudinary service with local-storage fallback for development.
If CLOUDINARY_CLOUD_NAME is not set, images are saved to /uploads/ locally.
"""
import os
import io
import uuid
from config import settings

# Only configure cloudinary if credentials are present
_cloudinary_ready = bool(settings.CLOUDINARY_CLOUD_NAME and settings.CLOUDINARY_API_KEY and settings.CLOUDINARY_API_SECRET)

if _cloudinary_ready:
    import cloudinary
    import cloudinary.uploader
    cloudinary.config(
        cloud_name=settings.CLOUDINARY_CLOUD_NAME,
        api_key=settings.CLOUDINARY_API_KEY,
        api_secret=settings.CLOUDINARY_API_SECRET,
        secure=True
    )

# Local upload directory (used when Cloudinary is not configured)
LOCAL_UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "uploads")
os.makedirs(LOCAL_UPLOAD_DIR, exist_ok=True)


async def upload_image(file_bytes: bytes, folder: str = "fitpro", public_id: str = None) -> str:
    if _cloudinary_ready:
        import cloudinary.uploader
        result = cloudinary.uploader.upload(
            io.BytesIO(file_bytes),
            folder=folder,
            public_id=public_id,
            overwrite=True,
            resource_type="image",
            transformation=[{"width": 1200, "height": 1200, "crop": "limit", "quality": "auto", "fetch_format": "auto"}]
        )
        return result["secure_url"]
    else:
        return _save_local(file_bytes, public_id or str(uuid.uuid4()))


async def upload_avatar(file_bytes: bytes, user_id: int) -> str:
    if _cloudinary_ready:
        import cloudinary.uploader
        result = cloudinary.uploader.upload(
            io.BytesIO(file_bytes),
            folder="fitpro/avatars",
            public_id=f"user_{user_id}",
            overwrite=True,
            resource_type="image",
            transformation=[{"width": 400, "height": 400, "crop": "fill", "gravity": "face", "quality": "auto"}]
        )
        return result["secure_url"]
    else:
        return _save_local(file_bytes, f"avatar_{user_id}")


async def delete_image(public_id: str):
    if _cloudinary_ready:
        import cloudinary.uploader
        cloudinary.uploader.destroy(public_id)
    # Local files: leave them in place


def _save_local(file_bytes: bytes, name: str) -> str:
    filename = f"{name}.jpg"
    filepath = os.path.join(LOCAL_UPLOAD_DIR, filename)
    with open(filepath, "wb") as f:
        f.write(file_bytes)
    return f"/uploads/{filename}"
