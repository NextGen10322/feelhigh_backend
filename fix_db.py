from sqlalchemy import text
from db import engine

with engine.connect() as conn:
    conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS platform_fee_total FLOAT DEFAULT 0;"))
    conn.commit()

print("Done! Platform fee column added.")
