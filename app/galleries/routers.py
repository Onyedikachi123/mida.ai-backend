import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, get_current_auth_context, require_role
from app.common.envelope import SuccessEnvelope, success
from app.galleries.models import Gallery
from app.galleries.schemas import (
    CreateGalleryRequest,
    GalleryOut,
    PublicGalleryOut,
    ToggleFavoriteRequest,
    UpdateGalleryRequest,
    ViewCountOut,
)
from app.galleries.services import GalleryService
from app.infrastructure.database import get_db_session
from app.teams.roles import Role

router = APIRouter(tags=["galleries"])
public_router = APIRouter(prefix="/public/galleries", tags=["public-galleries"])


def _to_out(gallery: Gallery) -> dict:
    return GalleryOut(
        id=str(gallery.id),
        token=gallery.token,
        project_id=str(gallery.project_id),
        title=gallery.title,
        client_name=gallery.client_name,
        cover_image_id=str(gallery.cover_image_id) if gallery.cover_image_id else None,
        status=gallery.status,
        image_ids=gallery.image_ids,
        favorite_image_ids=gallery.favorite_image_ids,
        view_count=gallery.view_count,
        created_at=gallery.created_at,
        expires_at=gallery.expires_at,
        download_enabled=gallery.download_enabled,
    ).dump()


@router.post(
    "/projects/{project_id}/galleries",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessEnvelope[GalleryOut],
    summary="Create a client delivery gallery",
)
async def create_gallery(
    project_id: uuid.UUID,
    payload: CreateGalleryRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    gallery = await GalleryService(session).create_gallery(context.studio_id, project_id, payload, context.user.id)
    return success(_to_out(gallery), message="Gallery created")


@router.get("/projects/{project_id}/galleries", response_model=SuccessEnvelope[list[GalleryOut]], summary="List a project's galleries")
async def list_galleries(
    project_id: uuid.UUID,
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    galleries = await GalleryService(session).list_galleries(context.studio_id, project_id)
    return success([_to_out(gallery) for gallery in galleries])


@router.get("/galleries/{gallery_id}", response_model=SuccessEnvelope[GalleryOut], summary="Get a gallery")
async def get_gallery(
    gallery_id: uuid.UUID,
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    gallery = await GalleryService(session).get_gallery(context.studio_id, gallery_id)
    return success(_to_out(gallery))


@router.patch("/galleries/{gallery_id}", response_model=SuccessEnvelope[GalleryOut], summary="Update a gallery")
async def update_gallery(
    gallery_id: uuid.UUID,
    payload: UpdateGalleryRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    gallery = await GalleryService(session).update_gallery(context.studio_id, gallery_id, payload, context.user.id)
    return success(_to_out(gallery), message="Gallery updated")


@router.delete("/galleries/{gallery_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a gallery")
async def delete_gallery(
    gallery_id: uuid.UUID,
    context: AuthContext = Depends(require_role(Role.ADMIN)),
    session: AsyncSession = Depends(get_db_session),
):
    await GalleryService(session).delete_gallery(context.studio_id, gallery_id, context.user.id)


@public_router.get("/{token}", response_model=SuccessEnvelope[PublicGalleryOut], summary="View a public gallery by its share token")
async def get_public_gallery(token: str, session: AsyncSession = Depends(get_db_session)):
    service = GalleryService(session)
    gallery = await service.get_by_token(token)
    return success((await service.to_public_out(gallery)).dump())


@public_router.post(
    "/{token}/favorite", response_model=SuccessEnvelope[PublicGalleryOut], summary="Toggle an image as a client favorite"
)
async def toggle_public_favorite(token: str, payload: ToggleFavoriteRequest, session: AsyncSession = Depends(get_db_session)):
    service = GalleryService(session)
    gallery = await service.toggle_favorite(token, payload.image_id)
    return success((await service.to_public_out(gallery)).dump(), message="Favorite updated")


@public_router.post("/{token}/view", response_model=SuccessEnvelope[ViewCountOut], summary="Record a client view of the gallery")
async def record_public_view(token: str, session: AsyncSession = Depends(get_db_session)):
    service = GalleryService(session)
    gallery = await service.record_view(token)
    return success(ViewCountOut(view_count=gallery.view_count).dump())
