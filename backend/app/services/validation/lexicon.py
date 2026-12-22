"""Vocabulary for the rules: concepts, technologies, commitment purposes, vague words.

Two phrases share a concept only when a client would accept one as a restatement of the
other. Broader associations ("shop" implies "payments") are assumptions, not synonyms.
"""

import re

from app.services.validation.text import word_list


def _compile(patterns: dict[str, str]) -> dict[str, re.Pattern]:
    return {name: re.compile(rf"\b(?:{p})", re.IGNORECASE) for name, p in patterns.items()}


CONCEPTS = _compile(
    {
        "payments": r"(?:online |card |secure )?payments?[ -](?:integration|gateway|processing|system|"
        r"page|provider)s?\b|(?:online|card|in-app) payments?\b|(?:accept|take|process|collect|"
        r"handle)(?:ing)? (?:\w+ )?payments?\b|pay(?:ing)? (?:online|by card|through the)\b|"
        r"checkout\b|payments\b",
        "two_factor": r"2fa\b|two[- ]factor(?: authentication)?\b|mfa\b",
        "user_accounts": r"(?:user |customer |client |member )(?:accounts?|logins?|registration)\b|"
        r"log[ -]?ins?\b|sign[ -]?(?:in|up)s?\b|logging in\b|authentication\b|register an account\b|"
        r"accounts for\b",
        "blog": r"blogs?\b|blog section\b",
        "contact_form": r"contact[ -]forms?\b|enquiry forms?\b|inquiry forms?\b",
        "search": r"search(?: bar| function(?:ality)?| box)?\b",
        "newsletter": r"newsletters?\b|mailing list\b|email sign[ -]?up\b",
        "booking": r"(?:online )?bookings?\b|book (?:online|appointments?|a |an |tables?|classes)|"
        r"appointments?\b|reservations?\b|reserve\b|scheduling\b",
        "gallery": r"(?:photo |image |picture )?galler(?:y|ies)\b|portfolio\b",
        "shop": r"(?:online |web ?)?shop\b|(?:online |web ?|\ba |\bour )store\b|e-?commerce\b|sell(?:ing)? (?:\w+ ){0,3}online\b|"
        r"shopping cart\b",
        "analytics": r"analytics\b|visitor tracking\b",
        "cms": r"cms\b|content management\b|(?:edit|update|change|manage) (?:\w+ ){0,3}"
        r"(?:ourselves|myself|content|text|pages)\b",
        "hosting": r"hosting\b|hosted\b|host (?:it|the)\b",
        "domain": r"domains?(?: name)?\b",
        "seo": r"seo\b|search engine optimi[sz]ation\b",
        "support": r"(?:ongoing |post-launch |after-launch )?(?:maintenance|support)\b|warranty\b|"
        r"after(?:-| )?(?:launch )?care\b",
        "copy": r"copy(?:writing)?\b|content(?: writing| creation)?\b|(?:the )?texts?\b|wording\b|descriptions\b",
        "photos": r"photos?\b|photograph(?:y|s)\b|pictures?\b|images?\b",
        "logo": r"logos?\b|logo design\b",
        "brand_guidelines": r"brand(?:ing)? (?:guidelines?|guide|book|manual)\b|style ?guides?\b",
        "business_cards": r"business cards?\b|visiting cards?\b",
        "stationery": r"stationer?y\b|letterheads?\b|envelopes?\b",
        "packaging": r"packag(?:ing|es)\b|labels?\b",
        "social_media": r"social(?: media)?(?: (?:templates?|posts?|banners?|kit))?\b|"
        r"instagram (?:templates?|posts?)\b",
        "signage": r"sign(?:age|board)s?\b|banners?\b|posters?\b|flyers?\b|menus?\b",
        "dashboard": r"dashboards?\b",
        "admin": r"admin(?:istrator)?(?: (?:panel|area|section|page|dashboard))?\b|back[ -]?office\b",
        "notifications": r"(?:email |push |sms |text )?(?:notifications?|reminders?|alerts?)\b",
        "reports": r"reports?\b|reporting\b",
        "export": r"exports?\b",
        "chat": r"(?:live )?chat(?:bot)?\b|messaging\b|message (?:the|each|their|other|us)\b",
        "map": r"(?:google |interactive )?maps?\b",
        "reviews": r"reviews\b|testimonials?\b",
        "multilingual": r"multi-?lingual\b|multi-?language\b|bilingual\b|translations?\b",
        "file_upload": r"(?:file |photo |document )?uploads?\b|upload (?:files|photos|documents)\b",
        "responsive": r"responsive\b|mobile[ -]friendly\b|works? (?:well )?on (?:mobile|phones?)\b",
    }
)

TECHNOLOGIES = _compile(
    {
        name: pattern
        for name, pattern in {
            "WordPress": r"word ?press\b",
            "WooCommerce": r"woo ?commerce\b",
            "Shopify": r"shopify\b",
            "Wix": r"wix\b",
            "Squarespace": r"square ?space\b",
            "Webflow": r"webflow\b",
            "Drupal": r"drupal\b",
            "Magento": r"magento\b",
            "React Native": r"react native\b",
            "React": r"react(?:\.?js)?\b(?! (?:to|native|when|if|quickly|fast))",
            "Next.js": r"next\.?js\b",
            "Vue": r"vue(?:\.?js)?\b",
            "Angular": r"angular\b",
            "Svelte": r"svelte(?:kit)?\b",
            "Flutter": r"flutter\b",
            "Laravel": r"laravel\b",
            "Django": r"django\b",
            "Flask": r"flask\b",
            "FastAPI": r"fastapi\b",
            "Rails": r"(?:ruby on )?rails\b",
            "Node.js": r"node(?:\.?js)?\b",
            "PHP": r"php\b",
            "Python": r"python\b",
            "Java": r"java\b",
            "JavaScript": r"javascript\b",
            "TypeScript": r"typescript\b",
            ".NET": r"(?:asp)?\.net\b|dotnet\b",
            "PostgreSQL": r"postgres(?:ql)?\b",
            "MySQL": r"mysql\b",
            "MongoDB": r"mongo(?:db)?\b",
            "Firebase": r"firebase\b",
            "Supabase": r"supabase\b",
            "AWS": r"aws\b|amazon web services\b",
            "Azure": r"azure\b",
            "Google Cloud": r"google cloud\b|gcp\b",
            "Vercel": r"vercel\b",
            "Netlify": r"netlify\b",
            "Heroku": r"heroku\b",
            "GoDaddy": r"godaddy\b",
            "Stripe": r"stripe\b",
            "PayPal": r"paypal\b",
            "Razorpay": r"razorpay\b",
            "Square": r"square(?: payments| pos)\b",
            "Apple Pay": r"apple pay\b",
            "Google Pay": r"google pay\b|gpay\b",
            "UPI": r"upi\b",
            "Klarna": r"klarna\b",
            "Mailchimp": r"mailchimp\b",
            "Klaviyo": r"klaviyo\b",
            "HubSpot": r"hubspot\b",
            "Salesforce": r"salesforce\b",
            "Zapier": r"zapier\b",
            "Slack": r"slack\b",
            "Xero": r"xero\b",
            "QuickBooks": r"quickbooks\b",
            "Google Analytics": r"google analytics\b|ga4\b",
            "Google Maps": r"google maps?\b",
            "Google Calendar": r"google calendar\b",
            "Google Sheets": r"google sheets?\b",
            "Google sign-in": r"(?:google|gmail) (?:login|sign[ -]?in|sso)\b|"
            r"(?:sign|log)[ -]?in with google\b",
            "WhatsApp": r"whats ?app\b",
            "Twilio": r"twilio\b",
            "SendGrid": r"sendgrid\b",
            "Calendly": r"calendly\b",
            "CSV": r"csv\b",
            "Excel": r"excel\b|xlsx?\b",
            "PDF": r"pdfs?\b",
            "SVG": r"svgs?\b",
            "PNG": r"pngs?\b",
            "JPG": r"jpe?gs?\b",
            "EPS": r"eps\b",
            "Figma": r"figma\b",
            "Photoshop": r"photoshop\b",
            "Illustrator": r"adobe illustrator\b|illustrator (?:files?|format|source)\b",
            "Canva": r"canva\b",
            "OpenAI": r"openai\b|chatgpt\b",
        }.items()
    }
)

# A project is built on one of these, so firmly asking for two is a conflict.
EXCLUSIVE_PLATFORMS = frozenset(
    {"WordPress", "Shopify", "Wix", "Squarespace", "Webflow", "Drupal", "Magento"}
)

# Refusing the language refuses what is written in it.
WRITTEN_IN = {
    "Laravel": "PHP",
    "WordPress": "PHP",
    "Drupal": "PHP",
    "Magento": "PHP",
    "Django": "Python",
}

PAYMENT_PROVIDERS = frozenset(
    {"Stripe", "PayPal", "Razorpay", "Square", "Apple Pay", "Google Pay", "UPI", "Klarna"}
)

# What an amount or a date is *for*. A cue may legitimately carry two purposes.
PURPOSES: list[tuple[re.Pattern, frozenset[str]]] = [
    (re.compile(rf"\b(?:{pattern})", re.IGNORECASE), frozenset(purposes.split()))
    for pattern, purposes in (
        (
            r"pilot\b|beta\b|prototypes?\b|mvp\b|demo\b|(?:first )?drafts?\b|first version\b|"
            r"wireframes?\b|mock-?ups?\b",
            "PRELIMINARY",
        ),
        (r"(?:we|i)(?:['’]ve| have)(?: got)?(?=\s*[$€£₹¥])", "BUDGET"),
        (
            r"(?:can['’]?t|cannot|not|never) (?:to )?(?:go (?:over|above|beyond)|exceed)"
            r"(?=\s*(?:[$€£₹¥]|[a-z]{2,3}\$?\s?\d))",
            "BUDGET PRICE",
        ),
        (
            r"(?:can|could|willing to|able to|happy to|want to|like to|going to) (?:pay|spend)\b",
            "BUDGET PAYMENT",
        ),
        (
            r"budget(?:ed)?\b|afford\b|spend(?:ing)?\b|(?:set|put) aside\b|approved\b|granted\b|invest\b|to work with\b|allocated\b",
            "BUDGET",
        ),
        (r"deposit\b|up[ -]?front\b|(?:in )?advance\b|down ?payment\b|retainer\b", "DEPOSIT"),
        (
            r"(?:final|remaining) (?:payment|balance|amount)\b|balance\b|remain(?:der|ing)\b|"
            r"(?:on|upon|at) (?:completion|delivery|the end)\b",
            "BALANCE",
        ),
        (r"discount(?:ed|s)?\b|% off\b|off\b|reduction\b|coupon\b|voucher\b", "DISCOUNT"),
        (r"refund(?:ed|s|able)?\b|money[ -]back\b|reimburse\w*", "REFUND"),
        (r"vat\b|gst\b|tax(?:es)?\b", "TAX"),
        (r"commission\b|referral\b", "COMMISSION"),
        (r"penalt(?:y|ies)\b|late fee\b", "PENALTY"),
        (r"fees?\b|cost(?:s|ing)?\b|pric(?:e|es|ing)\b|rate\b|charges?\b", "PRICE PAYMENT"),
        (r"pay(?:ment|ments|ing|s|able)?\b|paid\b|invoice[ds]?\b|instal+ments?\b", "PAYMENT"),
        (r"support\b|maintenance\b|warranty\b|after[ -]?care\b|bug[ -]?fix\w*", "SUPPORT"),
        (
            r"deadline\b|be (?:online|up)\b|launch(?:ed|ing|es)?\b|roll(?:ed)?[ -]?out\b|go(?:es|ing)? live\b|live\b|deliver(?:y|ed|able)?\b|"
            r"due\b|finish(?:ed)?\b|complet(?:e|ed|ion)\b|done\b|ready\b|timeline\b|timeframe\b|"
            r"turn ?around\b|up and running\b|running (?:by|in|within)\b|need (?:it|this|everything) (?:by|in|before|within)\b",
            "TIMELINE",
        ),
        (r"start(?:ing|s)?\b|kick[ -]?off\b|begin(?:ning|s)?\b", "START"),
        (r"meeting\b|call\b|catch up\b", "MEETING"),
    )
]

VAGUE = re.compile(
    r"\b(?:modern|nice|beautiful|professional|simple|fast|quick(?:ly)?|user[- ]friendly|intuitive|"
    r"lots of|loads of|plenty|tons of|numerous|easy|sleek|cool|good|great|high[- ]quality|standard|basic|few|several|couple|various|many|"
    r"etc|and so on|and stuff|something|some kind|sort of|asap|soon|flexible|reasonable|cheap|"
    r"affordable|engaging|elegant|classy|fresh|trendy|attractive|eye[- ]catching|stunning|"
    r"timeless|wow|premium|amazing|perfect|pop|clean|best|better|creative|unique|robust|scalable|usual)\b",
    re.IGNORECASE,
)
VAGUE_QUANTITY = re.compile(
    r"\b(?:a few|few|several|a couple(?: of)?|a handful of)\s+$", re.IGNORECASE
)

# Words that carry no commitment of their own in a requirement title.
GENERIC = frozenset(
    word_list(
        """
        named listed view
    website websites site sites web webpage page pages app apps application project client
    clients customer customers freelancer designer developer agency feature features
    functionality function integration integrate integrated system systems requirement
    requirements required require requires need needs needed include includes including included
    must should provide provides provided supply supplies create creates creation build builds
    built building design designs designed designing develop development implement
    implementation online new user users total overall set up setup setting add adding added
    addition option section module tool area want wants wanted have has having get use using
    used work works support supports supported allow allows enable enables able make making
    exclude excluded exclusion no not without amount date time period duration already existing
    current per initial final version scope full complete whole entire
    """
    )
)
STOPWORDS = frozenset(
    word_list(
        """
    a an the and or of to for in on at by with from is are be was were will would can could it
    its we our us i my you your they their them this that these those as if so than then when
    where which who into via about up out each both also only just there here do does
    did done within before after until between over under more less most least maximum minimum
    max min through while but s t ll re ve d
    """
    )
)
# These change what is being promised, so they always need support in the evidence.
# Inside a concept, these say which kind: an SMS reminder is not an email reminder.
DISTINCTIVE = frozenset(
    word_list(
        """
        sms push email text live photo image picture file document card instagram google
        interactive ongoing letterhead letterheads envelope envelopes banner banners poster
        posters flyer flyers menu menus signage label labels
        """
    )
)
NEVER_GENERIC = frozenset({"final", "full", "complete", "whole", "entire", "support"})
