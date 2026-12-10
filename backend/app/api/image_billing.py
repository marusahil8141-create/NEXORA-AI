import logging

from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path as ApiPath,
    Query,
)

from pydantic import BaseModel, Field

from app.api.auth import get_current_user

from app.database.image_billing import (
    get_image_billing_status,
    submit_image_payment,
    get_user_image_payments,
    get_pending_image_payments,
    approve_image_payment,
    reject_image_payment,
    is_admin_email,
)


# =====================================
# CONFIGURATION
# =====================================

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/billing",
    tags=["Image Billing"]
)


# =====================================
# REQUEST MODELS
# =====================================

class PaymentSubmission(BaseModel):
    utr: str = Field(
        ...,
        min_length=6,
        max_length=32,
        description="UPI transaction reference number"
    )


class PaymentRejection(BaseModel):
    note: Optional[str] = Field(
        default=None,
        max_length=500
    )


# =====================================
# AUTHENTICATION HELPERS
# =====================================

def get_user_id(user: dict) -> int:
    user_id = user.get("id")

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Invalid user account."
        )

    try:
        return int(user_id)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=401,
            detail="Invalid user account."
        )


def require_admin(user: dict):
    email = user.get("email")

    if not email or not is_admin_email(email):
        raise HTTPException(
            status_code=403,
            detail="Admin access required."
        )

    return email


# =====================================
# USER: BILLING STATUS
# =====================================

@router.get("/status")
def billing_status(
    current_user: dict = Depends(get_current_user)
):
    user_id = get_user_id(current_user)

    try:
        return {
            "success": True,
            **get_image_billing_status(user_id)
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except Exception:
        logger.exception("Billing status error")

        raise HTTPException(
            status_code=500,
            detail="Unable to load billing status."
        )


# =====================================
# USER: SUBMIT PAYMENT
# =====================================

@router.post("/payments")
def create_payment(
    payload: PaymentSubmission,
    current_user: dict = Depends(get_current_user)
):
    user_id = get_user_id(current_user)

    try:
        result = submit_image_payment(
            user_id=user_id,
            utr=payload.utr
        )

        return result

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except Exception:
        logger.exception("Payment submission error")

        raise HTTPException(
            status_code=500,
            detail="Unable to submit payment."
        )


# =====================================
# USER: PAYMENT HISTORY
# =====================================

@router.get("/payments")
def payment_history(
    limit: int = Query(default=50, ge=1, le=100),
    current_user: dict = Depends(get_current_user)
):
    user_id = get_user_id(current_user)

    try:
        payments = get_user_image_payments(
            user_id=user_id,
            limit=limit
        )

        return {
            "success": True,
            "payments": payments
        }

    except Exception:
        logger.exception("Payment history error")

        raise HTTPException(
            status_code=500,
            detail="Unable to load payment history."
        )


# =====================================
# ADMIN: PENDING PAYMENTS
# =====================================

@router.get("/admin/payments")
def admin_pending_payments(
    limit: int = Query(default=100, ge=1, le=200),
    current_user: dict = Depends(get_current_user)
):
    require_admin(current_user)

    try:
        payments = get_pending_image_payments(
            limit=limit
        )

        return {
            "success": True,
            "total": len(payments),
            "payments": payments
        }

    except Exception:
        logger.exception("Admin payment list error")

        raise HTTPException(
            status_code=500,
            detail="Unable to load pending payments."
        )


# =====================================
# ADMIN: APPROVE PAYMENT
# =====================================

@router.post("/admin/payments/{payment_id}/approve")
def admin_approve_payment(
    payment_id: int = ApiPath(..., gt=0),
    current_user: dict = Depends(get_current_user)
):
    admin_email = require_admin(current_user)

    try:
        return approve_image_payment(
            payment_id=payment_id,
            admin_email=admin_email
        )

    except PermissionError:
        raise HTTPException(
            status_code=403,
            detail="Admin access required."
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except Exception:
        logger.exception("Payment approval error")

        raise HTTPException(
            status_code=500,
            detail="Unable to approve payment."
        )


# =====================================
# ADMIN: REJECT PAYMENT
# =====================================

@router.post("/admin/payments/{payment_id}/reject")
def admin_reject_payment(
    payload: PaymentRejection,
    payment_id: int = ApiPath(..., gt=0),
    current_user: dict = Depends(get_current_user)
):
    admin_email = require_admin(current_user)

    try:
        return reject_image_payment(
            payment_id=payment_id,
            admin_email=admin_email,
            note=payload.note
        )

    except PermissionError:
        raise HTTPException(
            status_code=403,
            detail="Admin access required."
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except Exception:
        logger.exception("Payment rejection error")

        raise HTTPException(
            status_code=500,
            detail="Unable to reject payment."
        )