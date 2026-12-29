"""Business ownership of durable task kinds; no overlap between workers."""
COMPANY_KINDS = frozenset({"profile", "financial_metrics", "financial_periods", "valuation_rows",
                           "balance_metrics", "shareholder_rows", "listing", "dividends"})
TECHNICAL_KINDS = frozenset({"technical"})
ROLE_KINDS = {"company": COMPANY_KINDS, "technical": TECHNICAL_KINDS}
FUNDAMENTALS_PARENT_LOCK = 734120261107
ROLE_LOCKS = {"company": 734120261110, "technical": 734120261111}
