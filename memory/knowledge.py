"""Knowledge-base memory = curated, NON-personal bank content (FAQs, policy explanations).
Written only by operators at startup, never from chat or tool output. Replace SAMPLE_FAQ with real content."""
SAMPLE_FAQ = [
    {"id": "faq_flagged_txn", "title": "Suspicious transaction flag",
     "text": "A transaction is flagged when it is unusual versus normal account activity (new location, large amount, rapid repeats). "
             "A flag is not a confirmation of fraud. Customers should contact the bank's official helpline to dispute or confirm it."},
    {"id": "faq_block_card", "title": "Lost or stolen card",
     "text": "If a card is lost or stolen, contact the bank's official helpline immediately to block it. This assistant is read-only and cannot block cards."},
    {"id": "faq_unsupported", "title": "Unsupported operations",
     "text": "This assistant cannot transfer money, pay bills, deposit, withdraw or change account details. It can show account information and transaction history."},
    {"id": "faq_statement", "title": "Reading a statement",
     "text": "A statement lists date, description, debit or credit amount and running balance. Pending items may not be included until they post."},
    {"id": "faq_security", "title": "Security basics",
     "text": "The bank never asks for OTP, PIN, CVV or full passwords over chat, phone or email. Never share them with anyone, including this assistant."},
]


#==============================================================================
