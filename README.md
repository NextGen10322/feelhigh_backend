# FeelHigh Backend

FastAPI Backend for FeelHigh.shop e-commerce platform.

## Features
- FastAPI REST APIs
- Neon PostgreSQL Database with SQLAlchemy ORM
- Cloudinary Integration for Media Storage
- JWT Authentication (Admin, Sellers, Users)
- PDF Invoice Generation with ReportLab

## Setup & Running
1. Create virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # or venv\Scripts\activate on Windows
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Configure `.env` with:
   - `DATABASE_URL`
   - `ADMIN_EMAIL`
   - `ADMIN_PASSWORD`
   - `CLOUDINARY_CLOUD_NAME`
   - `CLOUDINARY_API_KEY`
   - `CLOUDINARY_API_SECRET`
4. Run dev server:
   ```bash
   uvicorn main:app --reload
   ```
