from fastapi import APIRouter
from app.controllers.user_controller import get_me, update_me
from app.schemas.user import UserResponse

router = APIRouter(prefix="/users", tags=["Users"])

router.add_api_route("/me", get_me, methods=["GET"], response_model=UserResponse)
router.add_api_route("/me", update_me, methods=["PATCH"], response_model=UserResponse)
