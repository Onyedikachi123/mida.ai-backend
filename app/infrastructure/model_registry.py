"""Import every domain's SQLAlchemy models so they register on `Base.metadata`
before Alembic autogenerate or `create_all` runs. Domain modules intentionally
avoid importing each other directly (to prevent circular imports and keep
Clean Architecture boundaries); this module is the one place that assembles
the full picture.
"""

from app.auth import models as _auth_models  # noqa: F401
from app.studios import models as _studios_models  # noqa: F401
from app.teams import models as _teams_models  # noqa: F401
from app.projects import models as _projects_models  # noqa: F401
from app.images import models as _images_models  # noqa: F401
from app.ai import models as _ai_models  # noqa: F401
from app.editor import models as _editor_models  # noqa: F401
from app.presets import models as _presets_models  # noqa: F401
from app.luts import models as _luts_models  # noqa: F401
from app.actions import models as _actions_models  # noqa: F401
from app.exports import models as _exports_models  # noqa: F401
from app.galleries import models as _galleries_models  # noqa: F401
from app.billing import models as _billing_models  # noqa: F401
from app.notifications import models as _notifications_models  # noqa: F401
from app.audit import models as _audit_models  # noqa: F401
