import os
import csv
import pandas as pd
from datetime import datetime
from math import radians, sin, cos, sqrt, atan2
from flask import Flask, request, abort
import traceback # エラー詳細表示のため

# LINE Bot SDK V3をインポート
from linebot.v3 import (
    WebhookHandler
)
from linebot.v3.exceptions import (
    InvalidSignatureError
)
from linebot.v3.messaging import (
    Configuration,
    ApiClient,
    MessagingApi,
    MessagingApiBlob, # 画像ダウンロード(Blob)用API
    ReplyMessageRequest,
    TextMessage,
    LocationMessage,
    QuickReply,
    QuickReplyItem,
    LocationAction,
    MessageAction
)
# LINE Bot SDK V3のイベントタイプ
from linebot.v3.webhooks import (
    MessageEvent,
    TextMessageContent,
    LocationMessageContent,
    ImageMessageContent
)

# --- 設定 --------------------------------
app = Flask(__name__)

# ★★★★★ LINE Botの「鍵」が正しく入力されているか確認 ★★★★★
YOUR_CHANNEL_ACCESS_TOKEN = os.getenv('CHANNEL_ACCESS_TOKEN', 'ここにチャネルアクセストークンを入力')
YOUR_CHANNEL_SECRET = os.getenv('CHANNEL_SECRET', 'ここにチャネルシークレットを入力')
# ★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★

configuration = Configuration(access_token=YOUR_CHANNEL_ACCESS_TOKEN)
handler = WebhookHandler(YOUR_CHANNEL_SECRET)

# データベースの代わりとなるCSVファイル
DATA_FILE = 'sightings.csv'
# 画像を保存するフォルダ
IMAGE_DIR = 'static/images'
# 検索する半径 (km)
SEARCH_RADIUS_KM = 0.5  # 500m

# ユーザーの状態と一時データを保存する辞書
user_states = {}

# --- フォルダとCSV関連の関数 -------------------------

def initialize_system():
    """画像保存フォルダとCSVファイル（ヘッダー）を準備"""
    try:
        if not os.path.exists(IMAGE_DIR):
            os.makedirs(IMAGE_DIR)
        
        if not os.path.exists(DATA_FILE):
            with open(DATA_FILE, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['user_id', 'latitude', 'longitude', 'timestamp', 'features', 'image_path'])
    except Exception as e:
        print(f"★★★ 致命的エラー: 初期化に失敗しました ★★★ {e}")
        traceback.print_exc()

def save_sighting_to_csv(user_id, lat, lon, features, image_path):
    """【報告モード】CSVに保存。成功したらTrue、失敗したらFalseを返す"""
    try:
        timestamp = datetime.now().isoformat()
        with open(DATA_FILE, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([user_id, lat, lon, timestamp, features, image_path])
        print(f"CSV保存成功: {user_id}, {lat}, {features}")
        return True # 成功
    except Exception as e:
        print(f"★★★ CSV保存エラー ★★★: {e}")
        traceback.print_exc()
        return False # 失敗

# --- 地理計算の関数 -------------------------

def haversine_distance(lat1, lon1, lat2, lon2):
    R = 6371.0
    lat1_rad = radians(float(lat1))
    lon1_rad = radians(float(lon1))
    lat2_rad = radians(float(lat2))
    lon2_rad = radians(float(lon2))
    dlon = lon2_rad - lon1_rad
    dlat = lat2_rad - lat1_rad
    a = sin(dlat / 2)**2 + cos(lat1_rad) * cos(lat2_rad) * sin(dlon / 2)**2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))
    distance = R * c
    return distance

def find_nearby_sightings(user_lat, user_lon):
    results = []
    if not os.path.exists(DATA_FILE): return results
    try:
        df = pd.read_csv(DATA_FILE)
        df['latitude'] = pd.to_numeric(df['latitude'])
        df['longitude'] = pd.to_numeric(df['longitude'])
        
        for index, row in df.iterrows():
            distance = haversine_distance(user_lat, user_lon, row['latitude'], row['longitude'])
            if distance <= SEARCH_RADIUS_KM:
                sighting_time = pd.to_datetime(row['timestamp']).strftime('%Y-%m-%d %H:%M')
                features = row.get('features', '（特徴なし）')
                results.append({
                    'distance': distance,
                    'time': sighting_time,
                    'features': features
                })
        results.sort(key=lambda x: x['distance'])
        return results
    except pd.errors.EmptyDataError: return []
    except Exception as e:
        print(f"Error finding sightings: {e}")
        return []

# --- LINE Webhook ハンドラ --------------------

@app.route("/callback", methods=['POST'])
def callback():
    signature = request.headers['X-Line-Signature']
    body = request.get_data(as_text=True)
    app.logger.info("Request body: " + body)
    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        print("Invalid signature. Please check your channel secret.")
        abort(400)
    return 'OK'

# --- メッセージごとの処理 --------------------

# テキストメッセージを受け取った時の処理
@handler.add(MessageEvent, message=TextMessageContent)
def handle_text_message(event):
    text = event.message.text
    user_id = event.source.user_id
    reply_token = event.reply_token
    state_info = user_states.get(user_id, {})
    current_state = state_info.get("state")

    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)

        if text == "猫を発見":
            user_states[user_id] = {"state": "awaiting_sighting_location"}
            quick_reply = QuickReply(items=[
                QuickReplyItem(action=LocationAction(label="位置情報を送る"))
            ])
            message = TextMessage(text="猫を発見した場所の「位置情報」を送ってください。", quick_reply=quick_reply)

        elif text == "猫を探す":
            user_states[user_id] = {"state": "awaiting_search_location"}
            quick_reply = QuickReply(items=[
                QuickReplyItem(action=LocationAction(label="現在地を送る"))
            ])
            message = TextMessage(text="付近の情報を検索します。\nあなたの「現在地」を送ってください。", quick_reply=quick_reply)

        elif current_state == "awaiting_sighting_features":
            state_info["state"] = "awaiting_sighting_image"
            state_info["features"] = text
            user_states[user_id] = state_info
            quick_reply = QuickReply(items=[
                QuickReplyItem(action=MessageAction(label="なし", text="なし"))
            ])
            message = TextMessage(text="ありがとうございます。\n次に、猫の写真があれば送信してください。\nなければ「なし」と入力（またはボタンをタップ）してください。", quick_reply=quick_reply)

        elif current_state == "awaiting_sighting_image" and text == "なし":
            features = state_info.get("features", "（なし）")
            lat = state_info.get("lat")
            lon = state_info.get("lon")
            image_path = "なし"
            
            success = save_sighting_to_csv(user_id, lat, lon, features, image_path)
            
            if user_id in user_states:
                del user_states[user_id]
            
            if success:
                message = TextMessage(text="ありがとうございます。\n位置情報と特徴を登録しました。")
            else:
                message = TextMessage(text="申し訳ありません、データの保存に失敗しました。\nお手数ですが、「猫を発見」と入力して最初からやり直してください。")
        
        else:
            quick_reply = QuickReply(items=[
                QuickReplyItem(action=MessageAction(label="猫を発見", text="猫を発見")),
                QuickReplyItem(action=MessageAction(label="猫を探す", text="猫を探す"))
            ])
            message = TextMessage(
                text="ご用件は何でしょうか？\n「猫を発見」または「猫を探す」をボタンから選んでください。",
                quick_reply=quick_reply
            )

        line_bot_api.reply_message_with_http_info(
            ReplyMessageRequest(reply_token=reply_token, messages=[message])
        )

# 位置情報メッセージを受け取った時の処理
@handler.add(MessageEvent, message=LocationMessageContent)
def handle_location_message(event):
    user_id = event.source.user_id
    reply_token = event.reply_token
    latitude = event.message.latitude
    longitude = event.message.longitude
    state_info = user_states.get(user_id, {})
    current_state = state_info.get("state")
    
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)

        if current_state == "awaiting_search_location":
            # --- 【検索モード】の処理 ---
            if user_id in user_states:
                del user_states[user_id]
                
            sightings = find_nearby_sightings(latitude, longitude)
            if not sightings:
                reply_text = f"半径{SEARCH_RADIUS_KM * 1000:.0f}m以内に、登録された目撃情報はありません。"
            else:
                reply_text = f"半径{SEARCH_RADIUS_KM * 1000:.0f}m以内に、{len(sightings)}件の目撃情報があります。\n\n"
                for s in sightings[:5]:
                    reply_text += f"・{s['time']}頃\n"
                    reply_text += f"  特徴: {s['features']}\n"
            message = TextMessage(text=reply_text)

        elif current_state == "awaiting_sighting_location":
            # --- 【報告モード】位置情報を受け取った時 ---
            state_info["state"] = "awaiting_sighting_features"
            state_info["lat"] = latitude
            state_info["lon"] = longitude
            user_states[user_id] = state_info
            message = TextMessage(text="位置情報をありがとうございます。\n次に、猫の特徴をテキストで教えてください。\n（例：白猫、右耳にさくら耳、など）")

        else:
            # --- 古い報告フロー（直接位置情報を送信） ---
            success = save_sighting_to_csv(user_id, latitude, longitude, "（特徴なし）", "なし")
            
            if success:
                message = TextMessage(text="（旧）位置情報ありがとうございます！データを登録しました。\n\n（新）「猫を発見」と入力してから報告を開始すると、特徴や写真も登録できます。")
            else:
                message = TextMessage(text="申し訳ありません、データの保存に失敗しました。\nお手数ですが、「猫を発見」と入力して最初からやり直してください。")

        line_bot_api.reply_message_with_http_info(
            ReplyMessageRequest(reply_token=reply_token, messages=[message])
        )

# 画像メッセージの処理 (bytes / headers エラー修正版)
@handler.add(MessageEvent, message=ImageMessageContent)
def handle_image_message(event):
    user_id = event.source.user_id
    reply_token = event.reply_token
    message_id = event.message.id
    state_info = user_states.get(user_id, {})
    current_state = state_info.get("state")

    with ApiClient(configuration) as api_client:
        # メッセージ送信用
        line_bot_api = MessagingApi(api_client)
        # 画像ダウンロード専用のAPI(Blob)を呼び出す
        line_bot_blob_api = MessagingApiBlob(api_client)

        if current_state == "awaiting_sighting_image":
            # --- 【報告モード】写真を受け取った時 ---
            image_path = "" # エラー時に備えて初期化
            try:
                # 1. Blob APIを使ってコンテンツ(bytes)を取得
                message_content_bytes = line_bot_blob_api.get_message_content(message_id=message_id)
                
                # 2. LINE APIはHEIC/PNG等をJPGに変換するため、拡張子は.jpgで固定
                extension = '.jpg'
                        
                # 3. 画像を保存するパスを決定
                image_filename = f"{message_id}{extension}"
                image_path = os.path.join(IMAGE_DIR, image_filename)
                
                # 4. 画像をファイルに書き込み (bytesを直接書き込む)
                with open(image_path, 'wb') as f:
                    f.write(message_content_bytes)
                
                print(f"画像 '{image_path}' を保存しました。")
                
                # 5. CSVに全情報を保存
                features = state_info.get("features", "（なし）")
                lat = state_info.get("lat")
                lon = state_info.get("lon")
                
                success = save_sighting_to_csv(user_id, lat, lon, features, image_path)
                
                # 6. 状態をリセット
                if user_id in user_states:
                    del user_states[user_id]
                
                if success:
                    message = TextMessage(text="ありがとうございます！\n位置情報、特徴、写真をすべて登録しました。")
                else:
                    message = TextMessage(text="申し訳ありません、データの保存に失敗しました。\nお手数ですが、「猫を発見」と入力して最初からやり直してください。")
            
            except Exception as e:
                # 画像保存失敗、またはCSV保存失敗時の処理
                print(f"★★★ 画像処理またはCSV保存エラー ★★★: {e}")
                traceback.print_exc()
                
                if user_id in user_states:
                    del user_states[user_id]
                
                message = TextMessage(text="申し訳ありません、画像の保存またはデータの登録に失敗しました。\nお手数ですが、「猫を発見」と入力して最初からやり直してください。")

        else:
            # 報告フロー外で画像が送られてきた場合
            message = TextMessage(text="写真をありがとうございます。\n（報告の場合は、先に「猫を発見」と入力してください）")

        line_bot_api.reply_message_with_http_info(
            ReplyMessageRequest(reply_token=reply_token, messages=[message])
        )

# --- サーバー起動 ---------------------------
if __name__ == "__main__":
    initialize_system()
    
    port_str = os.environ.get("PORT", "8080")
    port = int(port_str)
    
    app.run(host='0.0.0.0', port=port)
