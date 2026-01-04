import pandas as pd
from pathlib import Path

def main():
    data_dir = Path.cwd()/'datas'
    if not data_dir.exists():
        data_dir.mkdir()
    with open("./datas/karute.txt", "r", encoding='utf8') as f:
        karute_txt = f.read()

    datas = ["0000000001", "2025/01/04", karute_txt]
    df = pd.DataFrame([datas], columns=["カルテ番号等", "_date", "カルテ内容"])
    df.to_csv(data_dir/'sample_karute.csv', index=False, encoding='cp932')

if __name__ == '__main__':
    main()