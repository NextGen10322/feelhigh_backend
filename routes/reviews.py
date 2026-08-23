from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db import get_db
import models
import schemas

router = APIRouter(prefix="/reviews", tags=["Reviews"])


# ---------- PUBLIC: SUBMIT REVIEW ----------

@router.post("/", response_model=schemas.ProductReviewOut)
def submit_review(payload: schemas.ProductReviewCreate, db: Session = Depends(get_db)):
    product = db.query(models.Product).filter(models.Product.id == payload.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    if payload.rating < 1 or payload.rating > 5:
        raise HTTPException(status_code=400, detail="Rating must be between 1 and 5")

    review = models.ProductReview(
        product_id=payload.product_id,
        reviewer_email=payload.reviewer_email,
        rating=payload.rating,
        comment=payload.comment,
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


# ---------- PUBLIC: GET REVIEWS FOR A PRODUCT ----------

@router.get("/product/{product_id}", response_model=list[schemas.ProductReviewOut])
def get_product_reviews(product_id: int, db: Session = Depends(get_db)):
    return db.query(models.ProductReview).filter(
        models.ProductReview.product_id == product_id
    ).order_by(models.ProductReview.created_at.desc()).all()


# ---------- ADMIN: LIST ALL REVIEWS ----------

@router.get("/")
def list_all_reviews(db: Session = Depends(get_db)):
    reviews = db.query(models.ProductReview).order_by(models.ProductReview.created_at.desc()).all()
    result = []
    for r in reviews:
        result.append({
            "id": r.id,
            "product_name": r.product.name if r.product else None,
            "reviewer_email": r.reviewer_email,
            "rating": r.rating,
            "comment": r.comment,
            "created_at": r.created_at,
        })
    return result


# ---------- ADMIN: DELETE REVIEW ----------

@router.delete("/{review_id}")
def delete_review(review_id: int, db: Session = Depends(get_db)):
    review = db.query(models.ProductReview).filter(models.ProductReview.id == review_id).first()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    db.delete(review)
    db.commit()
    return {"message": "Review deleted"}
