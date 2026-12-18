from fastapi import APIRouter

from app.api.v1 import admin, analysis, auth, health, jobs, resumes, users

api_v1_router = APIRouter()

api_v1_router.include_router(health.router, prefix="/health")
api_v1_router.include_router(auth.router, prefix="/auth")
api_v1_router.include_router(users.router, prefix="/users")
api_v1_router.include_router(resumes.router, prefix="/resumes")
api_v1_router.include_router(jobs.router, prefix="/job-descriptions")
api_v1_router.include_router(jobs.router, prefix="/jobs", include_in_schema=False)
api_v1_router.include_router(analysis.router, prefix="/analysis")
api_v1_router.include_router(admin.router, prefix="/admin")
