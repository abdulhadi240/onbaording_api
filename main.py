"""FastAPI app — PDF generation endpoints."""
from __future__ import annotations

import io
from typing import List

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse

from models import ClientInfo, PaymentInfo
from pdf_generators import generate_client_pdf, generate_payment_pdf

app = FastAPI(
    title="PDF Generation API",
    description="Generates professional PDF documents for client onboarding and payment records.",
    version="1.0.0",
)


@app.post(
    "/generate/client-pdf",
    summary="Generate Client Onboarding PDF",
    response_description="PDF file of the client onboarding record",
    responses={200: {"content": {"application/pdf": {}}}},
)
async def client_pdf(clients: List[ClientInfo]) -> StreamingResponse:
    """
    Accept a list of client onboarding records and return a PDF for the first entry.
    The PDF contains personal info, contact, address, tax authorization,
    IRD individuals table, IRD entities table, and the client's signature.
    """
    if not clients:
        raise HTTPException(status_code=400, detail="Request body must contain at least one client record.")

    client = clients[0]
    pdf_bytes = generate_client_pdf(client)

    filename = f"client_onboarding_{client.client_id[:8]}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(pdf_bytes)),
        },
    )


@app.post(
    "/generate/payment-pdf",
    summary="Generate Payment Record PDF",
    response_description="PDF file of the payment record",
    responses={200: {"content": {"application/pdf": {}}}},
)
async def payment_pdf(payments: List[PaymentInfo]) -> StreamingResponse:
    """
    Accept a list of payment records and return a PDF for the first entry.
    The PDF contains a prominent amount display, client info, address,
    payment details, and reference IDs.
    """
    if not payments:
        raise HTTPException(status_code=400, detail="Request body must contain at least one payment record.")

    payment = payments[0]
    pdf_bytes = generate_payment_pdf(payment)

    filename = f"payment_{payment.id[:8]}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(pdf_bytes)),
        },
    )
