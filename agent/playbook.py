"""Small, inspectable bilingual playbook. These are suggestions, never account changes."""

from .contracts import Customer

TOPICS = {
    "support": {"en": "support tickets", "ar": "متابعة مشكلات الدعم التي لم تُحل"},
    "billing": {"en": "bill and charges", "ar": "الفاتورة والرسوم"},
    "contract": {"en": "contract renewal", "ar": "تجديد العقد"},
    "connection": {"en": "internet connection", "ar": "اتصال الإنترنت"},
    "follow_up": {"en": "general follow-up", "ar": "تحسين الخدمة عمومًا"},
    "routine": {"en": "routine check-in", "ar": "تواصل دوري"},
}

ACTIONS = {
    "support": {
        "en": "Review recent support tickets with the customer and check what remains unresolved.",
        "ar": "راجِع طلبات الدعم الأخيرة مع العميل واسأله عن المشكلات التي ما زالت دون حل.",
    },
    "billing": {
        "en": "Walk through the latest bill and check which charges the customer wants explained.",
        "ar": "راجِع الفاتورة الأخيرة مع العميل وحدّد الرسوم التي يرغب في توضيحها.",
    },
    "contract": {
        "en": "Explain the current contract term and ask which renewal options the customer wants to compare.",
        "ar": "اشرح مدة العقد الحالي واسأل العميل عن خيارات التجديد التي يود مقارنتها.",
    },
    "connection": {
        "en": "Check the internet service history and ask when the connection problem occurs.",
        "ar": "راجِع سجل خدمة الإنترنت واسأل العميل عن الأوقات التي تظهر فيها مشكلة الاتصال.",
    },
    "follow_up": {
        "en": "Ask what would improve the service and agree on a convenient time to follow up.",
        "ar": "اسأل العميل عمّا قد يحسّن الخدمة واتفق معه على وقت مناسب للمتابعة.",
    },
    "routine": {
        "en": "Confirm the customer is satisfied at the next routine check-in.",
        "ar": "تحقّق من رضا العميل عن الخدمة أثناء التواصل الدوري القادم.",
    },
}


def retrieve(customer: Customer, probability: float) -> list[str]:
    """Filter by product and prior contacts, then add a risk-appropriate default."""
    candidates = ["billing", "contract"]
    if customer.support_calls:
        candidates.append("support")
    if customer.internet_service != "none":
        candidates.append("connection")
    candidates.append("follow_up" if probability >= 0.5 else "routine")
    return candidates
