# 千里馬 / 천리마

非公式の朝鮮放送受信・映像資料端末。AndroidのTermuxとブラウザで動作。

初回:
```sh
pkg install -y git python
git clone https://github.com/nazonoryutarou-stack/-.git ~/chollima
bash ~/chollima/start.sh
```

更新: `bash ~/chollima/update.sh`

第三者の公開中継・公開資料へのリンクを利用します。公式アプリではありません。作品ごとの権利は要確認です。
録画・自動翻訳・アプリ内更新ボタンは未実装。

## v0.6
朝鮮語題字、オリジナル翼馬章、放送識別画面、館内上映ダイアログ。YouTubeの標準埋め込みを利用（可否は配信元に依存）。視聴先3件は研究・紹介ページに掲載されているもの。動画の複製・再配信は行いません。

美術参考: https://www.eyemagazine.com/review/article/party-people
映画資料: https://guides.library.yale.edu/c.php?g=296323&p=8230712

## v0.7
映像優先の全画面上映、横画面最適化、館内上映作品を既定で表示。プルガサリを公開プレーヤーで登録。配信元で再生できるかは未確認。動画ファイルの保存・再配信は行わない。

## v0.8
アニメ第1〜32話の公開目録、前後話・最後に開いた話の記憶、番組表の手動・XMLTV取り込み、アプリ起動中の通知、日付別の公開録画登録。YouTube字幕の日本語優先指定（自動翻訳の可否は提供元次第）。Dailymotionは有効なPlayer IDを設定可能。旧共有URLの再生は保証しない。EPG自動取得・バックグラウンド通知・AI翻訳字幕は未実装。

## v0.9
韓国統一部の公開HTMLから放送実績を取得する機能、最近の公開日・ジャンル絞り込み、日付別の公開録画3件、視聴済み記録、YouTube IFrame APIによる再生状態・エラー表示。放送実績と未来のEPGは異なる。実配信・外部HTML取得は端末で要確認。テスト: `python -m unittest test_guide`。
