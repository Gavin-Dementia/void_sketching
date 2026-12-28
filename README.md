# void_sketching

查小說設定用的工具。給一個名字、一章、或一段要改的話，把整本裡相關的原句擺出來。合不合理由人看。

想法來自 code_tograph：代碼看誰呼叫誰，小說看誰提到誰。

## 怎麼跑

需要 Python 3.10 以上，不用裝套件。不寫 `--book` 就用自帶的例子。

```
python tool/ask.py 查 銅鈴
python tool/ask.py 章 12
python tool/ask.py 在哪 12
python tool/ask.py 提案 books/example/proposals/還鈴.txt
python tool/check.py
python tool/exam.py
python tool/draw.py
python tool/test_dates.py
python tool/test_cards.py
```

`ask.py 改 版本` 列出從那個版本到現在改了什麼，要有兩個以上的 commit 才能跑。

用在自己的書上，加 `--book books/書名`。

## 文件夾

| 文件夾 | 管什麼 |
| --- | --- |
| `tool/` | 程式。不認得任何一本書 |
| `spec/` | 查設定的規格，寫完以後用 |
| `writing/` | 寫作的提示，寫的時候用。跟查設定是兩件事 |
| `books/` | 書的資料，一本一個文件夾。只有 `example` 會進倉庫 |
| `skill/` | 給 Claude 用的 skill，現在有挑毛病的 `check-story` |
| `out/` | 畫出來的圖，不進倉庫 |
