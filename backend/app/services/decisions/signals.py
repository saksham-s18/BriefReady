"""Detectors that look for a client statement settling a decision."""

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from app.services.validation.firewall import CLIENT_ACTS, FREELANCER_ACTS, nearest_purpose
from app.services.validation.lexicon import CONCEPTS, TECHNOLOGIES
from app.services.validation.quantities import parse_quantities, singular
from app.services.validation.scopes import Analysis


@dataclass(frozen=True, slots=True)
class Signal:
    start: int
    end: int
    firm: bool


Detector = Callable[[Analysis], Iterable[Signal]]


def _signal(analysis: Analysis, start: int, end: int, accepts_no: bool, state_ok: bool):
    """Turn a position into a signal, or None when it says nothing about the project."""
    types = {scope.type for scope in analysis.scopes_at(start)}
    if "INJECTION" in types or ("STATE" in types and not state_ok):
        return None
    if "HEDGE" in types:
        return Signal(start, end, False)
    if "NEGATION" in types and not accepts_no:
        return None
    return Signal(start, end, True)


def mentions(pattern: str, *, accepts_no: bool = False, state_ok: bool = False) -> Detector:
    compiled = re.compile(pattern, re.IGNORECASE)

    def detect(analysis: Analysis):
        for match in compiled.finditer(analysis.text):
            signal = _signal(analysis, *match.span(), accepts_no, state_ok)
            if signal:
                yield signal

    return detect


def vague(pattern: str) -> Detector:
    """Words that raise the topic without settling it."""
    compiled = re.compile(pattern, re.IGNORECASE)

    def detect(analysis: Analysis):
        for match in compiled.finditer(analysis.text):
            if not analysis.scope_at(match.start(), "INJECTION", "NEGATION"):
                yield Signal(*match.span(), False)

    return detect


def concepts(*names: str, accepts_no: bool = False, state_ok: bool = False) -> Detector:
    pattern = "|".join(CONCEPTS[name].pattern for name in names)
    return mentions(pattern, accepts_no=accepts_no, state_ok=state_ok)


def technologies(*names: str) -> Detector:
    return mentions("|".join(TECHNOLOGIES[name].pattern for name in names))


def counts(*units: str) -> Detector:
    def detect(analysis: Analysis):
        for q in parse_quantities(analysis.text):
            if q.kind != "count" or q.unit not in units or (q.unit == "page" and q.qualifier):
                continue
            signal = _signal(analysis, q.start, q.end, q.bound is not None, False)
            if signal:
                yield Signal(q.start, q.end, signal.firm and not q.approx)

    return detect


def listed(*units: str) -> Detector:
    """ "Pages: Home, About, Contact" """
    pattern = re.compile(
        r"\b(\w+)\s*(?::|\(|are|like)\s*([^:.;\n()]+(?:,|\band\b)[^:.;\n()]+)", re.I
    )

    def detect(analysis: Analysis):
        for match in pattern.finditer(analysis.text):
            if singular(match[1]) in units and not re.search(r"\betc\b|\.\.\.|…", match[2]):
                signal = _signal(analysis, *match.span(), False, False)
                if signal:
                    yield signal

    return detect


def amounts(kinds: tuple[str, ...], purpose: str, *, defaults: str = "") -> Detector:
    """An amount or date whose purpose is ``purpose``."""
    default = re.compile(defaults, re.IGNORECASE) if defaults else None

    def detect(analysis: Analysis):
        text = analysis.text
        for q in parse_quantities(text):
            if q.kind not in kinds or q.cadence not in (None, "once"):
                continue
            clause = next(iter(analysis.clauses_in(q.start, q.end)), None)
            if clause is None:
                continue
            found = nearest_purpose(text, q, clause.start, clause.end)
            implied = (
                not found
                and default
                and default.search(text[max(clause.start, q.start - 40) : q.start])
            )
            if purpose in found or implied:
                signal = _signal(analysis, q.start, q.end, q.bound is not None, False)
                if signal:
                    yield Signal(q.start, q.end, signal.firm and not q.approx)

    return detect


def owner(*names: str) -> Detector:
    """Someone is named as responsible for one of these things."""

    def detect(analysis: Analysis):
        for clause in analysis.clauses:
            things = [
                m
                for name in names
                for m in CONCEPTS[name].finditer(analysis.text, clause.start, clause.end)
            ]
            if not things:
                continue
            for pattern in (CLIENT_ACTS, FREELANCER_ACTS):
                act = pattern.search(analysis.text, clause.start, clause.end)
                if act:
                    signal = _signal(analysis, act.end() - 1, act.end(), True, True)
                    if signal:
                        yield Signal(clause.start, clause.end, signal.firm)

    return detect


def either(*detectors: Detector) -> Detector:
    def detect(analysis: Analysis):
        for detector in detectors:
            yield from detector(analysis)

    return detect
