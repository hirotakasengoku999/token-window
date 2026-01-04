import csv
from dataclasses import dataclass
from datetime import datetime, date
from typing import Set, Optional

def parse_holiday_date(s: str) -> date:
    """
    例: '2026/1/1' のようにゼロ埋めされていない月日も来る前提でパース。
    """
    s = s.strip()
    for fmt in ("%Y/%m/%d", "%Y-%m-%d", "%Y/%m/%d", "%Y%m%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    # 1桁月/日を含む '2026/1/1' は上の %m %d で普通に通ります（ゼロ埋め不要）
    raise ValueError(f"Unsupported holiday date format: {s}")

@dataclass(frozen=True)
class HolidayCalendar:
    holidays: Set[date]

    @classmethod
    def from_csv(
        cls,
        csv_path: str,
        date_col: str = "国民の祝日・休日月日",
        encoding: str = "utf-8",
    ) -> "HolidayCalendar":
        holidays: Set[date] = set()
        with open(csv_path, newline="", encoding=encoding) as f:
            reader = csv.DictReader(f)
            if date_col not in (reader.fieldnames or []):
                raise ValueError(f"date_col '{date_col}' not found. columns={reader.fieldnames}")

            for row in reader:
                if not row.get(date_col):
                    continue
                holidays.add(parse_holiday_date(row[date_col]))
        return cls(holidays=holidays)

    def is_holiday(self, d: date) -> bool:
        return d in self.holidays

if __name__ == '__main__':
    # テストコード
    cal = HolidayCalendar.from_csv("config/holidays.csv", encoding="cp932")
    test_dates = [
        date(2025, 1, 1),  # 元日
        date(2025, 2, 11), # 建国記念の日
        date(2025, 3, 21), # 春分の日
        date(2025, 4, 29), # 昭和の日
        date(2025, 5, 3),  # 憲法記念日
        date(2025, 7, 21), # 海の日
        date(2025, 9, 15), # 敬老の日
        date(2025, 10, 13),# 体育の日
        date(2025, 11, 3), # 文化の日
        date(2025, 12, 23),# 天皇誕生日
    ]
    for d in test_dates:
        print(f"{d}: {cal.is_holiday(d)}")