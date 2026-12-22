"""Catalog of valid `layer_slug` values for neshan_search.

Neshan publishes no machine-readable list of search layers, so this is the
single source of truth. It is exposed both as the MCP resource
SEARCH_LAYERS_RESOURCE_URI and, for clients without resource support, as the
neshan_list_search_layers tool; both read from here.

Versioned so a change to the slug set doesn't silently break a prompt that
cached a slug by name. Bump SEARCH_LAYERS_CATALOG_VERSION on every change.

INCOMPLETE: only slugs confirmed from real responses are listed ("park" from
the platform-mcp reference, "town_square" from a real /v1/point response).
The rest of Neshan's layer catalog still needs to be filled in.
"""

from __future__ import annotations

SEARCH_LAYERS_CATALOG_VERSION = 1
SEARCH_LAYERS_RESOURCE_URI = "neshan://search/layers"

SEARCH_LAYERS: tuple[dict[str, str], ...] = (
    {"slug": "park", "title_fa": "پارک", "title_en": "Park"},
    {"slug": "town_square", "title_fa": "میدان", "title_en": "Town square"},
)
