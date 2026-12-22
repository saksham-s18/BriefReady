"""Keep working when a model does not: ask the next one, then the offline extractor, and say so."""

import logging
from dataclasses import replace

from app.services.llm.base import Extraction, ExtractionProvider, ProviderError
from app.services.llm.fixture import FixtureProvider

logger = logging.getLogger(__name__)


class FallbackProvider:
    def __init__(self, *providers: ExtractionProvider) -> None:
        self._providers, self._offline = providers, FixtureProvider()

    def extract(self, brief: str, project_type: str | None) -> Extraction:
        for provider in self._providers:
            try:
                return provider.extract(brief, project_type)
            except ProviderError as error:
                logger.warning("model unavailable (%s), trying the next option", error.code)
        return replace(self._offline.extract(brief, project_type), fallback=True)
