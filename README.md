# YOLO Training Image Downloader (DuckDuckGo / ddgs)

DuckDuckGo（`ddgs`）を使って、**YOLO学習用の画像をカテゴリ別に自動収集**するスクリプトです。  
`config.json` を編集するだけで、**対象物・画像の種類・枚数**を柔軟に変更できます。

---

## 特徴

- 対象物は **1か所（`base_object`）を変えるだけ**
- カテゴリ（近景・屋外など）ごとに **枚数指定**
- **途中停止 → 再実行で続きから取得**
- レート制限時は **自動で待機＆再試行**
- YOLO向けに **images/ ディレクトリ構造**で保存

---

## ディレクトリ構成

```text
train_data_YOLO/
├─ downloader.py
├─ config.json
├─ dataset_raw/
│  ├─ closeup/
│  │  └─ images/
│  ├─ fullbody/
│  │  └─ images/
│  ├─ outdoor/
│  │  └─ images/
│  └─ multiple/
│     └─ images/
└─ README.md

## Disclaimer

This tool is intended for personal, educational, and research use.
Users are responsible for complying with the terms of service of data sources
and for respecting copyright and usage rights of downloaded images.
