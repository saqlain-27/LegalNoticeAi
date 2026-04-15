from fastapi import APIRouter
from app.controllers.case_controller import analyze_case, list_cases, get_case, remove_case, download_notice_pdf
from app.schemas.case import CaseResponse

router = APIRouter(prefix="/cases", tags=["Cases"])

router.add_api_route("/analyze", analyze_case, methods=["POST"], response_model=CaseResponse, status_code=201)
router.add_api_route("/", list_cases, methods=["GET"], response_model=list[CaseResponse])
router.add_api_route("/{case_id}", get_case, methods=["GET"], response_model=CaseResponse)
router.add_api_route("/{case_id}/download", download_notice_pdf, methods=["GET"])
router.add_api_route("/{case_id}", remove_case, methods=["DELETE"])
