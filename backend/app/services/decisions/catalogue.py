"""What has to be settled before scoping, per project type.

Priorities: *critical* means no responsible estimate is possible without it, *high* means a
fixed quote is unsafe without it, *medium* means it can be stated as an assumption.
"""

from dataclasses import dataclass
from typing import Literal

from app.schemas.analysis import Impact, Priority
from app.services.decisions.signals import (
    Detector,
    amounts,
    concepts,
    counts,
    either,
    listed,
    mentions,
    owner,
    technologies,
    vague,
)

ProjectType = Literal["website", "branding", "web_app"]
AnswerKind = Literal["count", "money", "time", "yes_no", "text"]


@dataclass(frozen=True)
class DecisionRule:
    id: str
    name: str
    priority: Priority
    impacts: tuple[Impact, ...]
    explanation: str
    question: str
    resolution: str
    detect: Detector
    answer: AnswerKind = "text"
    unit: str | None = None  # what a bare number means in an answer
    trigger: Detector | None = None  # None: always relevant for this project type
    trigger_text: str = "Always relevant for this project type."
    conflicts: tuple[str, ...] = ()  # contradiction keys that reopen this decision


_MONEY_TALK = either(
    concepts("payments", "shop"),
    mentions(
        r"\b(?:sell(?:ing)?|subscriptions?|subscribe|paid plans?|customers? pays?|buy|orders? online)\b"
    ),
)
_PROVIDERS = technologies(
    "Stripe",
    "PayPal",
    "Razorpay",
    "Square",
    "Apple Pay",
    "Google Pay",
    "UPI",
    "Klarna",
    "WooCommerce",
)
_FEATURES = concepts(
    "payments", "two_factor", "user_accounts", "blog", "contact_form", "search", "newsletter",
    "booking", "gallery", "shop", "analytics", "dashboard", "notifications", "reports", "export",
    "chat", "map", "reviews", "file_upload",
)  # fmt: skip


def _budget(prefix: str) -> DecisionRule:
    return DecisionRule(
        id=f"{prefix}-BUDGET",
        name="Budget",
        priority="high",
        impacts=("cost", "scope"),
        explanation="Without a budget you may scope far more, or less, than the client can pay for.",
        question="What budget, or budget range, have you set aside for this project?",
        resolution="The client states an amount or range meant as the budget.",
        detect=either(
            amounts(("money",), "BUDGET"),
            mentions(
                r"\b(?:(?:fixed|flat|base|project|total|agreed) (?:fee|price)|price (?:ceiling|limit)|money|fee)"
                r"\b\s*(?:is|of|:)?[^.;\n\d]{0,16}(?:[$€£₹]|[A-Z]{3} ?)\d"
            ),
            vague(
                r"\b(?:small|tight|limited|low|reasonable|flexible|modest) budget\b|\bbudget is (?:small|tight|limited|flexible)\b"
            ),
        ),
        answer="money",
        conflicts=("budget",),
    )


def _deadline(prefix: str) -> DecisionRule:
    return DecisionRule(
        id=f"{prefix}-DEADLINE",
        name="Deadline",
        priority="critical",
        impacts=("timeline", "cost"),
        explanation="The date decides whether the scope is feasible at all.",
        question="By what date does this need to be finished, and is that date fixed?",
        resolution="The client states a completion date or a duration for the work.",
        detect=either(
            amounts(("date", "duration"), "TIMELINE", defaults=r"\b(?:by|before|within)\s+(?:the )?$"),
            mentions(r"\b(?:by|before|in time for)\s+(?:easter|christmas|diwali|eid|new year|ramadan|thanksgiving|halloween|black friday|summer|winter|spring|autumn)\b"),
            mentions(r"\bno (?:fixed |hard |real )?(?:deadline|rush)\b|\bno hurry\b", accepts_no=True),
            vague(r"\basap\b|\bas soon as possible\b|\bsoon\b|\burgent(?:ly)?\b|\bquickly\b"),
        ),
        answer="time",
        conflicts=("timeline:date", "timeline:duration"),
    )  # fmt: skip


def _revisions(prefix: str, priority: Priority) -> DecisionRule:
    return DecisionRule(
        id=f"{prefix}-REVISIONS",
        name="Revision rounds",
        priority=priority,
        impacts=("cost", "timeline"),
        explanation="Open-ended changes are the most common way a fixed price stops being fixed.",
        question="How many rounds of revisions do you expect to be included?",
        resolution="The client states a number of revision rounds.",
        detect=either(
            counts("revision", "round"),
            mentions(r"\bno (?:revisions?|changes)\b", accepts_no=True),
            vague(r"\b(?:unlimited|some|a few|several) (?:revisions?|changes|rounds)\b"),
        ),
        answer="count",
        unit="revision",
        conflicts=("count:revision",),
    )


def _support(prefix: str) -> DecisionRule:
    return DecisionRule(
        id=f"{prefix}-SUPPORT",
        name="Support after launch",
        priority="medium",
        impacts=("cost", "scope"),
        explanation="Fixes and updates after launch are ongoing work, separate from the build.",
        question="Do you expect support or maintenance after launch, and for how long?",
        resolution="The client asks for a support period or says none is needed.",
        detect=mentions(
            r"\b(?:maintenance|warranty|aftercare)\b|(?<!should )(?<!must )(?<!to )(?<!can )\bsupport\b(?! (?:for )?(?:\d|multiple|up to|english|"
            r"dark|mobile|users|payments))|\blook after (?:it|the)\b|\bmaintain (?:it|the)\b",
            accepts_no=True,
        ),
        answer="yes_no",
    )


CATALOGUE: dict[str, tuple[DecisionRule, ...]] = {
    "website": (
        DecisionRule(
            id="WEB-PAGES",
            name="Number of pages",
            priority="critical",
            impacts=("scope", "cost", "timeline"),
            explanation="Page count drives design, content and build effort.",
            question="How many pages do you need, and which ones?",
            resolution="The client states a number of pages or lists them.",
            detect=either(
                counts("page"),
                listed("page"),
                mentions(r"\b(?:one|single)[- ]page(?:r| site| website)?\b|\blanding page\b"),
                vague(r"\b(?:some|few|several|couple of|many|multiple|more) pages\b"),
            ),
            answer="count",
            unit="page",
            conflicts=("count:page",),
        ),
        DecisionRule(
            id="WEB-FEATURES",
            name="Required functionality",
            priority="critical",
            impacts=("scope", "cost", "timeline"),
            explanation="Each interactive feature is separate work to build and test.",
            question="What should visitors be able to do on the site, for example book, buy or contact you?",
            resolution="The client firmly asks for at least one specific function.",
            detect=either(
                _FEATURES,
                mentions(r"\b(?:forms?|calendar|calculator|filters?|countdown|timeline|audio|videos?|button|quiz|download(?:s|able)?)\b"),
            ),
        ),
        DecisionRule(
            id="WEB-CONTENT",
            name="Who provides content",
            priority="critical",
            impacts=("scope", "timeline", "cost"),
            explanation="Writing and photography are often assumed to be the other side's job.",
            question="Who will write the text and supply the photos: you or us?",
            resolution="One party is named as providing the text or images.",
            detect=either(
                owner("copy", "photos"),
                mentions(
                    r"\b(?:texts?|photos?|pictures|content|copy|images)\b[^.;\n]{0,30}\b(?:are|is) (?:all )?(?:ready|"
                    r"done|written|finished|available)\b|\b(?:he|she|they) (?:will )?(?:writes?|provides?|supplies)\b|"
                    r"\bwe (?:already )?have (?:[^.;\n]{0,40}\b)?(?:photos|texts|content|copy)\b|"
                    r"\bour (?:\w+ ){1,2}(?:will |can )?(?:writes?|provides?|supplies|takes?)\b",
                    state_ok=True,
                ),
            ),
            conflicts=("owner:copy", "owner:photos"),
        ),
        DecisionRule(
            id="WEB-BRAND",
            name="Logo and brand assets",
            priority="high",
            impacts=("scope", "cost"),
            explanation="Designing an identity is a project of its own if none exists.",
            question="Do you already have a logo, colours and fonts we should use?",
            resolution="The client says assets exist, or that they must be created.",
            detect=either(
                concepts("logo", "brand_guidelines", accepts_no=True, state_ok=True),
                mentions(r"\b(?:brand(?:ing)?|corporate identity) (?:assets?|colou?rs?|kit|identity)\b", state_ok=True, accepts_no=True),
            ),
            conflicts=("feature:logo", "owner:logo"),
        ),
        DecisionRule(
            id="WEB-PLATFORM",
            name="Platform",
            priority="high",
            impacts=("cost", "timeline", "quality"),
            explanation="The platform decides build effort, running cost and who can edit the site later.",
            question="Is there a platform you want to use, such as WordPress or Shopify, or should we recommend one?",
            resolution="The client names a platform or leaves the choice to you.",
            detect=either(
                technologies(
                    "WordPress", "WooCommerce", "Shopify", "Wix", "Squarespace", "Webflow", "Drupal",
                    "Magento", "React", "Next.js", "Vue", "Angular", "Svelte", "Laravel", "Django", "PHP",
                ),
                mentions(r"\b(?:any|whatever|which) (?:platform|cms|technology) (?:is fine|you (?:like|prefer))\b"),
            ),
            conflicts=("technology:platform",),
        ),
        DecisionRule(
            id="WEB-PAYMENTS",
            name="Payment method",
            priority="high",
            impacts=("scope", "cost", "legal"),
            explanation="Payment providers differ in fees, countries and integration work.",
            question="How should customers pay, and which payment provider do you use or prefer?",
            resolution="The client names a provider or method, or rules out online payment.",
            detect=either(_PROVIDERS, mentions(r"\b(?:bank transfer|cash on delivery|ideal|bancontact|direct debit)\b"), mentions(r"\bno (?:online )?payments?\b|\bpayments? (?:is|are) not (?:needed|required)\b|\b(?:not|n['’]t) need (?:\w+ )?payments?\b", accepts_no=True)),
            trigger=_MONEY_TALK,
            trigger_text="Raised because the request mentions selling or payments.",
            conflicts=("feature:payments",),
        ),
        DecisionRule(
            id="WEB-HOSTING",
            name="Hosting and domain",
            priority="medium",
            impacts=("cost", "scope"),
            explanation="Hosting and domains are running costs that someone has to own.",
            question="Do you already have hosting and a domain name, or should we arrange them?",
            resolution="The client says who handles hosting or the domain.",
            detect=either(
                concepts("hosting", "domain", accepts_no=True, state_ok=True),
                mentions(r"\bwe host\b|\bown servers?\b", state_ok=True),
            ),
            conflicts=("owner:hosting", "owner:domain", "feature:hosting"),
        ),
        DecisionRule(
            id="WEB-LANGS",
            name="Languages",
            priority="medium",
            impacts=("scope", "cost"),
            explanation="Every extra language multiplies content and testing.",
            question="Which languages should the site be in?",
            resolution="The client names the languages.",
            detect=mentions(
                r"\b(?:english|french|spanish|german|italian|portuguese|dutch|hindi|arabic|chinese|japanese|"
                r"polish|swedish|danish|norwegian|finnish|catalan|basque|welsh|irish|turkish|russian|ukrainian|"
                r"greek|czech|korean|tamil|bengali|marathi|urdu)\b(?! (?:street|cuisine|food|restaurant|teacher|lessons))"
            ),
            conflicts=("count:language",),
        ),
        DecisionRule(
            id="WEB-GOAL",
            name="Goal and audience",
            priority="medium",
            impacts=("quality", "scope"),
            explanation="The goal decides what the site must do well.",
            question="What should the site achieve, and who is it for?",
            resolution="The client states a goal or an audience.",
            detect=mentions(
                r"\b(?:so (?:that )?(?:people|customers|clients|visitors|parents|guests|we|our)|in order to|goal|"
                r"aim(?:s|ed)?|purpose|target(?:ing| audience)|audience|attract|bring in|reach|promote|get more|"
                r"generate|find homes|sell (?:more|our)|to sell|raise)\b"
            ),
        ),
        _budget("WEB"),
        _deadline("WEB"),
        _revisions("WEB", "medium"),
        _support("WEB"),
    ),
    "branding": (
        DecisionRule(
            id="BRD-DELIVERABLES",
            name="Deliverables",
            priority="critical",
            impacts=("scope", "cost", "timeline"),
            explanation='"Branding" can mean one logo or a full identity system.',
            question="Which items do you need, for example logo, guidelines, business cards or templates?",
            resolution="The client names at least one specific item.",
            detect=either(
                concepts(
                    "logo", "brand_guidelines", "business_cards", "stationery", "packaging",
                    "social_media", "signage",
                ),
                mentions(r"\b(?:wordmark|icon|stamp|email signature|stickers?|decals?|t-?shirts?|merch|brochures?|templates?)\b"),
            ),
        ),
        _revisions("BRD", "critical"),
        _deadline("BRD"),
        DecisionRule(
            id="BRD-CONCEPTS",
            name="Number of concepts",
            priority="high",
            impacts=("cost", "timeline"),
            explanation="Each initial concept is original design work.",
            question="How many initial design concepts do you want to choose from?",
            resolution="The client states a number of concepts.",
            detect=either(
                counts("concept", "option", "proposal", "direction", "idea", "variation", "version", "draft", "design"),
                vague(r"\b(?:some|few|several|couple of|different|multiple) (?:\w+ )?(?:concepts|options|ideas|versions|designs)\b"),
            ),
            answer="count",
            unit="concept",
            conflicts=("count:concept", "count:option"),
        ),
        DecisionRule(
            id="BRD-NAME",
            name="Final brand name",
            priority="high",
            impacts=("scope", "timeline", "legal"),
            explanation="A name change after design starts means starting again.",
            question="Is the brand name final, and how exactly is it written?",
            resolution="The client states the name.",
            detect=either(
                mentions(
                    r"\b(?:called|named|brand name|company name|trading as|name(?: is|:))\s*[\"'“‘]?[A-Z0-9]",
                    state_ok=True,
                ),
                # "for our winery (Château Belrose)", "We're Bramble & Bolt", "for Nórdico"
                mentions(
                    r"(?-i:\b(?:[Ff]or|[Ii]s|[Aa]re|[Ww]e['’]re|at|from|[Cc]lient:|\w+,|\w+ \()\s?[\"“‘']?"
                    r"(?!January|February|March|April|May|June|July|August|September|October|November|December|"
                    r"Instagram|Facebook|LinkedIn|English|French|German|Spanish|Monday|Friday|I\b|PDF|SVG|AI)"
                    r"[A-ZÀ-Þ][\w’'-]{2,})",
                    state_ok=True,
                ),
                vague(r"\bname (?:is|isn['’]?t|is not) (?:not )?(?:yet )?(?:[\w%]+ )?(?:decided|final|fixed|settled)\b"),
            ),
        ),
        DecisionRule(
            id="BRD-EXISTING",
            name="New brand or redesign",
            priority="high",
            impacts=("scope", "cost"),
            explanation="A redesign has to respect or replace what already exists.",
            question="Is this a new brand, or do you have an existing logo or identity to keep or replace?",
            resolution="The client says whether brand assets already exist.",
            detect=mentions(
                r"\b(?:existing|current|old|previous) (?:\w+ )?(?:logo|brand\w*|identity|look|design|crest|mark)\b|"
                r"\b(?:re-?brand(?:ing)?|redesign|refresh|from scratch|brand[- ]new|new (?:brand|company|business)|"
                r"start-?up|outgrown)\b|\b(?:have|got) (?:no|any) (?:logo|brand\w*|identity)\b|"
                r"\b(?:don['’]?t|do not) (?:yet )?have (?:a |any )?(?:logo|brand\w*|identity)\b|\blogo (?:exists|stays|is staying)\b",
                accepts_no=True,
                state_ok=True,
            ),
        ),
        DecisionRule(
            id="BRD-FORMATS",
            name="File formats",
            priority="high",
            impacts=("scope", "quality"),
            explanation="Print and digital use need different source files.",
            question="Which file formats do you need, for example SVG, PDF or AI?",
            resolution="The client names at least one format.",
            detect=mentions(r"\b(?:svg|pdfs?|png|jpe?g|eps|psd|indesign|vector|cmyk|figma files?)\b|(?-i:\bAI\b)(?: files?)?"),
        ),
        _budget("BRD"),
        DecisionRule(
            id="BRD-USAGE",
            name="Where it will be used",
            priority="medium",
            impacts=("quality", "scope"),
            explanation="A logo for signage has different constraints from one for an app icon.",
            question="Where will the design be used: print, web, signage, packaging or social media?",
            resolution="The client names a use.",
            detect=mentions(
                r"\b(?:print(?:ed|ing)?|digital(?:ly)?|online|website|web|social media|instagram|signage|shop ?front|"
                r"vans?|t-?shirts?|emails?|screens?|used (?:on|in|for))\b"
            ),
        ),
        DecisionRule(
            id="BRD-AUDIENCE",
            name="Target audience",
            priority="medium",
            impacts=("quality",),
            explanation="Design choices can only be judged against who they are for.",
            question="Who are the customers this brand should appeal to?",
            resolution="The client describes the audience.",
            detect=mentions(
                r"\b(?:audience|target(?:ing|ed)?(?: at)?|aimed at|customers are|clients are|appeal(?:s|ing)? to|"
                r"for (?:young|older|busy|families|kids|children|parents|women|men|students|professionals|teenagers|"
                r"tourists|people (?:who|aged)))\b"
            ),
        ),
        DecisionRule(
            id="BRD-STYLE",
            name="Style direction",
            priority="medium",
            impacts=("quality", "timeline"),
            explanation="Without a concrete direction, taste is settled through extra revisions.",
            question="Which colours, styles or example brands should we follow or avoid?",
            resolution="The client names colours, a named style or a reference.",
            detect=either(
                mentions(
                    r"\b(?:black|white|red|blue|navy|teal|green|yellow|orange|purple|violet|pink|gold|silver|brown|cream|"
                    r"beige|maroon|turmeric|terracotta|burgundy|charcoal|pastels?|monochrome|muted|sans[- ]serif|serif|"
                    r"hand[- ]drawn|minimalist|art deco|vintage|geometric|illustrations?|#[0-9a-f]{6})\b"
                ),
                vague(r"\b(?:modern|cool|clean|elegant|fresh|professional|classy|fun|bold|playful|premium|something like)\b"),
            ),
        ),
        DecisionRule(
            id="BRD-RIGHTS",
            name="Ownership and licensing",
            priority="medium",
            impacts=("legal", "cost"),
            explanation="Ownership transfer and font or image licences affect price and legal use.",
            question="Do you need full ownership of the final design, including the source files?",
            resolution="The client states what rights they need.",
            detect=mentions(r"\b(?:copyright|ownership|own (?:the|all) (?:rights|design|files)|full rights|rights|licen[cs]\w+|trademark\w*)\b", accepts_no=True),
            answer="yes_no",
        ),
    ),
    "web_app": (
        DecisionRule(
            id="APP-USERS",
            name="User types and roles",
            priority="critical",
            impacts=("scope", "cost"),
            explanation="Every role needs its own screens and permissions.",
            question="Who will use the app, and what should each type of user be able to do?",
            resolution="The client names the kinds of user.",
            detect=mentions(
                r"\b(?:admins?|administrators?|managers?|staff|employees|customers|clients|members|teachers|students|"
                r"parents|coaches|tenants|drivers|patients|doctors|therapists|volunteers|inspectors|translators|"
                r"librarians?|suppliers|vendors|florists|crew(?: members)?|contractors?|nutritionists|warehouse \w+|"
                r"user (?:roles?|types?)|guests|owners|agents|technicians|visitors)\b"
            ),
            conflicts=("count:role",),
        ),
        DecisionRule(
            id="APP-FEATURES",
            name="Core functionality",
            priority="critical",
            impacts=("scope", "cost", "timeline"),
            explanation="The core workflow is most of the build.",
            question="What are the main things people must be able to do in the first version?",
            resolution="The client firmly asks for at least one specific function.",
            detect=either(
                _FEATURES,
                mentions(
                    r"\b(?:can|must|should|to|and|they|which|that|clients|users|staff|members|employees|inspectors|we) "
                    r"(?:be able to )?(?:track|book|reserve|assign|approve|submit|report|upload|order|request|register|"
                    r"record|log|scan|search|view|see|fill|choose|follow|manage|export|import|invite|comment|message|rate)\b|"
                    r"\b(?:timer|checklist|calendar|barcode|attendance|inventory|stock)\b"
                ),
            ),
        ),
        _deadline("APP"),
        DecisionRule(
            id="APP-AUTH",
            name="Login",
            priority="high",
            impacts=("scope", "cost", "legal"),
            explanation="Login method affects security work and every private screen.",
            question="Do users need to log in, and how: email and password, Google, or company accounts?",
            resolution="The client says how users identify themselves, or that no login is needed.",
            detect=either(
                concepts("user_accounts", "two_factor", accepts_no=True),
                technologies("Google sign-in"),
                mentions(r"\b(?:passwords?|magic link|sso|single sign[- ]on|auth0|okta|identify themselves|pin code|digit code)\b", accepts_no=True),
            ),
            conflicts=("feature:user_accounts",),
        ),
        DecisionRule(
            id="APP-DATA",
            name="Data and sensitivity",
            priority="high",
            impacts=("legal", "scope", "cost"),
            explanation="Personal, medical or payment data brings legal and security duties.",
            question="What information will the app store, and is any of it personal or sensitive?",
            resolution="The client says what data is stored or how sensitive it is.",
            detect=mentions(
                r"\b(?:gdpr|hipaa|dpdp|personal data|sensitive|confidential|medical|health (?:data|records)|privacy|"
                r"stores?|stored|storing|records? of|profiles?|encrypt\w*|data (?:must|should|has to|stays))\b",
                accepts_no=True,
            ),
        ),
        DecisionRule(
            id="APP-INTEGRATIONS",
            name="Integrations",
            priority="high",
            impacts=("scope", "timeline", "cost"),
            explanation="Outside systems add work and risks you do not control.",
            question="Which existing systems must the app connect to, if any?",
            resolution="The client names the systems, or says there are none.",
            detect=either(
                mentions(
                    r"\bapi\b|\bintegrat(?:e|es|ion|ions|ing)\b|\b(?:connect|connects|connected|sync|syncs|synced|"
                    r"linked|link|hook(?:ed)? up) (?:it )?(?:to|with)\b",
                    accepts_no=True,
                ),
                technologies("Xero", "QuickBooks", "Salesforce", "HubSpot", "Slack", "Zapier", "Google Calendar", "Google Sheets", "Mailchimp", "Twilio", "WhatsApp"),
            ),
        ),
        DecisionRule(
            id="APP-PAYMENTS",
            name="Payment method",
            priority="high",
            impacts=("scope", "cost", "legal"),
            explanation="Payment providers differ in fees, countries and integration work.",
            question="How should users pay, and which payment provider do you use or prefer?",
            resolution="The client names a provider or method, or rules out payments in the app.",
            detect=either(_PROVIDERS, mentions(r"\b(?:bank transfer|cash|ideal|bancontact|direct debit|outside the app)\b"), mentions(r"\bno (?:online |in-app )?payments?\b|\b(?:not|n['’]t) need (?:\w+ )?payments?\b", accepts_no=True)),
            trigger=_MONEY_TALK,
            trigger_text="Raised because the request mentions payments or subscriptions.",
            conflicts=("feature:payments",),
        ),
        DecisionRule(
            id="APP-DESIGN",
            name="Interface design",
            priority="high",
            impacts=("scope", "cost", "timeline"),
            explanation="Designing screens is separate work from building them.",
            question="Do you have designs for the screens, or should we create them?",
            resolution="The client says whether designs exist or who makes them.",
            detect=either(
                mentions(r"\b(?:ui|ux|interface|screen|app) designs?\b|\b(?:designs?|mock-?ups?|wireframes?|figma)\b(?! by (?:\d|march))", accepts_no=True, state_ok=True),
            ),
        ),
        DecisionRule(
            id="APP-HOSTING",
            name="Hosting",
            priority="high",
            impacts=("cost", "legal"),
            explanation="Hosting is a running cost, and its location can be a legal question.",
            question="Where should the app be hosted, and who pays for and manages it?",
            resolution="The client says where it runs or who hosts it.",
            detect=either(
                concepts("hosting", accepts_no=True),
                technologies("AWS", "Azure", "Google Cloud", "Vercel", "Netlify", "Heroku"),
                mentions(r"\b(?:own|our|company|office) servers?\b|\bon-?prem\w*\b|\bservers? in\b"),
            ),
            conflicts=("owner:hosting", "feature:hosting"),
        ),
        _budget("APP"),
        DecisionRule(
            id="APP-DEVICES",
            name="Devices",
            priority="medium",
            impacts=("scope", "cost"),
            explanation="Supporting phones and tablets changes design and testing.",
            question="Which devices must it work on: desktop, tablet, phone?",
            resolution="The client names devices or browsers.",
            detect=either(
                concepts("responsive"),
                mentions(r"\b(?:mobile|phones?|smartphones?|tablets?|ipads?|iphones?|android|ios|desktops?|laptops?|browsers?|chrome|safari|firefox)\b", accepts_no=True),
            ),
        ),
        DecisionRule(
            id="APP-STACK",
            name="Technology",
            priority="medium",
            impacts=("cost", "quality"),
            explanation="An existing team or system can dictate the technology.",
            question="Is there a technology you require, or may we choose?",
            resolution="The client names a technology or leaves the choice to you.",
            detect=either(
                technologies(
                    "React", "React Native", "Next.js", "Vue", "Angular", "Svelte", "Flutter", "Laravel",
                    "Django", "Flask", "FastAPI", "Rails", "Node.js", "PHP", "Python", "Java", "JavaScript",
                    "TypeScript", ".NET", "PostgreSQL", "MySQL", "MongoDB", "Firebase", "Supabase",
                ),
                mentions(r"\b(?:don['’]?t|do not) (?:care|mind) (?:about |which |what )?(?:the )?(?:tech\w*|stack|language)\b|\b(?:any|your choice of) (?:tech\w*|stack)\b", accepts_no=True),
            ),
        ),
        DecisionRule(
            id="APP-SCALE",
            name="Expected usage",
            priority="medium",
            impacts=("cost", "quality"),
            explanation="Ten users and ten thousand users need different foundations.",
            question="How many people do you expect to use it in the first year?",
            resolution="The client gives a number of users or a comparable volume.",
            detect=either(
                counts(
                    "user", "person", "employee", "client", "customer", "member", "student", "kid", "child",
                    "tenant", "apartment", "driver", "patient", "staff", "account", "order", "volunteer",
                    "teacher", "parent", "inspector", "property", "booking",
                ),
                vague(r"\b(?:lots of|many|thousands of|hundreds of|a few) (?:users|people|customers|clients|members)\b"),
            ),
            answer="count",
            unit="user",
            conflicts=("count:user",),
        ),
        DecisionRule(
            id="APP-ADMIN",
            name="Administration area",
            priority="medium",
            impacts=("scope", "cost"),
            explanation="Someone has to manage users and data, which needs its own screens.",
            question="Do you need an admin area, and what should administrators manage there?",
            resolution="The client asks for administration functions or says none are needed.",
            detect=concepts("admin", accepts_no=True),
            answer="yes_no",
        ),
        _support("APP"),
    ),
}  # fmt: skip
