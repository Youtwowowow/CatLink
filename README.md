```markdown
# CatLink 🐈
**人と猫をつなぐ、LINE Botを活用した市民参加型IoTシステム**

CatLinkは、地域猫や迷い猫の目撃情報をLINEを通じて収集・共有するためのシステムです。
高価なGPSデバイスを猫に装着するのではなく、地域住民の「目（Human Sensing）」をセンサーとして活用することで、低コストかつ持続可能な見守りネットワークの構築を目指しています。

> **Note:** このリポジトリは、PCをサーバーとして動作させ、ngrokを用いて公開するプロトタイプ版です。

## 🚀 特徴

* **手軽な報告機能**
  * 専用アプリ不要。LINEのトーク画面から「猫を発見」ボタンを押すだけで報告開始。
  * 「位置情報」「特徴（テキスト）」「写真」を対話形式でスムーズに登録。
* **周辺情報の検索**
  * 「猫を探す」機能により、現在地から半径500m以内の目撃情報を即座に検索。
  * 直近の目撃時刻や特徴をリストアップして返信。
* **データ管理**
  * 収集したデータはCSV形式で蓄積され、分析や可視化が容易。
  * 画像データはサーバー（PC）内に自動保存され、データベースと紐付け。

## 🛠 使用技術

* **言語:** Python 3.x
* **フレームワーク:** Flask
* **API:** LINE Messaging API (SDK v3)
* **ライブラリ:** Pandas (データ操作), Math (距離計算)
* **ツール:** ngrok (ローカルトンネル)

## 📦 ディレクトリ構成

```text
CatLink/
├── app.py               # メインアプリケーション（LINE Botロジック）
├── requirements.txt     # 依存ライブラリ一覧
├── sightings.csv        # 目撃情報データベース（自動生成）
├── static/
│   └── images/          # 送信された画像の保存先
└── README.md            # 本ファイル

```

## ⚙️ セットアップ手順

このプロジェクトを手元のPCで実行するための手順です。

### 1. LINEチャネルの作成

1. [LINE Developersコンソール](https://developers.line.biz/)で新規チャネル（Messaging API）を作成します。
2. **Channel Access Token (長期)** と **Channel Secret** を取得します。

### 2. リポジトリのクローン

```bash
git clone [https://github.com/あなたのユーザー名/CatLink.git](https://github.com/あなたのユーザー名/CatLink.git)
cd CatLink

```

### 3. 依存ライブラリのインストール

```bash
pip install -r requirements.txt

```

### 4. 環境設定

`app.py` を開き、以下の部分にご自身のLINEチャネル情報を入力してください。
※ セキュリティのため、この書き換えたファイルは公開リポジトリにプッシュしないよう注意してください（または環境変数を使用してください）。

```python
# app.py 内
YOUR_CHANNEL_ACCESS_TOKEN = 'ここにアクセストークンを貼り付け'
YOUR_CHANNEL_SECRET = 'ここにシークレットを貼り付け'

```

## ▶️ 実行方法

本システムは、Flaskサーバーとngrokを同時に動作させる必要があります。

### ターミナル1：アプリケーションの起動

```bash
python3 app.py
# Windowsの場合は python app.py

```

サーバーがポート8080で起動します。

### ターミナル2：ngrokの起動

別のターミナルを開き、ngrokでポート8080を公開します。

```bash
./ngrok http 8080
# Windowsの場合は ngrok.exe http 8080

```

### LINE Developers設定

1. ngrokが発行したURL（例: `https://xxxx-xxxx.ngrok-free.app`）をコピーします。
2. LINE Developersコンソールの「Webhook URL」に以下のように入力して保存します。
`https://xxxx-xxxx.ngrok-free.app/callback`
3. 「Webhookの利用」をONにします。

## 📱 使い方

Botを友だち追加し、以下の操作を行ってください。

1. **報告モード:**
* メニューまたはテキストで「猫を発見」と送信。
* Botの指示に従い、位置情報 → 特徴 → 写真 を送信。


2. **検索モード:**
* 「猫を探す」と送信。
* 位置情報を送信すると、付近の目撃情報が返信されます。



## 📝 今後の展望

* エッジデバイス（OKdo ROCK 3C）への完全移行による24時間稼働
* データベースのSQLite/PostgreSQL化
* 収集データのヒートマップ可視化Webアプリの開発

## License

MIT License

