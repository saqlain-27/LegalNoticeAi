from fastapi import APIRouter
from app.api.v1.routes import auth, users, cases

router = APIRouter(prefix="/api/v1")
router.include_router(auth.router)
router.include_router(users.router)
router.include_router(cases.router)
