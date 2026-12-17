# 変更履歴の断片

プルリクエストでは `CHANGELOG.md` を編集しません。代わりに、この PR で何が変わったかを
`.changelog/<PR 番号>.txt` に書きます。リリースのときに `tools/changelog.py` がこれらを集めて
`CHANGELOG.md` の節を作ります（terraform-provider-aws と同じやり方）。

## 書き方

PR を作って番号が決まったら、その番号のファイルを足します。中身は次のブロックを 1 つ以上です。

````
```release-note:enhancement
lint: `tier-detour` が矢印の折れ点も数えるようになった。
```
````

1 つの PR に種類の違う変更があれば、ブロックを並べます。本文は利用者に向けて、何が変わったかを書きます。
2 行目以降は同じ項目の続きになります。PR へのリンクは自動で付きます。

| 種類 | CHANGELOG の見出し | 使うとき |
| --- | --- | --- |
| `note` | （見出しなし。節の先頭の段落） | MAJOR にした理由、更新のときの注意 |
| `breaking-change` | 互換性のない変更 | 既存の図やスクリプトが変わる・動かなくなる変更 |
| `feature` | 追加 | 新しい機能、新しい例、新しい lint 検査 |
| `enhancement` | 変更 | 既存の動きの改善 |
| `bug` | 修正 | 不具合の修正 |
| `security` | セキュリティ | 脆弱性への対応、依存パッケージのセキュリティ更新 |
| `none` | （載らない） | 利用者に伝えることが無い PR（CI、テスト、リポジトリの整理）。本文は空にする |

`none` も含めて、どの PR にもファイルが要ります。CI の `changelog` ジョブが確かめます（Dependabot の PR は除く）。
Dependabot の更新を履歴に載せたいときは、あとの PR でその番号のファイルを足します。

## 確かめる

```bash
python tools/changelog.py check --pr 14   # 14.txt があり、書式が正しいか（CI と同じ）
python tools/changelog.py preview         # 次のリリースの節がいまどうなるか
```

ファイルはリリース後も消しません。次のリリースは、直前のリリースのタグに無いファイルだけを集めます。
リリースの手順は [docs/versioning.md](../docs/versioning.md) にあります。
