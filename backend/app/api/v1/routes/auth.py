from fastapi import APIRouter
from app.controllers.auth_controller import register, login, logout
from app.schemas.auth import AuthResponse

router = APIRouter(prefix="/auth", tags=["Auth"])

router.add_api_route("/register", register, methods=["POST"], response_model=AuthResponse, status_code=201)
router.add_api_route("/login", login, methods=["POST"], response_model=AuthResponse)
router.add_api_route("/logout", logout, methods=["POST"])
