from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db import get_db
import models
import schemas

router = APIRouter(prefix="/support", tags=["Support"])


# ---------- CREATE TICKET (customer or seller, no login required) ----------

@router.post("/", response_model=schemas.SupportTicketOut)
def create_ticket(payload: schemas.SupportTicketCreate, db: Session = Depends(get_db)):
    ticket = models.SupportTicket(
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        order_code=payload.order_code,
        issue_type=payload.issue_type,
        message=payload.message,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


# ---------- ADMIN: LIST ALL TICKETS ----------

@router.get("/")
def list_tickets(db: Session = Depends(get_db)):
    tickets = db.query(models.SupportTicket).order_by(models.SupportTicket.created_at.desc()).all()
    return tickets


# ---------- ADMIN: UPDATE TICKET STATUS ----------

@router.put("/{ticket_id}/status")
def update_ticket_status(ticket_id: int, status: str, db: Session = Depends(get_db)):
    ticket = db.query(models.SupportTicket).filter(models.SupportTicket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    valid_statuses = [s.value for s in models.TicketStatus]
    if status not in valid_statuses:
        raise HTTPException(status_code=400, detail="Invalid status")

    ticket.status = status
    db.commit()
    return {"message": "Ticket status updated", "status": ticket.status}