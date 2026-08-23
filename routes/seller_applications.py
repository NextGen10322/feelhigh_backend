from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db import get_db
import models
import schemas

router = APIRouter(prefix="/seller-applications", tags=["Seller Applications"])


# ---------- PUBLIC: SUBMIT APPLICATION (Home page modal) ----------

@router.post("/", response_model=schemas.SellerApplicationOut)
def submit_application(payload: schemas.SellerApplicationCreate, db: Session = Depends(get_db)):
    application = models.SellerApplication(
        company_name=payload.company_name,
        email=payload.email,
        phone=payload.phone,
        product_details=payload.product_details,
    )
    db.add(application)
    db.commit()
    db.refresh(application)
    return application


# ---------- ADMIN: LIST ALL APPLICATIONS ----------

@router.get("/")
def list_applications(db: Session = Depends(get_db)):
    return db.query(models.SellerApplication).order_by(models.SellerApplication.created_at.desc()).all()


# ---------- ADMIN: UPDATE STATUS ----------

@router.put("/{application_id}/status")
def update_status(application_id: int, status: str, db: Session = Depends(get_db)):
    app_obj = db.query(models.SellerApplication).filter(models.SellerApplication.id == application_id).first()
    if not app_obj:
        raise HTTPException(status_code=404, detail="Application not found")

    valid_statuses = ["new", "contacted", "closed"]
    if status not in valid_statuses:
        raise HTTPException(status_code=400, detail="Invalid status")

    app_obj.status = status
    db.commit()
    return {"message": "Status updated", "status": app_obj.status}