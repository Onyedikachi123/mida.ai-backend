import uuid

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, get_current_auth_context, require_role
from app.common.envelope import PaginationMeta, SuccessEnvelope, success
from app.common.pagination import CursorParams, pagination_params
from app.images.models import CullFlag
from app.images.schemas import BulkFlagAction, BulkFlagResult, ImageOut, ImportFileOut, ImportSessionOut, SetFlagRequest
from app.images.services import ImageService, ImportService
from app.infrastructure.database import get_db_session
from app.teams.roles import Role

router = APIRouter(tags=["images"])


@router.get("/projects/{project_id}/images", response_model=SuccessEnvelope[list[ImageOut]], summary="List a project's images")
async def list_project_images(
    project_id: uuid.UUID,
    cull_flag: CullFlag | None = Query(None, alias="cullFlag"),
    recommended: bool | None = Query(None),
    is_duplicate: bool | None = Query(None, alias="duplicate"),
    is_blurry: bool | None = Query(None, alias="blurry"),
    params: CursorParams = Depends(pagination_params),
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    service = ImageService(session)
    page = await service.list_images(
        context.studio_id,
        project_id,
        cull_flag=cull_flag,
        recommended=recommended,
        is_duplicate=is_duplicate,
        is_blurry=is_blurry,
        cursor=params.cursor,
        limit=params.limit,
    )
    data = [(await service.to_out(image)).dump() for image in page.items]
    pagination = PaginationMeta(cursor=params.cursor, next_cursor=page.next_cursor, has_more=page.has_more, limit=params.limit)
    return success(data, pagination=pagination)


@router.get("/images/{image_id}", response_model=SuccessEnvelope[ImageOut], summary="Get an image")
async def get_image(
    image_id: uuid.UUID,
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    service = ImageService(session)
    image = await service.get_image(context.studio_id, image_id)
    return success((await service.to_out(image)).dump())


@router.patch("/images/{image_id}/flag", response_model=SuccessEnvelope[ImageOut], summary="Set an image's cull flag")
async def set_image_flag(
    image_id: uuid.UUID,
    payload: SetFlagRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    service = ImageService(session)
    image = await service.set_flag(context.studio_id, image_id, payload.flag)
    return success((await service.to_out(image)).dump(), message="Flag updated")


@router.post(
    "/projects/{project_id}/images/bulk-flag",
    response_model=SuccessEnvelope[BulkFlagResult],
    summary="Bulk-update cull flags for many images at once",
)
async def bulk_flag_images(
    project_id: uuid.UUID,
    payload: BulkFlagAction,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    affected = await ImageService(session).bulk_flag(context.studio_id, project_id, payload)
    return success(BulkFlagResult(affected=affected).dump(), message="Flags updated")


@router.post(
    "/imports/sessions",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessEnvelope[ImportSessionOut],
    summary="Start a new import session",
)
async def create_import_session(
    project_id: uuid.UUID = Query(..., alias="projectId"),
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    record = await ImportService(session).create_session(context.studio_id, project_id)
    return success(
        ImportSessionOut(
            id=str(record.id),
            project_id=str(record.project_id),
            status=record.status,
            file_count=0,
            registered_count=0,
            duplicate_count=0,
            created_at=record.created_at,
        ).dump(),
        message="Import session created",
    )


@router.get("/imports/sessions/{session_id}", response_model=SuccessEnvelope[ImportSessionOut], summary="Get import session status")
async def get_import_session(
    session_id: uuid.UUID,
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    service = ImportService(session)
    record = await service.get_session(context.studio_id, session_id)
    files = await service.files.list_by_session(session_id)
    registered = sum(1 for f in files if f.status.value == "registered")
    duplicates = sum(1 for f in files if f.status.value == "duplicate")
    return success(
        ImportSessionOut(
            id=str(record.id),
            project_id=str(record.project_id),
            status=record.status,
            file_count=len(files),
            registered_count=registered,
            duplicate_count=duplicates,
            created_at=record.created_at,
        ).dump()
    )


@router.post(
    "/imports/sessions/{session_id}/files",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessEnvelope[ImportFileOut],
    summary="Upload a file into an import session",
)
async def upload_import_file(
    session_id: uuid.UUID,
    file: UploadFile = File(...),
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    record = await ImportService(session).upload_file(context.studio_id, session_id, file)
    return success(
        ImportFileOut(
            id=str(record.id), filename=record.filename, size_bytes=record.size_bytes, status=record.status, image_id=None
        ).dump(),
        message="File uploaded",
    )


@router.post(
    "/imports/sessions/{session_id}/finalize",
    response_model=SuccessEnvelope[ImportSessionOut],
    summary="Finalize an import session (registers images, kicks off AI culling)",
)
async def finalize_import_session(
    session_id: uuid.UUID,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    service = ImportService(session)
    record = await service.finalize(context.studio_id, session_id)
    files = await service.files.list_by_session(session_id)
    registered = sum(1 for f in files if f.status.value == "registered")
    duplicates = sum(1 for f in files if f.status.value == "duplicate")
    return success(
        ImportSessionOut(
            id=str(record.id),
            project_id=str(record.project_id),
            status=record.status,
            file_count=len(files),
            registered_count=registered,
            duplicate_count=duplicates,
            created_at=record.created_at,
        ).dump(),
        message="Import finalized — AI culling has started",
    )
