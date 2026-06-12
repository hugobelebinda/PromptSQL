"""Local embedding model client."""

from __future__ import annotations

from sentence_transformers import SentenceTransformer


class Embedder:
    def __init__(self, model_name: str, dimensions: int) -> None:
        self.model_name = model_name
        self.dimensions = dimensions
        try:
            self._model = SentenceTransformer(model_name)
        except Exception as exc:
            raise RuntimeError(
                f"Failed to load embedding model '{model_name}'. "
                "Ensure sentence-transformers is installed and you have network "
                "access for the first download."
            ) from exc

    def embed(self, text: str) -> list[float]:
        vector = self._model.encode(text, normalize_embeddings=True)
        result = vector.tolist()
        if len(result) != self.dimensions:
            raise ValueError(
                f"Model produced {len(result)} dims, expected {self.dimensions}"
            )
        return result
