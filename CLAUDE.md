# 給 Claude Code

這裡是一個跑得動的樣本。下一步是照規格做成工具或 skill。

## 先讀

1. `spec/目的.md`
2. `spec/資料格式.md`
3. `spec/查法.md`
4. `spec/樣本結果.md`：成績和踩過的坑
5. `spec/還沒做.md`：從這裡挑下一件

## 守則

- `writing/` 管怎麼寫，`spec/` 和 `tool/` 管寫完怎麼查，兩邊不要混。`writing/原文.md` 是作者的，一個字也不改；`writing/調整版.md` 還沒定，先問作者。
- 小說的倉庫只讀。不改、不 commit、不 push。
- 程式只擺原句，不判斷合不合理。
- 這個倉庫是公開的。小說的正文、設定、名字表、手標、考題、畫出來的圖，都不能進來，commit 說明和文件裡也不要引用。`.gitignore` 只放行 `books/example/`，不要用 `git add -f`。
- `tool/` 裡不寫任何一本書的名字。跟書有關的都放 `books/書名/`。
- 一個檔案只管一件事，一件事只寫在一個地方。
- 只用 Python 標準庫。要裝東西先問。
- 考題沒過，不能把答案寫進程式。
- 文件用繁體中文，句子短。

## 改完要跑

```
python tool/exam.py
python tool/check.py
python tool/draw.py
python tool/test_dates.py
python tool/test_cards.py
python tool/test_each.py
```

例子的兩題都要擺得出來。手上有真的書，也用 `--book` 跑一次，跟改之前的結果比。
