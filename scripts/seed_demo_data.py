"""Seeds a single demo studio ("Amber & Ash Studio") with the same 14
projects, 8 team members, and preset/LUT/action catalogs that the frontend's
deterministic mock layer (`frontend/lib/mock/*`) has always shown, so the
Next.js frontend can be pointed at this backend and look the same as it does
today running purely off in-memory mocks.

Usage (inside the api container):
    docker compose exec api python -m scripts.seed_demo_data [--reset]

`--reset` truncates every application table first (this is a dev/demo-only
script — never point it at a database with real user data).

Bypasses the real per-image import pipeline (~4,100 real Pillow + MinIO round
trips) and the real Celery culling/retouch tasks (which simulate realistic
*latency* via time.sleep — fine for one demo job, far too slow for
thousands). Instead, images are bulk-inserted directly using the same
scoring/analysis functions the real pipeline uses
(`compute_baseline_analysis`, `score_image`, `_mock_exif`), and a small pool
of real placeholder preview/thumbnail images (one per orientation) is
uploaded to MinIO once and shared across every seeded image, rather than
generating thousands of unique objects.
"""

import argparse
import asyncio
import io
import uuid
import zipfile
from datetime import datetime, timedelta, timezone

from PIL import Image as PILImage
from sqlalchemy import insert, select, text, update

from app.actions.models import PhotoshopAction
from app.ai.mock_ai import score_image
from app.ai.models import AIJob, JobStatus, JobType
from app.auth.models import User
from app.billing.models import Invoice, InvoiceStatus
from app.common.security import hash_password
from app.common.seeded_rng import seeded_rng
from app.exports.models import ExportFormat, ExportJob, ExportStatus
from app.galleries.models import Gallery, GalleryStatus
from app.images.baseline_analysis import compute_baseline_analysis
from app.images.exif import _mock_exif
from app.images.models import CullFlag, Face, Image
from app.images.storage import put_object
from app.images.thumbnails import PREVIEW_MAX_SIDE, THUMBNAIL_MAX_SIDE, _placeholder_image, _resize_to_fit, _to_jpeg_bytes
from app.infrastructure.database import Base, async_session_factory, engine
from app.luts.models import LutIntensity, LutItem
from app.notifications.models import AppNotification, NotificationKind
from app.presets.models import Preset, PresetCategory
from app.presets.tasks import _build_adjustments
from app.projects.models import Project, ProjectStatus, ProjectType
from app.studios.models import Studio
from app.teams.models import StudioMember
from app.teams.roles import MemberStatus, Role
from scripts import seed_constants as C

ORIENTATIONS = [(1600, 1067), (1067, 1600), (1600, 1200), (1600, 1600)]
WORKER_NAME = "worker-demo-seed"





async def wipe_all_data() -> None:
    table_names = [t.name for t in Base.metadata.sorted_tables]
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE TABLE {', '.join(table_names)} RESTART IDENTITY CASCADE"))
    print(f"Truncated {len(table_names)} tables.")


async def upload_placeholder_pool() -> dict[tuple[int, int], tuple[str, str]]:
    """One real preview+thumbnail pair per orientation, shared across every
    seeded image — a demo dataset doesn't need 4,100 unique placeholder
    uploads, just believable, resolvable object storage keys."""
    pool: dict[tuple[int, int], tuple[str, str]] = {}
    for width, height in ORIENTATIONS:
        placeholder = _placeholder_image(f"seed-{width}x{height}")
        preview_bytes = _to_jpeg_bytes(_resize_to_fit(placeholder, PREVIEW_MAX_SIDE))
        thumb_bytes = _to_jpeg_bytes(_resize_to_fit(placeholder, THUMBNAIL_MAX_SIDE))
        preview_key = f"_shared/seed-placeholders/{width}x{height}-preview.jpg"
        thumb_key = f"_shared/seed-placeholders/{width}x{height}-thumbnail.jpg"
        await put_object(preview_key, preview_bytes, "image/jpeg")
        await put_object(thumb_key, thumb_bytes, "image/jpeg")
        pool[(width, height)] = (preview_key, thumb_key)
    return pool


async def upload_placeholder_export_zip() -> str:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        img_buffer = io.BytesIO()
        PILImage.new("RGB", (800, 533), color=(90, 70, 60)).save(img_buffer, format="JPEG")
        archive.writestr("sample-delivery.jpg", img_buffer.getvalue())
    key = "_shared/seed-placeholders/sample-export.zip"
    await put_object(key, buffer.getvalue(), "application/zip")
    return key


async def seed_studio_and_team(session) -> tuple[Studio, dict[str, uuid.UUID], list[tuple[User, str]]]:
    studio = Studio(name=C.STUDIO_NAME, owner_user_id=uuid.uuid4(), plan="studio", image_credits_remaining=1_000_000)
    session.add(studio)
    await session.flush()

    name_to_member_id: dict[str, uuid.UUID] = {}
    credentials: list[tuple[User, str]] = []
    role_pool = [Role.ADMIN, Role.EDITOR, Role.EDITOR, Role.VIEWER]  # frontend's "owner,editor,editor,viewer" pool,
    # with non-first "owner" picks mapped to ADMIN since only one true OWNER makes sense in this RBAC model.

    for i, name in enumerate(C.PHOTOGRAPHER_NAMES):
        rng = seeded_rng(f"team:{name}")
        slug = name.lower().replace(" ", ".")
        email = f"{slug}@amberandash.studio"
        role = Role.OWNER if i == 0 else rng.pick(role_pool)
        status = MemberStatus.ACTIVE if rng.bool(0.85) else MemberStatus.INVITED
        last_active = datetime.now(timezone.utc) - timedelta(hours=rng.int(0, 96))

        user = User(
            email=email,
            hashed_password=hash_password(C.DEMO_PASSWORD),
            full_name=name,
            avatar_seed=f"avatar-{i}",
            is_active=True,
            is_verified=True,
        )
        session.add(user)
        await session.flush()
        if i == 0:
            studio.owner_user_id = user.id

        member = StudioMember(
            studio_id=studio.id,
            user_id=user.id,
            role=role,
            status=status,
            last_active_at=last_active,
        )
        session.add(member)
        await session.flush()

        name_to_member_id[name] = member.id
        credentials.append((user, role.value))

    await session.commit()
    print(f"Studio: {studio.name} ({studio.id})")
    for user, role in credentials:
        print(f"  {user.email}  role={role}  password={C.DEMO_PASSWORD}")
    return studio, name_to_member_id, credentials


async def seed_catalogs(session, studio_id: uuid.UUID) -> tuple[list[Preset], list[LutItem], list[PhotoshopAction]]:
    categories = list(PresetCategory)
    presets = []
    for i, name in enumerate(C.PRESET_NAMES):
        rng = seeded_rng(f"preset:{name}")
        preset = Preset(
            studio_id=studio_id,
            name=name,
            category=categories[i % len(categories)],
            description=C.PRESET_DESCRIPTIONS.get(name, "Custom color grade tuned from studio catalogs."),
            cover_seed=f"preset-cover-{i}",
            adjustments=_build_adjustments(rng),
            usage_count=rng.int(12, 940),
            is_ai_generated=rng.bool(0.4),
        )
        session.add(preset)
        presets.append(preset)

    luts = []
    for i, name in enumerate(C.LUT_NAMES):
        rng = seeded_rng(f"lut:{name}")
        lut = LutItem(
            studio_id=studio_id,
            name=name,
            intensity=rng.pick(list(LutIntensity)),
            mood=rng.pick(C.LUT_MOODS),
            cover_seed=f"lut-cover-{i}",
            file_format=".cube",
            usage_count=rng.int(4, 380),
        )
        session.add(lut)
        luts.append(lut)

    actions = []
    for i, name in enumerate(C.PHOTOSHOP_ACTION_NAMES):
        rng = seeded_rng(f"action:{name}")
        action = PhotoshopAction(
            studio_id=studio_id,
            name=name,
            category=rng.pick(C.ACTION_CATEGORIES),
            steps=rng.int(6, 42),
            compatible_versions="Photoshop 2023–2026",
            run_count=rng.int(20, 1200),
        )
        session.add(action)
        actions.append(action)

    await session.commit()
    print(f"Catalogs: {len(presets)} presets, {len(luts)} LUTs, {len(actions)} actions")
    return presets, luts, actions


def _build_exif(seed_key: str) -> dict:
    return _mock_exif(seed_key)


async def seed_project_images(
    session,
    project: Project,
    seed_index: int,
    placeholder_pool: dict[tuple[int, int], tuple[str, str]],
) -> tuple[list[dict], dict]:
    """Bulk-builds this project's images (and their faces), scoring each with
    the same functions the real culling pipeline uses, and returns the raw
    row dicts actually inserted (so callers can compute pick counts / job
    summaries without a second DB round trip)."""
    rng = seeded_rng(f"images:project-{seed_index}")
    count = project.image_count
    start = datetime.now(timezone.utc) - timedelta(hours=6)

    apply_scores = project.status != ProjectStatus.IMPORTING
    apply_cull = project.status in (ProjectStatus.EDITING, ProjectStatus.DELIVERED)

    image_rows: list[dict] = []
    face_rows: list[dict] = []
    scored_count = 0
    recommended_count = 0
    faces_detected = 0

    for j in range(count):
        image_id = uuid.uuid4()
        width, height = rng.pick(ORIENTATIONS)
        is_duplicate = rng.bool(0.12)
        duplicate_group_id = f"dup-{project.id}-{j // 3}" if is_duplicate else None

        baseline = compute_baseline_analysis(f"project-{seed_index}-{j}")
        sharpness, is_blurry, eyes_open = baseline.sharpness, baseline.is_blurry, baseline.eyes_open

        ai_score = confidence = None
        recommended = False
        if apply_scores:
            fake_image = Image(id=image_id, sharpness=sharpness, eyes_open=eyes_open, is_duplicate=is_duplicate, is_blurry=is_blurry)
            result = score_image(fake_image)
            ai_score, confidence, recommended = result.ai_score, result.confidence, result.recommended
            scored_count += 1
            if recommended:
                recommended_count += 1

        cull_flag = CullFlag.UNFLAGGED
        edited = False
        if apply_cull:
            if recommended:
                cull_flag = CullFlag.PICK
            elif is_blurry or is_duplicate:
                cull_flag = CullFlag.REJECT
            if cull_flag == CullFlag.PICK:
                edited = rng.bool(0.6 if project.status == ProjectStatus.DELIVERED else 0.3)

        favorite = rng.bool(0.05) if project.status == ProjectStatus.DELIVERED and cull_flag == CullFlag.PICK else False

        preview_key, thumb_key = placeholder_pool[(width, height)]

        image_rows.append(
            {
                "id": image_id,
                "project_id": project.id,
                "studio_id": project.studio_id,
                "original_filename": f"IMG_{j:05d}.jpg",
                "width": width,
                "height": height,
                "taken_at": start + timedelta(seconds=j * 45),
                "exif": _build_exif(f"project-{seed_index}-{j}"),
                "checksum_sha256": uuid.uuid4().hex + uuid.uuid4().hex,
                "storage_key_original": preview_key,
                "storage_key_preview": preview_key,
                "storage_key_thumbnail": thumb_key,
                "sharpness": sharpness,
                "is_blurry": is_blurry,
                "eyes_open": eyes_open,
                "is_duplicate": is_duplicate,
                "duplicate_group_id": duplicate_group_id,
                "ai_score": ai_score,
                "confidence": confidence,
                "recommended": recommended,
                "cull_flag": cull_flag,
                "edited": edited,
                "favorite": favorite,
            }
        )

        for face in baseline.faces:
            face_rows.append(
                {
                    "id": uuid.uuid4(),
                    "image_id": image_id,
                    "person_label": face.person_label,
                    "eyes_open": face.eyes_open,
                    "smiling": face.smiling,
                    "box_x": face.box_x,
                    "box_y": face.box_y,
                    "box_w": face.box_w,
                    "box_h": face.box_h,
                }
            )
            faces_detected += 1

    if image_rows:
        await session.execute(insert(Image), image_rows)
    if face_rows:
        await session.execute(insert(Face), face_rows)

    project.cover_image_id = image_rows[0]["id"] if image_rows else None
    project.pick_count = sum(1 for row in image_rows if row["cull_flag"] == CullFlag.PICK)

    return image_rows, {"scored": scored_count, "recommended": recommended_count, "facesDetected": faces_detected}


async def seed_ai_jobs_for_project(session, project: Project, image_rows: list[dict], cull_result: dict) -> int:
    """Inserts completed AIJob rows directly (no real Celery execution — that
    would mean thousands of real time.sleep() calls) so the analytics
    ai-activity feed and overview have real job history to derive from."""
    if project.status == ProjectStatus.IMPORTING:
        return 0

    rng = seeded_rng(f"jobs:{project.id}")
    jobs_created = 0
    base_time = project.updated_at - timedelta(hours=rng.int(1, 48))

    cull_started = base_time
    cull_completed = cull_started + timedelta(seconds=rng.int(20, 180))
    session.add(
        AIJob(
            studio_id=project.studio_id,
            project_id=project.id,
            type=JobType.CULL,
            status=JobStatus.COMPLETED,
            progress=100,
            input_image_ids=[str(row["id"]) for row in image_rows],
            result=cull_result,
            retry_count=0,
            worker_info=WORKER_NAME,
            started_at=cull_started,
            completed_at=cull_completed,
            created_at=cull_started,
        )
    )
    jobs_created += 1

    if project.status in (ProjectStatus.EDITING, ProjectStatus.DELIVERED):
        picks = [row for row in image_rows if row["cull_flag"] == CullFlag.PICK]
        retouch_types = [
            JobType.RETOUCH_SKIN,
            JobType.RETOUCH_TEETH,
            JobType.RETOUCH_EYES,
            JobType.RETOUCH_HAIR,
            JobType.RETOUCH_GLOW,
            JobType.RETOUCH_SHARPEN,
        ]
        for _ in range(rng.int(2, 5)):
            if not picks:
                break
            image_row = rng.pick(picks)
            job_type = rng.pick(retouch_types)
            started = cull_completed + timedelta(minutes=rng.int(5, 600))
            completed = started + timedelta(seconds=rng.int(5, 20))
            session.add(
                AIJob(
                    studio_id=project.studio_id,
                    project_id=project.id,
                    image_id=image_row["id"],
                    type=job_type,
                    status=JobStatus.COMPLETED,
                    progress=100,
                    input_image_ids=[],
                    result={"tool": job_type.value.split(":")[-1], "nonDestructive": True},
                    retry_count=0,
                    worker_info=WORKER_NAME,
                    started_at=started,
                    completed_at=completed,
                    created_at=started,
                )
            )
            jobs_created += 1

    return jobs_created


async def seed_projects_images_and_jobs(
    session, studio: Studio, name_to_member_id: dict[str, uuid.UUID], placeholder_pool: dict
) -> list[Project]:
    projects: list[Project] = []
    total_images = 0
    total_jobs = 0

    for i, project_type, name, image_count in C.PROJECT_SEEDS:
        rng = seeded_rng(f"project:{i}:{name}")
        status = ProjectStatus(C.PROJECT_STATUSES[i]) if i < 2 else ProjectStatus(rng.pick(C.PROJECT_STATUSES))
        days_ago = rng.int(1, 240)
        member_names = rng.pick_many(C.PHOTOGRAPHER_NAMES, rng.int(1, 3))

        intended_updated_at = datetime.now(timezone.utc) - timedelta(hours=rng.int(0, 72))
        project = Project(
            studio_id=studio.id,
            name=name,
            client=rng.pick(C.CLIENT_NAMES),
            type=ProjectType(project_type),
            location=rng.pick(C.LOCATIONS),
            shoot_date=datetime.now(timezone.utc) - timedelta(days=days_ago),
            status=status,
            image_count=image_count,
            pick_count=0,
            cover_image_id=None,
            preset_id=None,
            studio_member_ids=[str(name_to_member_id[n]) for n in member_names],
            updated_at=intended_updated_at,
        )
        session.add(project)
        await session.flush()

        image_rows, cull_result = await seed_project_images(session, project, i, placeholder_pool)
        jobs_created = await seed_ai_jobs_for_project(session, project, image_rows, cull_result)

        await session.commit()
        # The ORM's onupdate=utcnow on Project.updated_at fires on ANY update
        # to this row (even though only cover_image_id/pick_count actually
        # changed above), clobbering the spread-out timestamp set at
        # construction. Restore it with a raw Core UPDATE, which respects an
        # explicit value in .values() instead of re-invoking onupdate.
        await session.execute(update(Project).where(Project.id == project.id).values(updated_at=intended_updated_at))
        await session.commit()
        total_images += len(image_rows)
        total_jobs += jobs_created
        projects.append(project)
        print(f"  [{i + 1}/14] {name}: {len(image_rows)} images, status={status.value}, {jobs_created} AI jobs")

    print(f"Projects: {len(projects)} projects, {total_images} images, {total_jobs} AI jobs")
    return projects


async def seed_galleries(session, studio: Studio, projects: list[Project]) -> None:
    non_importing = [p for p in projects if p.status != ProjectStatus.IMPORTING]
    count = 0
    for idx, project in enumerate(non_importing):
        rng = seeded_rng(f"gallery:project-{project.id}")

        result = await session.execute(
            select(Image).where(Image.project_id == project.id, Image.is_blurry.is_(False), Image.is_duplicate.is_(False))
        )
        pick_pool = list(result.scalars().all())
        if not pick_pool:
            continue

        gallery_size = min(len(pick_pool), rng.int(24, 80))
        selected = rng.pick_many(pick_pool, gallery_size)
        favorite_count = round(gallery_size * rng.float(0.1, 0.4))
        favorites = rng.pick_many(selected, round(favorite_count))

        gallery = Gallery(
            studio_id=studio.id,
            project_id=project.id,
            token=uuid.uuid4().hex[:16],
            title=f"{project.name} — Client Gallery",
            client_name=project.client,
            cover_image_id=selected[0].id if selected else project.cover_image_id,
            status=GalleryStatus.SHARED if idx == 0 else GalleryStatus(rng.pick(C.GALLERY_STATUS_POOL)),
            image_ids=[str(img.id) for img in selected],
            favorite_image_ids=[str(img.id) for img in favorites],
            view_count=rng.int(0, 340),
            created_at=datetime.now(timezone.utc) - timedelta(days=rng.int(1, 90)),
            expires_at=datetime.now(timezone.utc) + timedelta(days=rng.int(10, 120)),
            download_enabled=rng.bool(0.75),
        )
        session.add(gallery)
        count += 1

    await session.commit()
    print(f"Galleries: {count} created")


async def seed_exports(session, studio: Studio, projects: list[Project], export_zip_key: str) -> None:
    non_importing = [p for p in projects if p.status != ProjectStatus.IMPORTING][:10]
    rng = seeded_rng("exports")
    count = 0
    for i, project in enumerate(non_importing):
        status = (
            ExportStatus.PROCESSING
            if i == 0
            else (ExportStatus.COMPLETED if rng.bool(0.85) else rng.pick([ExportStatus.QUEUED, ExportStatus.FAILED]))
        )
        progress = 100 if status == ExportStatus.COMPLETED else (rng.int(10, 90) if status == ExportStatus.PROCESSING else 0)
        image_count = project.pick_count or rng.int(40, 300)
        created_at = datetime.now(timezone.utc) - timedelta(seconds=i * rng.int(3_600, 28_800))

        export = ExportJob(
            studio_id=studio.id,
            project_id=project.id,
            status=status,
            progress=progress,
            image_count=image_count,
            format=rng.pick(list(ExportFormat)),
            image_ids=[],
            storage_key=export_zip_key if status == ExportStatus.COMPLETED else None,
            completed_at=created_at if status == ExportStatus.COMPLETED else None,
            created_at=created_at,
        )
        session.add(export)
        count += 1

    await session.commit()
    print(f"Exports: {count} created")


async def seed_invoices(session, studio: Studio) -> None:
    rng = seeded_rng("invoices")
    for i in range(8):
        created_at = datetime.now(timezone.utc) - timedelta(days=i * 30)
        status = InvoiceStatus.PENDING if i == 0 and rng.bool(0.15) else InvoiceStatus.PAID
        session.add(
            Invoice(studio_id=studio.id, amount=79, status=status, plan="Studio (annual)", created_at=created_at)
        )
    await session.commit()
    print("Invoices: 8 created")


async def seed_notifications(session, studio: Studio, projects: list[Project]) -> None:
    rng = seeded_rng("notifications")
    for i in range(18):
        kind, title, body_fn = rng.pick(C.NOTIFICATION_TEMPLATES)
        project = rng.pick(projects)
        created_at = datetime.now(timezone.utc) - timedelta(hours=rng.int(0, 20), seconds=i * 1_400)
        session.add(
            AppNotification(
                studio_id=studio.id,
                kind=NotificationKind(kind),
                title=title,
                body=body_fn(project.name),
                read=i > 4,
                created_at=created_at,
            )
        )
    await session.commit()
    print("Notifications: 18 created")


async def main(reset: bool) -> None:
    if reset:
        await wipe_all_data()

    async with async_session_factory() as session:
        existing = await session.execute(select(Studio).where(Studio.name == C.STUDIO_NAME))
        if existing.scalars().first() is not None:
            print(f"'{C.STUDIO_NAME}' already exists — pass --reset to wipe and reseed. Aborting.")
            return

        print("Uploading shared placeholder objects to MinIO...")
        placeholder_pool = await upload_placeholder_pool()
        export_zip_key = await upload_placeholder_export_zip()

        studio, name_to_member_id, _credentials = await seed_studio_and_team(session)
        await seed_catalogs(session, studio.id)

        print("Seeding 14 projects (this bulk-inserts ~4,100 images total)...")
        projects = await seed_projects_images_and_jobs(session, studio, name_to_member_id, placeholder_pool)

        await seed_galleries(session, studio, projects)
        await seed_exports(session, studio, projects, export_zip_key)
        await seed_invoices(session, studio)
        await seed_notifications(session, studio, projects)

    print("\nDone. Log in with any of the emails printed above and password:", C.DEMO_PASSWORD)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true", help="Truncate all tables before reseeding")
    args = parser.parse_args()
    asyncio.run(main(reset=args.reset))
