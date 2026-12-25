# 暮らしメモ (jp.koreainsuranceinfo.com)

日本の暮らしに役立つ制度と実用の知恵を、公的機関の公表資料で確かめてまとめる日本語ライフスタイル誌です。

- 公開URL: https://jp.koreainsuranceinfo.com
- ビルド: `python3 build.py` → `dist/` (Python 3.11+ 標準ライブラリのみ)
- Cloudflare Pages: ビルドコマンド `python3 build.py`、出力ディレクトリ `dist`
- コンテンツ: `content/site.json`、`content/posts.json`、`content/pages.json`、`static/`
- 記事の追加: `content/posts.json` に記事オブジェクトを追加してコミット・プッシュ
- 自動公開: n8n ワークフロー「🇯🇵 jp. 暮らしメモ · 毎日3本自動公開」（毎日 07:30 / 12:30 / 18:15 KST）

## カテゴリー

- お金・制度 (`money`) — ふるさと納税、新NISA、確定申告、格安SIM、電気・ガス代
- 暮らし・習慣 (`living`) — 引っ越し手続き、マイナンバーカード、睡眠、防災、日用品

## 品質ゲート (build.py)

- 本文 1,750字以上（空白含む）、`##` 見出し、FAQ セクション、公式出典、`最終確認日: YYYY-MM-DD`
- 読み時間: 空白を除いた文字数 ÷ 500字/分（切り上げ、最小1分）
- カテゴリー記事が5本未満の場合は `noindex,follow`
- 全ページ: AdSense `ca-pub-8744625866268565` 1回、GA4 `gtag` 1回、OG/Twitter 画像の絶対URL
