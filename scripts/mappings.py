"""
Standard values for text columns that are spelled many different ways.
Each raw value is turned into a "key" (lower case, letters only), so
"U.A.E", "uae" and "UAE" all become "uae", then looked up below.
To support a new spelling, add its key here.
"""
import re


def value_key(value) -> str:
    return re.sub(r"[^a-z]", "", str(value).lower())


VALUE_MAPS = {
    "country": {
        "uae": "United Arab Emirates", "unitedarabemirates": "United Arab Emirates",
        "au": "Australia", "australia": "Australia",
        "de": "Germany", "germany": "Germany",
        "in": "India", "india": "India",
        "ca": "Canada", "canada": "Canada",
        "uk": "United Kingdom", "unitedkingdom": "United Kingdom", "gb": "United Kingdom",
        "us": "United States", "usa": "United States", "unitedstates": "United States",
    },
    "payment_method": {
        "paypal": "PayPal",
        "netbanking": "Net Banking",
        "upi": "UPI",
        "debitcard": "Debit Card",
        "creditcard": "Credit Card",
        "cod": "Cash on Delivery", "cashondelivery": "Cash on Delivery",
    },
}
