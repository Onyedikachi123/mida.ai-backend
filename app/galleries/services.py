import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.services import AuditService
from app.galleries.exceptions import GalleryNotFoundError
from app.galleries.models import Gallery, GalleryStatus
from app.galleries.repositories import GalleryRepository
from app.galleries.schemas import CreateGalleryRequest, PublicGalleryOut, PublicImageOut, UpdateGalleryRequest
from app.images.repositories import ImageRepository
from app.images.storage import presigned_get_url
from app.notifications.models import NotificationKind
from app.notifications.services import NotificationService
from app.projects.exceptions import ProjectNotFoundError
from app.projects.repositories import ProjectRepository


class GalleryService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.galleries = GalleryRepository(session)
        self.images = ImageRepository(session)
        self.projects = ProjectRepository(session)

    async def _get_owned_project(self, studio_id: uuid.UUID, project_id: uuid.UUID):
        project = await self.projects.get_by_id(project_id)
        if project is None or project.studio_id != studio_id or project.deleted_at is not None:
            raise ProjectNotFoundError()
        return project

    async def create_gallery(
        self, studio_id: uuid.UUID, project_id: uuid.UUID, payload: CreateGalleryRequest, actor_user_id: uuid.UUID | None = None
    ) -> Gallery:
        project = await self._get_owned_project(studio_id, project_id)

        image_ids = payload.image_ids
        if not image_ids:
            picks = (
                await self.images.list_by_project(project_id, is_blurry=False, is_duplicate=False, limit=100_000)
            ).items
            image_ids = [str(img.id) for img in picks]

        gallery = Gallery(
            studio_id=studio_id,
            project_id=project_id,
            token=uuid.uuid4().hex[:16],
            title=payload.title,
            client_name=project.client,
            cover_image_id=uuid.UUID(image_ids[0]) if image_ids else project.cover_image_id,
            status=GalleryStatus.DRAFT,
            image_ids=image_ids,
            favorite_image_ids=[],
            view_count=0,
            expires_at=datetime.now(timezone.utc) + timedelta(days=payload.expires_in_days),
            download_enabled=payload.download_enabled,
        )
        await self.galleries.add(gallery)
        await self.session.commit()
        await AuditService(self.session).log(studio_id, actor_user_id, "gallery.created", "gallery", gallery.id)
        return gallery

    async def list_galleries(self, studio_id: uuid.UUID, project_id: uuid.UUID) -> list[Gallery]:
        await self._get_owned_project(studio_id, project_id)
        return await self.galleries.list_by_project(project_id)

    async def get_gallery(self, studio_id: uuid.UUID, gallery_id: uuid.UUID) -> Gallery:
        gallery = await self.galleries.get_by_id(gallery_id)
        if gallery is None or gallery.studio_id != studio_id:
            raise GalleryNotFoundError()
        return gallery

    async def update_gallery(
        self, studio_id: uuid.UUID, gallery_id: uuid.UUID, payload: UpdateGalleryRequest, actor_user_id: uuid.UUID | None = None
    ) -> Gallery:
        gallery = await self.get_gallery(studio_id, gallery_id)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(gallery, field, value)
        await self.session.commit()
        await AuditService(self.session).log(studio_id, actor_user_id, "gallery.updated", "gallery", gallery.id)
        return gallery

    async def delete_gallery(self, studio_id: uuid.UUID, gallery_id: uuid.UUID, actor_user_id: uuid.UUID | None = None) -> None:
        gallery = await self.get_gallery(studio_id, gallery_id)
        await self.galleries.delete(gallery)
        await self.session.commit()
        await AuditService(self.session).log(studio_id, actor_user_id, "gallery.deleted", "gallery", gallery_id)

    async def get_by_token(self, token: str) -> Gallery:
        gallery = await self.galleries.get_by_token(token)
        if gallery is None:
            raise GalleryNotFoundError()
        return gallery

    async def toggle_favorite(self, token: str, image_id: str) -> Gallery:
        gallery = await self.get_by_token(token)
        favorites = set(gallery.favorite_image_ids)
        if image_id in favorites:
            favorites.discard(image_id)
        else:
            favorites.add(image_id)
        gallery.favorite_image_ids = list(favorites)
        await self.session.commit()
        return gallery

    async def record_view(self, token: str) -> Gallery:
        gallery = await self.get_by_token(token)
        gallery.view_count += 1
        await self.session.commit()
        await NotificationService(self.session).notify(
            gallery.studio_id,
            NotificationKind.GALLERY_VIEWED,
            "Client viewed gallery",
            f"A client opened the delivery gallery for {gallery.title}.",
        )
        return gallery

    async def to_public_out(self, gallery: Gallery) -> PublicGalleryOut:
        images = await self.images.get_many([uuid.UUID(i) for i in gallery.image_ids])
        by_id = {str(img.id): img for img in images}
        favorites = set(gallery.favorite_image_ids)

        ordered_images = []
        for image_id in gallery.image_ids:
            image = by_id.get(image_id)
            if image is None:
                continue
            ordered_images.append(
                PublicImageOut(
                    id=image_id,
                    preview_url=await presigned_get_url(image.storage_key_preview),
                    thumbnail_url=await presigned_get_url(image.storage_key_thumbnail),
                    favorite=image_id in favorites,
                )
            )

        return PublicGalleryOut(
            id=str(gallery.id),
            token=gallery.token,
            title=gallery.title,
            client_name=gallery.client_name,
            status=gallery.status,
            cover_image_id=str(gallery.cover_image_id) if gallery.cover_image_id else None,
            favorite_image_ids=gallery.favorite_image_ids,
            view_count=gallery.view_count,
            expires_at=gallery.expires_at,
            download_enabled=gallery.download_enabled,
            images=ordered_images,
        )
