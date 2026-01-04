import re
TIME_RE = re.compile(r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)")

test_str_list = [
    "診察時間は9:30から18:00までです",
    "受付時間は08:00-17:30です",
    "緊急連絡先は123-456-7890です",
    "次回予約は2025/05/10 14:00です",
    "営業時間は9時から18時までです",
    "会議は3:05に始まります",
]

for test_str in test_str_list:
    matches = TIME_RE.findall(test_str)
    print(f"Input: {test_str}")
    print(f"Matched times: {matches}")