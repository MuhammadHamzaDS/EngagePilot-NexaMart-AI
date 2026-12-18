"""Retrieval-Augmented Generation package.

Keep this package initializer lightweight to avoid circular imports.

Import implementations directly from their concrete modules, such as:

- app.rag.constants
- app.rag.ingestion
- app.rag.retrieval
- app.rag.embeddings
- app.rag.exceptions
"""

__all__: list[str] = []