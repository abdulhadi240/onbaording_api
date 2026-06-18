from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class ClientInfo(BaseModel):
    id: str
    client_id: str
    jotform_submission_id: Optional[str] = None
    first_name: str
    middle_name: Optional[str] = None
    last_name: str
    date_of_birth: Optional[str] = None
    city_of_birth: Optional[str] = None
    country_of_birth: Optional[str] = None
    address_line_1: Optional[str] = None
    address_line_2: Optional[str] = None
    address_city: Optional[str] = None
    address_state: Optional[str] = None
    address_postcode: Optional[str] = None
    email: Optional[str] = None
    phone_country_code: Optional[str] = None
    phone_area_code: Optional[str] = None
    phone_number: Optional[str] = None
    company_website: Optional[str] = None
    previous_accountant_details: Optional[str] = None
    financial_goals: Optional[str] = None
    raw_data: Optional[Any] = None
    submitted_at: Optional[str] = None
    created_at: Optional[str] = None
    tax_types_approved: Optional[List[str]] = None
    ird_individuals: Optional[Dict[str, Any]] = None
    ird_entities: Optional[Dict[str, Any]] = None
    signature_url: Optional[str] = None
    submission_ip: Optional[str] = None
    form_title: Optional[str] = None


class PaymentInfo(BaseModel):
    id: str
    client_id: str
    gocardless_id: Optional[str] = None
    first_name: str
    middle_name: Optional[str] = None
    last_name: str
    address_country: Optional[str] = None
    address_line_1: Optional[str] = None
    address_line_2: Optional[str] = None
    address_city: Optional[str] = None
    address_state: Optional[str] = None
    address_postcode: Optional[str] = None
    email: Optional[str] = None
    phone_number: Optional[str] = None
    company_name: Optional[str] = None
    billing_amount: Optional[str] = None
    description: Optional[str] = None
    currency: Optional[str] = None
    charge_date: Optional[str] = None
