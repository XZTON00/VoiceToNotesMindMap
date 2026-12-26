from __future__ import annotations

STOPWORDS_EN: set[str] = {
    "a", "an", "the", "and", "or", "but", "if", "then", "so", "because",
    "of", "to", "in", "on", "at", "by", "for", "with", "about", "against",
    "between", "into", "through", "during", "before", "after", "above",
    "below", "from", "up", "down", "out", "off", "over", "under", "again",
    "further", "is", "am", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "having", "do", "does", "did", "doing", "will",
    "would", "should", "could", "can", "may", "might", "must", "shall",
    "this", "that", "these", "those", "i", "you", "he", "she", "it", "we",
    "they", "them", "his", "her", "its", "our", "their", "my", "your",
    "not", "no", "nor", "as", "than", "too", "very", "just", "also", "there",
    "here", "what", "which", "who", "whom", "how", "when", "where", "why",
    "today", "yesterday", "tomorrow", "finally", "first", "second", "next",
    "now", "well", "okay", "actually", "basically", "really", "need", "needs",
}

STOPWORDS_HI: set[str] = {
    "और", "का", "के", "की", "को", "में", "है", "हैं", "था", "थी", "थे",
    "यह", "वह", "एक", "से", "पर", "भी", "तो", "कि", "जो", "इस", "उस",
    "हम", "आप", "मैं", "तुम", "वे", "इसके", "उसके", "लिए", "साथ", "नहीं",
    "क्या", "कैसे", "कब", "कहाँ", "क्यों",
}

STOPWORDS_UR: set[str] = {
    "اور", "کا", "کے", "کی", "کو", "میں", "ہے", "ہیں", "تھا", "تھی", "تھے",
    "یہ", "وہ", "ایک", "سے", "پر", "بھی", "تو", "کہ", "جو", "اس", "ہم",
    "آپ", "تم", "ساتھ", "نہیں", "کیا", "کیسے",
}

STOPWORDS_BY_LANGUAGE: dict[str, set[str]] = {"en-us": STOPWORDS_EN, "hi": STOPWORDS_HI, "ur": STOPWORDS_UR}


def get_stopwords(language: str) -> set[str]:
    return STOPWORDS_BY_LANGUAGE.get(language, STOPWORDS_EN)
