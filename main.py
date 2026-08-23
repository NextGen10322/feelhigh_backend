import os
from dotenv import load_dotenv

# Ensure environment variables are loaded at startup
load_dotenv(".env")
load_dotenv(".env.local", override=True)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from db import engine, Base
import models

from routes import auth, categories, products, admin, sellers, uploads
from routes import orders
from routes import support
from routes import users
from routes import seller_applications
from routes import payments
from routes import reviews
from routes import invoice

app = FastAPI(title="FeelHigh.shop API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)

# Include Routers
app.include_router(auth.router)
app.include_router(categories.router)
app.include_router(products.router)
app.include_router(admin.router)
app.include_router(sellers.router)
app.include_router(uploads.router)
app.include_router(orders.router)
app.include_router(support.router)
app.include_router(users.router)
app.include_router(seller_applications.router)
app.include_router(payments.router)
app.include_router(reviews.router)
app.include_router(invoice.router)


@app.get("/")
def root():
    return {"status": "FeelHigh backend running"}