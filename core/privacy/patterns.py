"""PII detection regex patterns for Chinese content.

Patterns cover:
  - Chinese mobile phone numbers
  - Chinese ID card numbers (18-digit)
  - Landline phone numbers
  - Email addresses
  - IP addresses
"""

import re

# 中国大陆手机号 (11位, 1开头)
PHONE_PATTERN = re.compile(r"1[3-9]\d{9}")

# 中国大陆身份证号 (18位) — no \b boundaries because Chinese chars are word chars
ID_CARD_PATTERN = re.compile(r"[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx]")

# 座机号码 (区号-号码) — no \b boundaries because Chinese chars are word chars
LANDLINE_PATTERN = re.compile(r"0\d{2,3}[-\s]?\d{7,8}")

# 邮箱地址
EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")

# IP地址
IP_PATTERN = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")

# QQ号
QQ_PATTERN = re.compile(r"\b[1-9]\d{4,10}\b")

# 微信号
WECHAT_PATTERN = re.compile(r"(?:微信|WeChat|wx|WX)[号]?[:：]?\s*([a-zA-Z][-_a-zA-Z0-9]{5,19})")

# 中文姓名 (2-4个汉字)
CHINESE_NAME_PATTERN = re.compile(r"[\u4e00-\u9fff]{2,4}")

# 精确地址关键词
ADDRESS_KEYWORDS_PATTERN = re.compile(
    r"(?:[\u4e00-\u9fff]{2,6}(?:省|自治区|市|区|县|镇|乡|村|街道|路|弄|号|楼|室|单元|栋|幢|层)){2,}"
)

# 病历号/住院号
MEDICAL_RECORD_PATTERN = re.compile(
    r"(?:病历号|住院号|门诊号|挂号序号)[:：\s]*([a-zA-Z0-9-]+)"
)

# 车牌号
PLATE_PATTERN = re.compile(
    r"[\u4e00-\u9fff][A-Z][A-Z0-9]{4,5}"
)

# All patterns for scanning — id_card MUST precede phone to avoid
# phone pattern (1[3-9]\d{9}) matching substrings of 18-digit ID cards.
ALL_PATTERNS: dict[str, re.Pattern] = {
    "id_card": ID_CARD_PATTERN,
    "phone": PHONE_PATTERN,
    "landline": LANDLINE_PATTERN,
    "email": EMAIL_PATTERN,
    "ip": IP_PATTERN,
    "medical_record": MEDICAL_RECORD_PATTERN,
    "plate": PLATE_PATTERN,
}
