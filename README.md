# Token Window（キーワード近傍の時刻抽出＋時間外判定）

自由記載テキストから、**特定キーワード近傍の時刻（H:MM / HH:MM）**を抽出し、**土日祝・平日時間帯**ルールで「時間外かどうか」を判定してCSVに出力するツールです。

- 形態素解析：MeCab
- 祝日判定：祝日CSV（オフライン運用）
- 入力：CSV（セル内改行を含むテキスト可）
- 出力：元CSV＋判定列を追記したCSV

## 1. できること

1. 入力CSVのテキスト列（例：カルテ内容）を正規化（全角→半角など）
2. MeCabで形態素解析しトークン化
3. ターゲットワード（例：`上部内視鏡検査`）を検出
4. ターゲットワードの「後方 window_tokens トークン以内」から最初に見つかった時刻（`9:35` など）を抽出
5. 次のルールで時間外を判定
   - 土日：時間外
   - 祝日CSVに載っている日：時間外
   - 平日：`weekday_start <= 時刻 < weekday_end` の範囲外は時間外
6. 追記列を追加してCSV出力

## 2. 入出力

### 入力CSV（例）
以下の列名が存在することを想定しています（変更可能）。

- 日付列：`_date`
- テキスト列：`カルテ内容`
- ID列：`カルテ番号等`（現状は未使用。将来ログ用途など）

### 出力CSV
元の列に加えて、以下の列が追加されます。

- `keyword_found` : `1` / `0`
- `time_found` : `1` / `0`
- `found_time` : 抽出された時刻（例：`09:35`）/ 見つからない場合は空
- `overtime` : `1` / `0`
- `overtime_reason` : `no_keyword` / `no_time` / `overtime` / `not_overtime`

## 3. 祝日CSVについて（オフライン）

祝日・休日は、プロダクト運用で使用している祝日CSVを読み込んで判定します。

CSV例（ヘッダ必須）：

- `国民の祝日・休日月日`
- `国民の祝日・休日名称`

例：

```csv
国民の祝日・休日月日,国民の祝日・休日名称
2026/1/1,元日
2026/1/12,成人の日
```

> 注意: 祝日CSVの文字コードが `cp932` の場合は、実行時に `holidays_encoding="cp932"` を指定してください（デフォルトは cp932 想定）。

## 4. セットアップ

### 必要環境
- Python 3.7+
- MeCab本体（Windowsの場合はMeCabのインストール＋辞書設定が必要）
- Pythonライブラリ
  - `mecab-python3`

例：

```bash
pip install mecab-python3
```

## 5. 実行方法

`main.py`（または実行スクリプト）で `process_csv()` を呼び出します。

例：

```python
from datetime import time
from your_module import OvertimeRule, process_csv  # ファイル名に合わせて修正

rule = OvertimeRule(weekday_start=time(8, 0), weekday_end=time(18, 0))

process_csv(
    input_csv_path="./datas/sample_karute.csv",
    output_csv_path="output.csv",
    holidays_csv_path="./config/holidays.csv",
    keyword="検査",
    window_tokens=80,
    rule=rule,
    mecab_dicdir=None,
    input_encoding="cp932",
    holidays_encoding="cp932",
)
```

## 6. パラメータ調整

### window_tokens
キーワードの後ろ、何トークンまで探索するかです。

- 小さすぎると時刻を取り逃します
- 大きすぎると別文脈の時刻を拾いやすくなります

まずは `80〜300` 程度を推奨します。

### 平日通常時間帯
`OvertimeRule(weekday_start=..., weekday_end=...)` を施設ルールに合わせて変更してください。

例：平日 9:00〜17:00 を通常時間にする

```python
rule = OvertimeRule(weekday_start=time(9, 0), weekday_end=time(17, 0))
```

## 7. Git管理について（datas/ を空フォルダで残す）

実データ（入力CSVなど）はGitにコミットしない想定です。`datas/` フォルダだけを残したい場合は、`.gitignore` と `datas/.gitkeep` を使います。

`.gitignore` 例：

```gitignore
datas/*
!datas/.gitkeep
```

## 8. 注意事項
- 本ツールはテキストの表記ゆれや記載ルールに強く依存します。実データで抽出精度を確認し、必要に応じてキーワードや抽出ロジックを調整してください。
- 個人情報を含むデータを扱う場合は、組織のルールに従って取り扱ってください。