# バージョニングとリリース

このプラグインは [Semantic Versioning 2.0.0](https://semver.org/lang/ja/) に従い、
**1.0.0 以降**です。変更はプルリクエストごとに `.changelog/<PR 番号>.txt` に書き
（[.changelog/README.md](../.changelog/README.md)）、リリースのときに [CHANGELOG.md](../CHANGELOG.md) へまとめます。
タグを push すると GitHub Release ができます。

## 番号の読み方

`MAJOR.MINOR.PATCH`。1.0.0 で「以後は互換性を守る」と宣言したので、普通の SemVer として読みます。

| 上げる桁 | 意味 | 例 |
| --- | --- | --- |
| **MAJOR**（1.0 → 2.0） | **互換性のない変更**。ビルダー API の削除や引数の意味の変更、生成される図の様式の変更、既存の例やスキル手順の作り直し | `frame()` の意味を変えた、ラベルの位置を変えた |
| **MINOR**（1.0 → 1.1） | 後方互換な機能追加。新しいビルダー呼び出し、新しい例、新しい lint 検査（`W` 以上）、新しいスクリプト | `multi_az()` を足した、`build.py` を足した |
| **PATCH**（1.0.0 → 1.0.1） | 後方互換な修正。lint の誤検知、レンダリングの不具合、文言の直し、依存パッケージの更新 | ラベル幅の推定を直した、Pillow を上げた |
| **pre-release**（1.1.0-rc.1） | 試したい変更を先に配るとき。ハイフン付きのタグだけ GitHub Release で pre-release になり、Latest にはならない | リリース候補 |

互換性のない変更は `release-note:breaking-change` で書き、CHANGELOG の **互換性のない変更** に載せます。
MAJOR にした理由は `release-note:note` で書きます（節の先頭の段落になる）。

### 何を「公開 API」と数えるか

互換性を判断する対象は次の 4 つです。

1. **ビルダー API** — `scripts/awsdiagram.py` の `Diagram` の各メソッドとその引数、`C` の定数名。
   既存の生成スクリプト（利用者が `<name>.py` として持っているもの）が動かなくなる変更は互換性なし。
2. **出力** — 図の XML の構造（絶対座標、`container=0`、非圧縮）と、それを埋め込んだ `.drawio.png` の形式。
3. **様式** — `reference/style.md` の色・比率と、`layout.md` の配置手順。同じスクリプトから
   見た目の違う図が出るようになる変更は互換性なし。
4. **スキルの手順** — SKILL.md の手順と `evals.json` の構造アサーション。

スクリプト（`build.py`、`lint.py`、`render.py` ほか）のコマンドラインも含めますが、`I` レベルの lint 出力の
増減、`probe.py` の表示、ドキュメントの文言は含めません。

### 1.0.0 で何を確かめたか

1.0.0 は最初の公開版です。公開前に次を確かめています。

- `evals.json` の L2 シナリオを、まっさらなエージェント（Claude Haiku 5.5）に依頼文だけ渡して実行し、
  `check_case.py` の構造アサーションを通した（[tests/README.md](../tests/README.md)）。
- 利用者が生成スクリプトを持ち越して再生成できることを `revise-existing` のケースで確認した。

## 依存パッケージの更新

| ファイル | 役割 |
| --- | --- |
| `skills/draw/scripts/requirements.txt` | プラグインの実行時依存。**下限のみ**（`pillow>=13.0.0`）。利用者の Pillow を巻き戻さないため |
| `requirements-dev.txt` | CI とテストが入れるもの。`-r` で上を取り込み、**固定版**を置く。Dependabot が見るのはこちら |
| `.github/dependabot.yml` | `pip`（`/`）と `github-actions`（`/`）。**セキュリティ更新だけ** PR を出す設定（`open-pull-requests-limit: 0` で版数更新を止める） |
| `.github/workflows/dependabot-automerge.yml` | 毎朝 09:30 JST に、作成から 7 日以上経ち CI が通っている Dependabot の PR を squash マージする（action の更新 PR は手で） |

ワークフローの action は `actions/checkout@<コミット SHA> # v7.0.1` のようにコミット SHA で固定し、
バージョンはコメントに書きます。タグは動かせるので、SHA 固定が supply chain 対策の基本です。Dependabot は
SHA とコメントの両方を更新した PR を作ります。手で上げるときは `git ls-remote --tags https://github.com/actions/checkout`
で新しいタグの SHA を調べます。

Dependabot には **バージョン更新**（新しいリリースが出たら PR）と **セキュリティ更新**（脆弱性情報が
出たら PR）があり、このリポジトリは**セキュリティ更新だけ**を使います。バージョン更新は
`dependabot.yml` の `open-pull-requests-limit: 0` で止めてあり、同じエントリがセキュリティ更新の PR の
体裁（コミット接頭辞、まとめ方）を決めます。セキュリティ更新そのものはリポジトリの設定で、
有効化済みです（Settings → Advanced Security の「Dependabot alerts」「Dependabot security updates」）。
確認・再有効化は次のコマンド。

```bash
gh api -i repos/quadruple-o/aws-koseizu/vulnerability-alerts        # 204 なら有効
gh api repos/quadruple-o/aws-koseizu/automated-security-fixes --jq .enabled
gh api -X PUT repos/quadruple-o/aws-koseizu/vulnerability-alerts       # 再有効化
gh api -X PUT repos/quadruple-o/aws-koseizu/automated-security-fixes
```

Dependabot の PR は、作成から **7 日**経ち CI（`python -m pytest tests`、レンダリング付き）が通っていれば
`dependabot-automerge.yml` が squash マージします。7 日は見直しの猶予で、深刻な脆弱性なら
`gh pr merge <番号> --squash --delete-branch` で先にマージし、取り込みたくなければ PR を閉じます。
手動で今すぐ流すには `gh workflow run dependabot-automerge.yml -f min_age_days=0`。

このワークフローが使うトークンは `GITHUB_TOKEN` だけです（権限はワークフローの `permissions:` で与えてある）。
PAT は使いません。期限の更新が要らず、漏れて困るシークレットも置かずに済むからです。
`GITHUB_TOKEN` は Pillow などの pip の PR はマージできますが、`.github/workflows` を変更する PR（action の更新）は
「refusing to allow a GitHub App to create or update workflow」で拒否されます。そのため
**action の PR（`.github/` 以下を変える PR）は手でマージします**。7 日経って CI が通った action の PR が
あると、ワークフローはそれを飛ばし、実行結果に警告（「merge it by hand」）を残します（失敗にはしない）。
マージの前に、PR が書き込んだ新しい SHA が上流のタグの SHA と一致するかを、上の `git ls-remote --tags` で
確かめます。手でマージするのはこの確認のためでもあります。マージは `gh pr merge <番号> --squash --delete-branch` です。`gh` のトークンに `workflow` スコープが無いと
同じ理由で拒否されるので、そのときは `gh auth refresh -h github.com -s workflow` で足します。
`GITHUB_TOKEN` によるマージは main への push の `ci` を起動しません。門番は PR 側の CI です。
Pillow の更新は `render.py` と `drawio_png.py` の動作に直結するので、PR の CI アーティファクトの
PNG を 1 枚は開いて見ます。Dependabot の PR は `.changelog` のファイルを持たないので、履歴に載せる更新は
あとの PR で `.changelog/<その PR の番号>.txt` を `release-note:security` で足し、次の PATCH リリースに含めます
（下限 `pillow>=` を上げたときは `release-note:enhancement`）。

版数を上げたいときは手で行います（`requirements-dev.txt` の固定版、action の SHA とコメント）。
CI がマニフェストの検証に使う Claude Code も `ci.yml` で版を固定しています
（`npm install -g @anthropic-ai/claude-code@<版>`）。Dependabot はこれを追わないので、
`npm view @anthropic-ai/claude-code version` で新しい版を確かめて手で上げます。

描画に使う draw.io のビューワーとアイコン集も 1 つのリリースに固定しています
（`skills/draw/scripts/render.py` の `DRAWIO_VERSION` と 2 つの SHA-256）。どのマシンでも CI でも同じ画素が
出るようにするためで、ハッシュの合わないダウンロードは使いません。利用者の環境は、プラグインを更新したあと
最初に図を描くときに、新しい版のファイルをダウンロードします。

```bash
python tools/pin_viewer.py            # いまの固定が正しいか、新しい版が出ていないかを確かめる
python tools/pin_viewer.py --update   # 最新の版に上げる（版を選ぶなら --update 33.1.0）
```

`--update` は、版とハッシュを `render.py` に、増えたアイコンの名前を `reference/aws4-shapes.json` に書き込みます。
いまあるアイコンの絵が無くなる版なら、何も書かずに止まります。そのあと、表示される残りの作業をして PR を出します。
CI が新旧の両方で同梱の例を描いて比べます。例の見た目が変わる更新は様式の変更と同じ扱い（MAJOR）です。変わらなければ、
アイコンが増えるときは MINOR、増えないときは PATCH です。

この更新は、毎月 1 日に `drawio-update.yml` が行って PR を出します（`tools/viewer_pr.py`）。新しい版が無ければ何もせず、前の月の PR が
まだ開いていれば、それには触らず警告だけを残します。マージは人がします。すぐに作りたいときは `gh workflow run drawio-update.yml`。

- PR の CI は、PR の画面で **「Approve workflows to run」** を押すと始まります。`GITHUB_TOKEN` で作った PR を GitHub がそう扱うためで、
  PAT を置かない代わりの 1 手間です。ボタンが出ないときは、PR を閉じて開き直すと始まります。
- リポジトリの設定で、Actions に PR の作成を許しておきます（Settings → Actions → General → Workflow permissions の
  「Allow GitHub Actions to create and approve pull requests」）。確認は
  `gh api repos/quadruple-o/aws-koseizu/actions/permissions/workflow --jq .can_approve_pull_request_reviews`。
- アイコンの絵が無くなる版などで更新を書けないときは、ワークフローが失敗し、理由が実行結果に出ます。
- GitHub は、60 日間動きの無い公開リポジトリの定期実行を止めます。止まったら Actions の画面で有効に戻します。

## リリースの手順

1. draw.io の更新 PR が開いていれば、先に片付ける。最新の版かどうかは `python tools/pin_viewer.py` で確かめられる
   （「依存パッケージの更新」）。
2. リリース用のブランチで、まだリリースしていない変更を見て、上げる桁を決める。

   ```bash
   git fetch --tags                          # 直前のリリースのタグと比べるので要る
   python tools/changelog.py preview
   ```

3. CHANGELOG の節を作り、manifest 2 つの版を上げる。直前のタグより後に足された `.changelog/*.txt` が
   `## [x.y.z] - YYYY-MM-DD` の節になり、比較リンクも足される。`.changelog` のファイルは消さない。

   ```bash
   python tools/changelog.py release 1.1.0   # 日付は今日。変えるなら --date 2026-12-01
   ```

   できた節を読み、直したい文があれば CHANGELOG.md をここで直す（手で触るのはこの時だけ）。
   MAJOR の理由などを足すなら、リリースの PR の `.changelog/<番号>.txt` に `release-note:note` で書いてから実行する。
4. 確認する。テストにはバージョンの一致チェックが含まれる。

   ```bash
   python tools/release_notes.py            # manifest 2 つと CHANGELOG の最新節が一致するか
   AWSDIAGRAM_TEST_RENDER=1 python -m pytest tests -v
   ```

5. 同梱の例の見た目を変えたリリースでは、作例ページの画像を作り直す: `python tools/gallery.py`。
   画像は手で置かない。例の図は PR 本文の「同梱の例」の節でも確かめる。
6. コミットしてタグを打ち、push する。

   ```bash
   git commit -am "Release 1.0.0"
   git tag -a v1.0.0 -m "aws-koseizu 1.0.0"
   git push origin main --follow-tags
   ```

7. `release.yml` が `tools/release_notes.py v1.0.0` でタグ・manifest・CHANGELOG の一致を確かめ、
   CHANGELOG の該当節を本文に GitHub Release を作り、**Latest** にする（SemVer の pre-release は
   `v1.1.0-rc.1` のようなハイフン付きの版で、そのタグだけ pre-release になる）。
   利用者は `claude plugin update aws-koseizu@aws-koseizu` で更新する。

タグと manifest が食い違っているとワークフローは止まり、Release は作られません。
その場合は manifest か CHANGELOG を直して、タグを打ち直します（`git tag -d v1.0.0 && git push origin :v1.0.0`）。
