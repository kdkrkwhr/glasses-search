# glasses-search

[English](../README.md) | [한국어](README.ko.md) | **日本語** | [简体中文](README.zh-CN.md) | [Español](README.es.md) | [Português (Brasil)](README.pt-BR.md)

ウェブサイトが公開したページの要約を、**横32マス × 縦8行のスマートグラス用シミュレーター**で読めます。ページのURLを入力すると、タイトル、要約、出典、発信元が情報を確認した日付が表示されます。AIモデルを使わずにローカルで動作します。

現在はターミナルとデスクトップで試せる実験版（MVP）です。[DeviceAdapter](../glasses/display.py) は画面の内容を1フレームずつ機器に渡すためのインターフェースです。実機やSDKとの接続、動作確認はまだ行っていません。

## オフラインで試す

リポジトリのルートで次のコマンドを実行してください。Pythonの標準ライブラリだけを使用し、Python 3.13で動作を確認しています。[架空の3サイト](../glasses/samples.py)の例はインターネット接続なしで試せます。

```sh
python -B -m glasses --demo library
python -B -m glasses --demo trail
python -B -m glasses --demo museum --size 24x6
```

図書館の例には確認日があります。散策路の例には確認日がないため、`확인일 미상`（確認日不明）と表示されます。

Tkとグラフィカルなデスクトップ環境が使える場合は、次のコマンドでシミュレーターを開けます。

```sh
python -B -m glasses
```

画面の表示言語は韓国語です。公開HTTPSページのURLを貼り付けて **읽기**（読み込む）を押します。**복사**（コピー）でページや出典のURL全体をコピーできます。ターミナルでは `python -B -m glasses "PAGE_URL"` の `PAGE_URL` をページのURLに置き換えてください。

- 画面サイズは `24x6`、`32x8`（既定）、`40x10` から選べます。**요약**（要約）の矢印または Page Up/Down で要約の続きを読み、**출처**（出典）の矢印または Alt + ←/→ で出典だけを切り替えます。**반투명 창** で半透明のプレビューを開き、Esc で閉じます。
- **최근 저장본** でオンラインでの読み込みに最後に成功した1件をメモリから再表示できます。アプリを閉じると消えます。保存内容の横に表示される時刻は取得時刻です。新しい読み込みに失敗するとエラーが表示されます。
- Windows では **화면 낭독** で現在の画面を読み上げます。**음성 명령** を押したときだけマイクで音声コマンドを1回受け付けます。どちらも Windows のローカル音声機能を使います。認識には韓国語または米国英語の認識エンジンが必要です。英語では `next`、`previous`、`next source`、`previous source`、`read` が使えます。

## 公開ページの接続確認

```sh
python -B -m glasses --check https://moatownmap.com/ https://moatownmap.com/qa.html
```

[確認コマンド](../glasses/check.py)は実際に通信します。入力順に各URLのHTTPステータス、所要時間（ミリ秒）、結果を1行ずつJSONで出力します。1件でも失敗すると終了コードは1です。博物館の例は独立した[HTMLページ](../examples/museum/index.html)と[JSONブリーフ](../examples/museum/guide.json)で構成されています。公開する場合はJSON内の `https://museum.example/` を実際のページの正規URLに置き換えてください。

## サイトでブリーフを公開する

「AIコンテキストブリーフ」は仮称です。[v1リーダー](../glasses/brief.py) が対応する形式は実験的な取り決めであり、公認の標準規格として扱うものではありません。リーダーは最初に受け取ったHTMLの `<head>` から、ブリーフを明示するリンクを1つ探します。JavaScriptの実行やファイルパスの推測は行いません。

```html
<link rel="canonical" href="https://books.example/visit/hours">
<link id="context-brief" rel="alternate" type="application/json" href="/notes/open.json">
```

この架空のサイトでは、`/notes/open.json` がUTF-8の `application/json` を返します。

```json
{
  "version": 1,
  "page_url": "https://books.example/visit/hours",
  "type": "library",
  "title": "月あかり図書館",
  "summary": "平日は午後9時まで開館しています。返却ポストは正面入口の右側にあります。",
  "source_url": "https://books.example/guide#hours",
  "checked_on": "2026-12-18"
}
```

`version` は整数の `1` にします。`page_url` はHTMLの正規URL（canonical）と一致させます。正規URLの指定がなければ、リダイレクト後のページURLと照合します。`type`、`title`、`summary` には空でない文字列が必要です。サイト独自の種類を定義できます。`source_url` と `checked_on` は省略できます。

## 表示の見方

- 出典ごとにその項目の確認日（`YYYY-MM-DD`）を表示します。欠けている値は不明と表示します。確認日が未来の場合や確認から30日を超えた場合、収録範囲が一部に限られる場合は注意を促します。内容の真偽を独自に検証する機能はありません。
- `snapshot_date` はデータの基準日です。確認日には、事業段階なら `stage.checked_on`、ニュースなら各記事の `verified_on`、Q&Aなら各トピックの `checked_on` を使います。
- ブリーフなし、未対応のバージョン、不正なデータ、ページの不一致、リクエストの拒否、通信障害を区別して表示します。

## 通信の制限とテスト

[HTTPクライアント](../glasses/transport.py) は公開HTTPSサイトのポート443にのみ接続します。ブリーフのリンクとリダイレクト先は同一オリジンに限ります。出典は別サイトでも構いません。出典のURLには自動でアクセスしません。タイムアウトは1リクエストにつき8秒、リダイレクトはリソースごとに最大3回です。応答は非圧縮のUTF-8に限り、上限はHTMLが512 KiB、JSONが64 KiBです。

```sh
python -B -m unittest discover -s tests -v
```

オフラインテストでは[リンクの検出と検証](../tests/test_brief.py)、[モアタウンの5種類のブリーフ](../tests/test_moatown.py)、[通信制限](../tests/test_transport.py)、[画面のレイアウトと操作](../tests/test_display.py)を確認します。Tkまたはグラフィカルな表示環境がない場合は、Tkのテストをスキップします。
