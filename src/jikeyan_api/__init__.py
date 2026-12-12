"""Zero-dependency Python SDK for the Jikeyan zero-auth open research API."""

from .client import (
    DEFAULT_BASE_URL,
    DEFAULT_TIMEOUT,
    JikeyanAPIError,
    JikeyanClient,
    JikeyanConnectionError,
    JikeyanError,
)
from .mesh import (
    DEFAULT_SHIFT_BASE_URL,
    DESIGN_QUERIES,
    LANGUAGE_PREFIXES,
    MESH_DESIGNS,
    MESH_LANGUAGES,
    OA_JOURNAL_KITS,
    MeshDesignLinks,
    OaJournalKitLinks,
    ShiftCompareLinks,
    build_mesh_design_url,
    build_oa_journal_kit_url,
    build_shift_compare_url,
)

__version__ = "1.2.0"

__all__ = [
    "DEFAULT_BASE_URL",
    "DEFAULT_SHIFT_BASE_URL",
    "DEFAULT_TIMEOUT",
    "DESIGN_QUERIES",
    "JikeyanAPIError",
    "JikeyanClient",
    "JikeyanConnectionError",
    "JikeyanError",
    "LANGUAGE_PREFIXES",
    "MESH_DESIGNS",
    "MESH_LANGUAGES",
    "OA_JOURNAL_KITS",
    "MeshDesignLinks",
    "OaJournalKitLinks",
    "ShiftCompareLinks",
    "build_mesh_design_url",
    "build_oa_journal_kit_url",
    "build_shift_compare_url",
    "__version__",
]
