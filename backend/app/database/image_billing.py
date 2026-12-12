import os
import re
import secrets
from pathlib import Path
from contextlib import contextmanager

from app.database.db import get_db_connection


# =====================================
# CONFIGURATION
# =====================================

DB_PATH = Path(__file__).resolve().parents[2] / "nexora.db"

IMAGE_PRICE = 2
FREE_IMAGES = 1

DEFAULT_ADMIN_EMAIL = "marusahil8141@gmail.com"


def get_admin_emails():
    configured = os.getenv("NEXORA_ADMIN_EMAILS", DEFAULT_ADMIN_EMAIL)

    return {
        email.strip().lower()
        for email in configured.split(",")
        if email.strip()
    }


def is_admin_email(email):
    if not email:
        return False

    return email.strip().lower() in get_admin_emails()


# =====================================
# DATABASE CONNECTION
# =====================================

def get_connection():
    # Billing and the rest of the application must share the same database.
    return get_db_connection()


@contextmanager
def database_transaction():
    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# =====================================
# INITIALIZE BILLING DATABASE
# =====================================

def init_image_billing_db():
    if os.getenv("DATABASE_URL", "").strip():
        conn = get_connection()
        try:
            for table in ("image_billing_accounts", "image_payment_requests", "image_generation_reservations"):
                row = conn.execute("SELECT to_regclass(?) AS table_name", (f"public.{table}",)).fetchone()
                if not row or not row["table_name"]:
                    raise RuntimeError(f"Required PostgreSQL table is missing: {table}")
            return
        finally:
            conn.close()

    conn = get_connection()

    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS image_billing_accounts (
                user_id INTEGER PRIMARY KEY,
                free_used INTEGER NOT NULL DEFAULT 0,
                free_reserved INTEGER NOT NULL DEFAULT 0,
                paid_credits INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS image_payment_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                utr TEXT NOT NULL UNIQUE COLLATE NOCASE,
                amount INTEGER NOT NULL DEFAULT 2,
                status TEXT NOT NULL DEFAULT 'pending',
                admin_email TEXT,
                admin_note TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                reviewed_at TIMESTAMP,
                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE,
                CHECK (amount = 2),
                CHECK (
                    status IN ('pending', 'approved', 'rejected')
                )
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS image_generation_reservations (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                credit_type TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'reserved',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP,
                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE,
                CHECK (credit_type IN ('free', 'paid')),
                CHECK (
                    status IN ('reserved', 'completed', 'released')
                )
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_image_payments_user
            ON image_payment_requests(user_id, created_at)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_image_payments_status
            ON image_payment_requests(status, created_at)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_image_reservations_user
            ON image_generation_reservations(user_id, status)
        """)

        conn.commit()

        print("NEXORA Image Billing Database Ready!")

    finally:
        conn.close()


# =====================================
# ACCOUNT HELPERS
# =====================================

def ensure_billing_account(conn, user_id):
    if not user_id:
        raise ValueError("Valid user ID is required.")

    user = conn.execute("""
        SELECT id
        FROM users
        WHERE id = ? AND is_active = 1
    """, (user_id,)).fetchone()

    if not user:
        raise ValueError("Active user not found.")

    conn.execute("""
        INSERT OR IGNORE INTO image_billing_accounts (user_id)
        VALUES (?)
    """, (user_id,))


# =====================================
# USER BILLING STATUS
# =====================================

def get_image_billing_status(user_id):
    with database_transaction() as conn:
        ensure_billing_account(conn, user_id)

        account = conn.execute("""
            SELECT free_used, free_reserved, paid_credits
            FROM image_billing_accounts
            WHERE user_id = ?
        """, (user_id,)).fetchone()

        pending = conn.execute("""
            SELECT COUNT(*) AS total
            FROM image_payment_requests
            WHERE user_id = ? AND status = 'pending'
        """, (user_id,)).fetchone()

        free_available = (
            account["free_used"] == 0
            and account["free_reserved"] == 0
        )

        return {
            "free_images_total": FREE_IMAGES,
            "free_image_used": bool(account["free_used"]),
            "free_image_available": free_available,
            "paid_credits": account["paid_credits"],
            "image_price": IMAGE_PRICE,
            "currency": "INR",
            "pending_payments": pending["total"],
            "can_generate": (
                free_available or account["paid_credits"] > 0
            )
        }


# =====================================
# PAYMENT SUBMISSION
# =====================================

def submit_image_payment(user_id, utr):
    if not user_id:
        raise ValueError("Authentication required.")

    if not isinstance(utr, str):
        raise ValueError("Invalid UTR number.")

    utr = utr.strip().upper()

    if not re.fullmatch(r"[A-Z0-9]{6,32}", utr):
        raise ValueError("Enter a valid UTR number.")

    with database_transaction() as conn:
        ensure_billing_account(conn, user_id)

        existing = conn.execute("""
            SELECT id
            FROM image_payment_requests
            WHERE utr = ?
        """, (utr,)).fetchone()

        if existing:
            raise ValueError(
                "This UTR number has already been submitted."
            )

        cursor = conn.execute("""
            INSERT INTO image_payment_requests (
                user_id,
                utr,
                amount,
                status
            )
            VALUES (?, ?, ?, 'pending')
        """, (user_id, utr, IMAGE_PRICE))

        return {
            "success": True,
            "payment_id": cursor.lastrowid,
            "amount": IMAGE_PRICE,
            "currency": "INR",
            "status": "pending",
            "message": "Payment submitted for admin verification."
        }


# =====================================
# USER PAYMENT HISTORY
# =====================================

def get_user_image_payments(user_id, limit=50):
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT
                id,
                utr,
                amount,
                status,
                admin_note,
                created_at,
                reviewed_at
            FROM image_payment_requests
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
        """, (user_id, max(1, min(limit, 100)))).fetchall()

        return [dict(row) for row in rows]


# =====================================
# ADMIN: LIST PAYMENT REQUESTS
# =====================================

def get_pending_image_payments(limit=100):
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT
                p.id,
                p.user_id,
                u.name AS user_name,
                u.email AS user_email,
                p.utr,
                p.amount,
                p.status,
                p.created_at
            FROM image_payment_requests p
            JOIN users u ON u.id = p.user_id
            WHERE p.status = 'pending'
            ORDER BY p.id ASC
            LIMIT ?
        """, (max(1, min(limit, 200)),)).fetchall()

        return [dict(row) for row in rows]


# =====================================
# ADMIN: APPROVE PAYMENT
# =====================================

def approve_image_payment(payment_id, admin_email):
    if not is_admin_email(admin_email):
        raise PermissionError("Admin access required.")

    with database_transaction() as conn:
        payment = conn.execute("""
            SELECT id, user_id, status, amount
            FROM image_payment_requests
            WHERE id = ?
        """, (payment_id,)).fetchone()

        if not payment:
            raise ValueError("Payment request not found.")

        if payment["status"] != "pending":
            raise ValueError("Payment is already reviewed.")

        if payment["amount"] != IMAGE_PRICE:
            raise ValueError("Invalid payment amount.")

        ensure_billing_account(conn, payment["user_id"])

        updated = conn.execute("""
            UPDATE image_payment_requests
            SET
                status = 'approved',
                admin_email = ?,
                reviewed_at = CURRENT_TIMESTAMP
            WHERE id = ? AND status = 'pending'
        """, (admin_email.strip().lower(), payment_id))

        if updated.rowcount != 1:
            raise ValueError("Payment could not be approved.")

        conn.execute("""
            UPDATE image_billing_accounts
            SET
                paid_credits = paid_credits + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
        """, (payment["user_id"],))

        return {
            "success": True,
            "payment_id": payment_id,
            "user_id": payment["user_id"],
            "credits_added": 1,
            "message": "Payment approved. One image credit added."
        }


# =====================================
# ADMIN: REJECT PAYMENT
# =====================================

def reject_image_payment(payment_id, admin_email, note=None):
    if not is_admin_email(admin_email):
        raise PermissionError("Admin access required.")

    if note:
        note = str(note).strip()[:500]

    with database_transaction() as conn:
        payment = conn.execute("""
            SELECT id, status
            FROM image_payment_requests
            WHERE id = ?
        """, (payment_id,)).fetchone()

        if not payment:
            raise ValueError("Payment request not found.")

        if payment["status"] != "pending":
            raise ValueError("Payment is already reviewed.")

        updated = conn.execute("""
            UPDATE image_payment_requests
            SET
                status = 'rejected',
                admin_email = ?,
                admin_note = ?,
                reviewed_at = CURRENT_TIMESTAMP
            WHERE id = ? AND status = 'pending'
        """, (
            admin_email.strip().lower(),
            note,
            payment_id
        ))

        if updated.rowcount != 1:
            raise ValueError("Payment could not be rejected.")

        return {
            "success": True,
            "payment_id": payment_id,
            "message": "Payment request rejected."
        }


# =====================================
# RESERVE IMAGE CREDIT
# =====================================

def reserve_image_credit(user_id):
    """
    Reserve one image entitlement before generation.

    The reservation is finalized only after successful
    image generation. Failed generation releases it.
    """

    with database_transaction() as conn:
        ensure_billing_account(conn, user_id)

        account = conn.execute("""
            SELECT free_used, free_reserved, paid_credits
            FROM image_billing_accounts
            WHERE user_id = ?
        """, (user_id,)).fetchone()

        if (
            account["free_used"] == 0
            and account["free_reserved"] == 0
        ):
            credit_type = "free"

            conn.execute("""
                UPDATE image_billing_accounts
                SET
                    free_reserved = 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ?
                  AND free_used = 0
                  AND free_reserved = 0
            """, (user_id,))

        elif account["paid_credits"] > 0:
            credit_type = "paid"

            updated = conn.execute("""
                UPDATE image_billing_accounts
                SET
                    paid_credits = paid_credits - 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ?
                  AND paid_credits > 0
            """, (user_id,))

            if updated.rowcount != 1:
                raise ValueError("No image credits available.")

        else:
            raise ValueError(
                "No image credits available. Please purchase one."
            )

        reservation_id = secrets.token_urlsafe(24)

        conn.execute("""
            INSERT INTO image_generation_reservations (
                id,
                user_id,
                credit_type,
                status
            )
            VALUES (?, ?, ?, 'reserved')
        """, (
            reservation_id,
            user_id,
            credit_type
        ))

        return {
            "reservation_id": reservation_id,
            "credit_type": credit_type
        }


# =====================================
# COMPLETE IMAGE GENERATION
# =====================================

def complete_image_reservation(reservation_id, user_id):
    with database_transaction() as conn:
        reservation = conn.execute("""
            SELECT id, credit_type, status
            FROM image_generation_reservations
            WHERE id = ? AND user_id = ?
        """, (reservation_id, user_id)).fetchone()

        if not reservation:
            raise ValueError("Reservation not found.")

        if reservation["status"] != "reserved":
            raise ValueError("Reservation already processed.")

        if reservation["credit_type"] == "free":
            updated = conn.execute("""
                UPDATE image_billing_accounts
                SET
                    free_used = 1,
                    free_reserved = 0,
                    updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ?
                  AND free_reserved = 1
                  AND free_used = 0
            """, (user_id,))

            if updated.rowcount != 1:
                raise ValueError("Free image reservation invalid.")

        conn.execute("""
            UPDATE image_generation_reservations
            SET
                status = 'completed',
                completed_at = CURRENT_TIMESTAMP
            WHERE id = ? AND user_id = ? AND status = 'reserved'
        """, (reservation_id, user_id))

        return True


# =====================================
# RELEASE FAILED GENERATION
# =====================================

def release_image_reservation(reservation_id, user_id):
    with database_transaction() as conn:
        reservation = conn.execute("""
            SELECT id, credit_type, status
            FROM image_generation_reservations
            WHERE id = ? AND user_id = ?
        """, (reservation_id, user_id)).fetchone()

        if not reservation:
            return False

        if reservation["status"] != "reserved":
            return False

        if reservation["credit_type"] == "free":
            conn.execute("""
                UPDATE image_billing_accounts
                SET
                    free_reserved = 0,
                    updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ?
                  AND free_reserved = 1
            """, (user_id,))

        elif reservation["credit_type"] == "paid":
            conn.execute("""
                UPDATE image_billing_accounts
                SET
                    paid_credits = paid_credits + 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ?
            """, (user_id,))

        conn.execute("""
            UPDATE image_generation_reservations
            SET status = 'released'
            WHERE id = ? AND user_id = ? AND status = 'reserved'
        """, (reservation_id, user_id))

        return True