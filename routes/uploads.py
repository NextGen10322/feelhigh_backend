import os
import cloudinary
import cloudinary.uploader
from fastapi import APIRouter, UploadFile, File, HTTPException
from dotenv import load_dotenv

load_dotenv()

router = APIRouter(prefix="/upload", tags=["Uploads"])

cloudinary.config(
    cloud_name=(os.getenv("CLOUDINARY_CLOUD_NAME") or "").strip(),
    api_key=(os.getenv("CLOUDINARY_API_KEY") or "").strip(),
    api_secret=(os.getenv("CLOUDINARY_API_SECRET") or "").strip(),
)

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


@router.post("/image")
async def upload_image(file: UploadFile = File(...)):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Only jpg, jpeg, png, webp allowed")

    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File too large (max 5MB)")

    try:
        result = cloudinary.uploader.upload(contents, folder="feelhigh")
        return {"url": result["secure_url"]}
    except Exception as e:
        print(f"Cloudinary upload exception: {e}")
        raise HTTPException(status_code=500, detail=f"Cloudinary upload error: {str(e)}")