import csv
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, date, time
from typing import Optional

from holiday_from_csv import HolidayCalendar
import MeCab

# -----------------------------
# 時刻表現（H:MM / HH:MM）の検出用（24時間表記）
# 例: "9:35", "09:35", "23:59"
#
# ポイント:
# - normalize_text() で全角コロン「：」を半角「:」に揃えた後の文字列を対象にする
# - \b（単語境界）は日本語テキスト中では期待どおりに働かないことがあるため使わない
# - 代わりに (?<!\d) と (?!\d) で「前後が数字ではない」ことを条件にし、
#   1239:351 のような数字列の一部を誤って拾うのを避ける
# -----------------------------
TIME_RE = re.compile(r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)")


# -----------------------------
# 時間外判定ルール（平日の通常時間帯）
# この範囲に入っていれば「通常時間」、外れていれば「時間外」
# 土日祝は終日「時間外」（is_overtime内で別途判定）
# -----------------------------
@dataclass
class OvertimeRule:
    weekday_start: time = time(8, 0)   # 平日 通常時間開始
    weekday_end: time = time(18, 0)    # 平日 通常時間終了（この時刻以降は時間外）


def normalize_text(s: str) -> str:
    """
    カルテ本文の表記ゆれを吸収するための正規化。
    - 全角数字/記号 → 半角に寄せる（NFKC）
    - 全角コロン "：" → 半角 ":" に統一（時刻検出のため）
    - 全角スペース → 半角スペース
    """
    s = "" if s is None else s
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("：", ":")
    s = s.replace("\u3000", " ")
    return s


def parse_date(s: str) -> date:
    """
    CSVの日付文字列を date に変換。
    よくある形式を複数許容する。
    """
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y%m%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise ValueError("Unsupported date format: {}".format(s))


def is_overtime(d: date, t: time, cal: HolidayCalendar, rule: OvertimeRule) -> bool:
    """
    「日付 d と時刻 t が時間外かどうか」を判定。
    ルール:
      - 土日: 時間外
      - 祝日CSVに載っている日: 時間外
      - 平日: rule.weekday_start <= t < rule.weekday_end の間だけ通常時間、それ以外は時間外
    """
    # 土日（Mon=0 ... Sun=6）
    if d.weekday() >= 5:
        return True

    # 祝日（外部CSVで管理している休日/祝日）
    if cal.is_holiday(d):
        return True

    # 平日：通常時間帯の外なら時間外
    return not (rule.weekday_start <= t < rule.weekday_end)


def mecab_tokenize_surfaces(text: str, tagger: MeCab.Tagger):
    """
    MeCabで形態素解析し、表層形（見た目の文字列）の配列を返す。
    例: "上部内視鏡検査開始" -> ["上部", "内視鏡", "検査", "開始"] のように分割されることがある
    """
    node = tagger.parseToNode(text)
    out = []
    while node:
        if node.surface:  # BOS/EOSノードは空文字なので除外
            out.append(node.surface)
        node = node.next
    return out


def find_keyword_positions(tokens, keyword="上部内視鏡検査"):
    """
    keyword（例: 上部内視鏡検査）が tokens 内のどこに出るかを探し、位置の配列を返す。

    重要:
      MeCabの辞書や設定によっては「上部内視鏡検査」が1トークンにならず、
      ["上部","内視鏡","検査"] のように分割されることがあるため、そのパターンも探す。
    """
    # まずは「完全一致（1トークン）」で探す
    positions = [i for i, tok in enumerate(tokens) if tok == keyword]
    if positions:
        return positions

    # 分割パターン（必要に応じて追加）
    patterns = [
        ["上部", "内視鏡", "検査"],
        ["上部", "内視鏡"],
    ]

    # patterns の連続一致を探す
    for parts in patterns:
        for i in range(len(tokens) - len(parts) + 1):
            if tokens[i:i + len(parts)] == parts:
                # 「後方nトークン」を見る基準として、パターン末尾の位置を採用
                positions.append(i + len(parts) - 1)

    return positions


def extract_time_near_keyword(tokens, keyword="上部内視鏡検査", window_tokens=80):
    """
    keyword 出現位置の「後ろ window_tokens トークン以内」から時刻(HH:MM)を探して返す。
    見つからない場合は None。

    注意:
      改行が消えていても、トークン単位で近傍（窓）を作るので判定が可能。
    """
    positions = find_keyword_positions(tokens, keyword=keyword)
    if not positions:
        return None

    pos = positions[0]
    window = tokens[pos + 1: pos + 1 + window_tokens]

    # まずは「トークンをそのまま連結」して検索（MeCabが 9 : 35 に分けても拾える）
    joined_nospace = "".join(window)
    m = TIME_RE.search(joined_nospace)
    if m:
        return "{:02d}:{:02d}".format(int(m.group(1)), int(m.group(2)))

    # 保険：トークン単体でも一応見る
    for tok in window:
        m2 = TIME_RE.search(tok)
        if m2:
            return "{:02d}:{:02d}".format(int(m2.group(1)), int(m2.group(2)))

    return None


def process_csv(
    input_csv_path: str,
    output_csv_path: str,
    holidays_csv_path: str,
    patient_id_col="カルテ番号等",  # 現状この変数はロジック内では未使用（将来ログ出し等に使える）
    date_col="_date",
    note_col="カルテ内容",
    keyword="上部内視鏡検査",
    window_tokens=80,
    rule: OvertimeRule = OvertimeRule(),
    mecab_dicdir: Optional[str] = None,
    input_encoding: str = "cp932",
    holidays_encoding: str = "cp932",
):
    """
    入力CSVを読み、各行（患者ID・日付・カルテ内容）に対して:
      1) keyword があるか
      2) keyword の後方 window_tokens 内に時刻があるか
      3) その日時が時間外か
    を判定し、結果列を追加したCSVを出力する。
    """

    # 祝日カレンダーは毎行読むと遅いので、最初に1回だけ読み込む（重要）
    cal = HolidayCalendar.from_csv(holidays_csv_path, encoding=holidays_encoding)

    # MeCab辞書パスが必要な環境なら -d を付ける
    opt = ""
    if mecab_dicdir:
        opt = "-d {}".format(mecab_dicdir)
    tagger = MeCab.Tagger(opt)

    # 入力CSV（カルテ抽出）を読む
    with open(input_csv_path, newline="", encoding=input_encoding) as f_in:
        reader = csv.DictReader(f_in)
        fieldnames = reader.fieldnames or []

        # 出力CSVに追加する列
        extra_cols = ["keyword_found", "time_found", "found_time", "overtime", "overtime_reason"]

        # 出力CSVを書き出す
        with open(output_csv_path, "w", newline="", encoding="cp932") as f_out:
            writer = csv.DictWriter(f_out, fieldnames=fieldnames + extra_cols)
            writer.writeheader()

            # 1行（1レコード）ずつ判定
            for row in reader:
                # 日付列を date に変換
                d = parse_date(row[date_col])

                # カルテ本文を正規化してからMeCab解析
                note = normalize_text(row.get(note_col, ""))
                note = note.replace(' ', '').replace('\n', '')  # 空白・改行を除去
                tokens = mecab_tokenize_surfaces(note, tagger)
                print(tokens)

                # keyword があるか？
                keyword_found = bool(find_keyword_positions(tokens, keyword=keyword))

                # keyword の後方窓から時刻を拾う
                found_time = extract_time_near_keyword(tokens, keyword=keyword, window_tokens=window_tokens)
                time_found = found_time is not None

                # 判定をできるだけ単純化：
                # - keywordがない → no_keyword
                # - 時刻がない → no_time
                # - 時刻がある → overtime / not_overtime
                if not keyword_found:
                    overtime = False
                    reason = "no_keyword"
                elif not time_found:
                    overtime = False
                    reason = "no_time"
                else:
                    hh, mm = map(int, found_time.split(":"))
                    overtime = is_overtime(d, time(hh, mm), cal, rule)
                    reason = "overtime" if overtime else "not_overtime"

                # 判定結果を列として追加して出力
                row.update({
                    "keyword_found": "1" if keyword_found else "0",
                    "time_found": "1" if time_found else "0",
                    "found_time": found_time or "",
                    "overtime": "1" if overtime else "0",
                    "overtime_reason": reason,
                })
                writer.writerow(row)


if __name__ == "__main__":
    # 施設の「平日通常時間帯」をここで設定
    rule = OvertimeRule(weekday_start=time(8, 0), weekday_end=time(18, 0))

    # 実行
    process_csv(
        input_csv_path="./datas/sample_karute.csv",
        output_csv_path="output.csv",
        holidays_csv_path="./config/holidays.csv",
        keyword="上部内視鏡検査",
        window_tokens=80000,
        rule=rule,
        mecab_dicdir=None,      # MeCab辞書パスが必要なら指定
        input_encoding="cp932", # 入力CSVの文字コード
        holidays_encoding="cp932",  # 祝日CSVの文字コード
    )