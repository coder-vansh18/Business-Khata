from typing import Dict

MESSAGES: Dict[str, Dict[str, str]] = {
    "en": {
        "invalid_credentials": "Invalid email or password",
        "email_exists": "An account with this email already exists",
        "not_found": "Record not found",
        "forbidden": "You do not have access to this business",
        "insufficient_return_qty": "Return quantity exceeds remaining returnable quantity",
        "cannot_delete_posted": "Posted financial transactions cannot be deleted. Use reversal instead.",
        "already_reversed": "This transaction has already been reversed",
        "invalid_amount": "Amount must be greater than zero",
        "paid_exceeds_total": "Paid amount cannot exceed total invoice amount",
        "refund_exceeds_credit": "Cannot issue cash/bank refund while invoice still has unpaid balance. Use balance adjustment instead.",
        "not_incomplete_cost": "Transaction does not have incomplete cost to reconcile",
        "insufficient_cash": "Insufficient cash in hand. Physical cash balance cannot go negative.",
    },
    "hi": {
        "invalid_credentials": "ईमेल या पासवर्ड गलत है",
        "email_exists": "इस ईमेल से खाता पहले से मौजूद है",
        "not_found": "रिकॉर्ड नहीं मिला",
        "forbidden": "आपको इस व्यापार के डेटा की अनुमति नहीं है",
        "insufficient_return_qty": "वापसी की मात्रा शेष मात्रा से अधिक नहीं हो सकती",
        "cannot_delete_posted": "दर्ज किए गए वित्तीय लेनदेन को हटाया नहीं जा सकता। कृपया रिवर्सल का उपयोग करें।",
        "already_reversed": "यह लेनदेन पहले ही रिवर्स किया जा चुका है",
        "invalid_amount": "राशि शून्य से अधिक होनी चाहिए",
        "paid_exceeds_total": "भुगतान राशि कुल बिल राशि से अधिक नहीं हो सकती",
        "refund_exceeds_credit": "बिल पर बकाया शेष रहते नकद/बैंक रिफंड नहीं दिया जा सकता। कृपया पार्टी खाते में समायोजन (Adjust Balance) चुनें।",
        "not_incomplete_cost": "इस लेनदेन में अधूरी लागत नहीं है",
        "insufficient_cash": "हाथ में पर्याप्त नकद (Cash) उपलब्ध नहीं है। नकद शेष ऋणात्मक नहीं हो सकता।",
    },
}


def t(key: str, lang: str = "en") -> str:
    lang_code = "hi" if lang == "hi" else "en"
    return MESSAGES.get(lang_code, MESSAGES["en"]).get(key, key)
