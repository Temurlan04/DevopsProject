from fastapi import APIRouter

from app.api.v1.endpoints import admin, auth, bookings, events, payments, tickets, uploads, venues

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(events.router)
api_router.include_router(venues.router)
api_router.include_router(bookings.router)
api_router.include_router(payments.router)
api_router.include_router(tickets.router)
api_router.include_router(admin.router)
api_router.include_router(uploads.router) 
