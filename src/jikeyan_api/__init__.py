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
    DESIGN_QUERIES,
    LANGUAGE_PREFIXES,
    MESH_DESIGNS,
    MESH_LANGUAGES,
    MeshDesignLinks,
    build_mesh_design_url,
)

__version__ = "1.0.0"

__all__ = [
    "DEFAULT_BASE_URL",
    "DEFAULT_TIMEOUT",
    "DESIGN_QUERIES",
    "JikeyanAPIError",
    "JikeyanClient",
    "JikeyanConnectionError",
    "JikeyanError",
    "LANGUAGE_PREFIXES",
    "MESH_DESIGNS",
    "MESH_LANGUAGES",
    "MeshDesignLinks",
    "build_mesh_design_url",
    "__version__",
]
