"""Fixed wording for questions and text blocks the form fixer adds to a corrected form.

Plain-language, written by the team (not legal text). Hindi labels are drafts that need review.
Bracketed placeholders are filled by app.fix.service once the org profile and links are known.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.schemas.classify import DataType
from app.schemas.form import InputType

NOTICE_LINK_PLACEHOLDER = "[privacy notice link]"
CONTACT_PLACEHOLDER = "[contact person and email]"
DELETION_DATE_PLACEHOLDER = "[deletion date]"
RESPONSE_DAYS_PLACEHOLDER = "[response days]"
PURPOSE_PLACEHOLDER = "[State why you need this]"
PURPOSE_PLACEHOLDER_HI = "[बताएँ कि आपको यह जानकारी क्यों चाहिए]"

AGE_PURPOSE_EN = "To know whether a parent or lawful guardian must also give consent."
AGE_PURPOSE_HI = "यह जानने के लिए कि क्या माता-पिता या कानूनी अभिभावक की सहमति भी चाहिए।"


@dataclass(frozen=True)
class AddedField:
    key: str
    label: str
    label_hi: str
    input_type: InputType
    required: bool = False
    help_text: str = ""
    options: list[str] = field(default_factory=list)
    data_type: DataType | None = None  # set for added questions that collect personal data
    purpose_en: str = ""
    purpose_hi: str = ""
    is_consent: bool = False


_GUARDIAN_PURPOSE_EN = (
    "To get consent from a parent or lawful guardian when the participant is under 18, "
    "and to contact them to confirm it."
)
_GUARDIAN_PURPOSE_HI = (
    "प्रतिभागी की आयु 18 वर्ष से कम होने पर माता-पिता या कानूनी अभिभावक की सहमति लेने और "
    "उसकी पुष्टि के लिए उनसे संपर्क करने के लिए।"
)
_UNDER_18_HELP = "Fill this in only if the participant is under 18."

NOTICE_BLOCK = AddedField(
    key="notice_link",
    label="Privacy notice",
    label_hi="गोपनीयता सूचना",
    input_type=InputType.other,
    help_text=(
        f"Please read our privacy notice before you submit: {NOTICE_LINK_PLACEHOLDER}. "
        "It lists what we collect and why, how to withdraw your consent and how to use your rights. "
        "It is available in English and Hindi."
    ),
)
CONTACT_BLOCK = AddedField(
    key="contact",
    label="Questions about your data",
    label_hi="आपके डेटा से जुड़े प्रश्न",
    input_type=InputType.other,
    help_text=(
        f"For questions, requests or a grievance about your data, contact {CONTACT_PLACEHOLDER}. "
        f"We reply to grievances within {RESPONSE_DAYS_PLACEHOLDER} days."
    ),
)
DELETION_BLOCK = AddedField(
    key="deletion",
    label="When we delete your responses",
    label_hi="हम आपके उत्तर कब हटाएँगे",
    input_type=InputType.other,
    help_text=(
        f"We will delete your responses on or before {DELETION_DATE_PLACEHOLDER}, "
        "unless a law requires us to keep them longer."
    ),
)
CONSENT_CHECKBOX = AddedField(
    key="consent",
    label="I have read the privacy notice and I agree to my details being used for the purpose it describes.",
    label_hi="मैंने गोपनीयता सूचना पढ़ ली है और मैं सहमत हूँ कि मेरी जानकारी का उपयोग उसमें बताए गए उद्देश्य के लिए किया जाए।",
    input_type=InputType.checkbox,
    required=True,
    is_consent=True,
)
GUARDIAN_NAME = AddedField(
    key="guardian_name",
    label="Parent or guardian's full name",
    label_hi="माता-पिता या अभिभावक का पूरा नाम",
    input_type=InputType.short_text,
    help_text=_UNDER_18_HELP,
    data_type=DataType.parent_guardian_details,
    purpose_en=_GUARDIAN_PURPOSE_EN,
    purpose_hi=_GUARDIAN_PURPOSE_HI,
)
GUARDIAN_CONTACT = AddedField(
    key="guardian_contact",
    label="Parent or guardian's phone number or email",
    label_hi="माता-पिता या अभिभावक का फ़ोन नंबर या ईमेल",
    input_type=InputType.short_text,
    help_text=_UNDER_18_HELP,
    data_type=DataType.parent_guardian_details,
    purpose_en=_GUARDIAN_PURPOSE_EN,
    purpose_hi=_GUARDIAN_PURPOSE_HI,
)
GUARDIAN_CONSENT = AddedField(
    key="guardian_consent",
    label=(
        "I am the parent or lawful guardian of this participant and I consent to their details "
        "being used as described in the privacy notice."
    ),
    label_hi=(
        "मैं इस प्रतिभागी का/की माता-पिता या कानूनी अभिभावक हूँ और गोपनीयता सूचना में बताए अनुसार "
        "उनकी जानकारी के उपयोग के लिए सहमति देता/देती हूँ।"
    ),
    input_type=InputType.checkbox,
    help_text=_UNDER_18_HELP,
    is_consent=True,
)
OPTIONAL_MARKETING = AddedField(
    key="optional_marketing",
    label="(Optional) I agree to receive updates and promotional messages. I can still take part if I leave this unticked.",
    label_hi="(वैकल्पिक) मैं अपडेट और प्रचार संदेश पाने के लिए सहमत हूँ। इसे बिना टिक किए भी मैं भाग ले सकता/सकती हूँ।",
    input_type=InputType.checkbox,
    is_consent=True,
)
OPTIONAL_SHARING = AddedField(
    key="optional_sharing",
    label="(Optional) I agree to my details being shared with partners or sponsors. I can still take part if I leave this unticked.",
    label_hi="(वैकल्पिक) मैं अपनी जानकारी साझेदारों या प्रायोजकों के साथ साझा करने के लिए सहमत हूँ। इसे बिना टिक किए भी मैं भाग ले सकता/सकती हूँ।",
    input_type=InputType.checkbox,
    is_consent=True,
)

ALL_ADDED: tuple[AddedField, ...] = (
    NOTICE_BLOCK,
    CONTACT_BLOCK,
    DELETION_BLOCK,
    CONSENT_CHECKBOX,
    GUARDIAN_NAME,
    GUARDIAN_CONTACT,
    GUARDIAN_CONSENT,
    OPTIONAL_MARKETING,
    OPTIONAL_SHARING,
)
ADDED_BY_LABEL: dict[str, AddedField] = {a.label: a for a in ALL_ADDED}
