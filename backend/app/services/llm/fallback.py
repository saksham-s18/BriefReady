"""Keep working when a model does not: ask the next one, then the offline extractor, and say so."""

import logging
from dataclasses import replace

from app.services.llm.base import Extraction, ExtractionProvider, ProviderError
from app.services.llm.fixture import SAMPLES, FixtureProvider

logger = logging.getLogger(__name__)


class FallbackProvider:
    def __init__(self, *providers: ExtractionProvider) -> None:
        self._providers, self._offline = providers, FixtureProvider()
        # Only the public samples are kept, never a client's message. Saves the free quota.
        self._samples: dict[tuple[str, str | None], Extraction] = {}

    def extract(self, brief: str, project_type: str | None) -> Extraction:
        key = (brief, project_type)
        if key in self._samples:
            return self._samples[key]
        for provider in self._providers:
            try:
                extraction = provider.extract(brief, project_type)
                if any(sample.brief == brief for sample in SAMPLES):
                    self._samples[key] = extraction
                return extraction
            except ProviderError as error:
                logger.warning("model unavailable (%s), trying the next option", error.code)
        return replace(self._offline.extract(brief, project_type), fallback=True)
