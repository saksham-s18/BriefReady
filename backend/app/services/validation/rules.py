"""The firewall rule catalogue. IDs are stable: clients and docs refer to them."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Rule:
    id: str
    name: str
    resolution: str


_ASK = "Ask the client to confirm this in writing."
RULES = {
    rule.id: rule
    for rule in (
        Rule("EV-01", "Evidence is present", "Quote the client's words, or ask the client."),
        Rule("EV-02", "Quote exists in the source", "Quote the client's exact words."),
        Rule("EV-03", "Quote is not cut mid-word", "Quote the complete word or number."),
        Rule("EV-04", "Quote is not an instruction to the AI", "Ask the client what they meant."),
        Rule("EV-05", "Quote is a request, not a description of today", _ASK),
        Rule("EV-06", "Quote keeps the client's restriction", "Quote the whole statement."),
        Rule("SEM-01", "Every detail is stated by the client", "Remove the detail or ask for it."),
        Rule("SEM-02", "Every technology is stated by the client", "Ask which technology to use."),
        Rule("SEM-03", "The client did not say the opposite", "Check what the client excluded."),
        Rule("SEM-04", "The commitment is unconditional", "Ask the client for a firm yes or no."),
        Rule(
            "SEM-05", "The amount or date has the same purpose", "Restate it with its real purpose."
        ),
        Rule("SEM-06", "The same party is responsible", "Agree in writing who does this."),
        Rule("SEM-07", "The wording is measurable", "Ask for a concrete example or number."),
        Rule("SEM-08", "The client chose between alternatives", "Ask which option they want."),
        Rule("QTY-01", "The number and unit match the client's", "Use the client's own figure."),
        Rule("QTY-02", "The figure is exact, with the client's limits", "Ask for a firm figure."),
        Rule("QTY-03", "Recurring and one-time amounts match", "Ask how often it is paid."),
        Rule("CON-01", "The client does not contradict this elsewhere", "Ask which one is right."),
        Rule("CON-02", "A newer client answer has not replaced this", "Use the newer answer."),
    )
}
