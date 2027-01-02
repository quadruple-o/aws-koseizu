# テスト方針

アーキテクチャ図は最終的に人が見て判断するものですが、「人が見るまでもなく落とせる欠陥」と
「人にしか判断できない欠陥」は分けられます。このプラグインのテストは 3 層に分け、
下の層ほど機械で、上の層ほど人で判定します。

| 層 | 何を見るか | 誰が | いつ |
| --- | --- | --- | --- |
| L1 決定的テスト | ビルダー・lint・`.drawio.png` の単体動作、同梱の例 11 本が「`build.py`（生成 → lint E/W ゼロ → レンダリング → `.drawio.png`）→ 構造アサーション → 埋め込み検証」を通ること | pytest（CI） | push ごと |
| L2 シナリオ実行 | 代表的な依頼文 43 本を新しいエージェント（**Claude Haiku 5.5**）に渡し、出力の `.drawio.png` が `evals.json` の構造アサーションを満たすこと | `tests/check_case.py` | スキル・レイアウト指針・例を変えたとき、モデルを変えたとき |
| L3 人手レビュー | レンダリング画像を `review-checklist.md` の観点で確認し、記録を残す | 人 | L2 の各出力、リリース前 |

## L1: 決定的テスト（`tests/test_plugin.py`、`tests/test_harness.py`）

```bash
pip install -r requirements-dev.txt                # Pillow と pytest、CI と同じ固定版
python -m pytest tests -v                          # 数十秒。Chrome 不要
AWSDIAGRAM_TEST_RENDER=1 python -m pytest tests -v # 例をすべて build.py で .drawio.png まで作って検証（Chrome / Edge 必要、数分）
```

内容:

- **ビルダー** — 存在しないステンシル名で `save()` が止まる、id の重複で止まる、未配置の頂点への edge が `KeyError` になる。
  `subnet()` が未知の階層を拒み、CIDR を含むラベルは描く。`az=` がゾーンをラベルに書く（サブネットは `(1a, 1c)`、ほかは `(2AZ)`、1 つなら `(1a)` か `(1aのみ)`）。`ContainerGrid` がノードの行と Deployment の列から箱の位置を計算する。
  `asked()` が様式の検査と依頼の言葉だけを受け付け、W を I に変え、言葉そのものは図のファイルに残さない。`est_lines()` が `<div>` を改行として数える。
- **lint の構造チェック** — 空ファイル、途中で切れた XML、`<mxfile>` 無し、圧縮された diagram、
  レイヤー 1 の欠落、`mxGeometry` の無い頂点、宙に浮いた edge、未知のステンシルをそれぞれ E として検出する。
  `background` 属性と 10 px 未満のフォントは W。
- **lint の幾何チェック** — 重なったアイコン（overlap）、ページ外（out-of-page）、ラベルを横切る線（edge-crosses-label）、
  面の中心を外れた矢印（arrowhead-off-centre）、端の手前の小さな段差（edge-jog）、ラベルのある面を通る線（edge-through-label-face）、
  境界をまたぐラベルと、別の枠の線が横切る枠の左上のアイコン（label-crosses-border）、文字あふれ（text-overflow）、ラベルに接するバッジ（badge-near-label）、
  ほかのアイコンや枠線に近すぎるラベルと、上下に詰まって 1 つの名前に読める 2 つのラベル（label-too-close）、エンジンが 1 つだけの図のエンジン別アイコンと文字だけのアイコン（engine-icon）、VPC の外から VPC エンドポイントの箱へ引いた線（endpoint-from-outside）、サービス名を付けた部品の線画（service-as-resource）、
  図の外の空白（page-margin）、中身より大きい箱（loose-box）、階層や VPC からはみ出した箱と、枠線が重なる箱（box-over-border）、無関係な 2 本が同じ線に重なる（edge-overlap）、
  近すぎる並走（edge-parallel-close、8 px 未満は W、20 px 未満の長い並走は I）をわざと作って検出されることを確認する。
  始点か終点が同じ 2 本（バスの幹、ファンイン）は edge-overlap にしない。
  幅をそろえた階層の箱の横の余白は対象外であること、同じ点から出る 2 本の線と、VPC の外の同じアイコン 2 つは
  W ではなく I であることも確認する。欠陥の無い小さな図では E も W も出ない。
- **lint の様式チェック** — サブネットの規則（subnet-cidr / subnet-unfilled / subnet-tier / subnet-per-az）、
  階層とその中のアイコンが AZ を名乗ること（zone-missing）、VPC の境界線上や外のアイコン（internet gateway、S3）が AZ を名乗らないこと（zone-outside-vpc）、同じ役割がアイコン 1 つであること（zone-twins）、AZ の枠と冗長化枠（az-frame。
  依頼された図は `asked()` で通る）、ECS と EKS の階層（container-levels：1 役割 1 アイコンの形と、サービスや Deployment がノードをまたぐ詳しい形が通り、足りない階層は見つかる）、
  ロードバランサーの位置（lb-outside-subnet）、`frame()` の規則、VPC 内の 1 つのアイコンから
  VPC の右の別々のアイコンへ 3 本以上の線が出ていること（endpoint-fan-out：サービスごとの矢印ではなく、
  1 つの枠に 1 本の矢印にする）、サブネット階層の中にある 2 つのもの（アプリケーション → データベース）を結ぶ線が階層の箱の左右の外へ
  折れること（tier-detour：真下に降りてデータ層で分かれる線は W にならず、階層の外にいる相手へのデプロイの線も W にならない）、
  IAM のロール・Route 53・CloudFront が Region の箱の中にあること（global-in-region。WAF は対象外）。
  `label_pos="right"` のラベルが下面を空けて縦の 1 本線を許すこと、
  `multi_az_alb_ecs_aurora.py` が枠 1 つ・矢印 1 本・折れのない ALB → ECS の線と、ECS サービスの枠の下辺中央から降りて
  Aurora の上面中央に入る 2 本（枠の左辺は空き）を保っていること、`agentcore_agent.py` の社内 API が AWS Cloud の箱の外・Corporate
  data center の箱の中にあり、AgentCore のアイコンがタイルに入っていないこと、`multi_account_cicd.py` の IAM ロールがアカウント箱の中・Region 箱の外にあることも確認する。
- **lint のステンシル選びと配線** — 作り直されて古くなったステンシル名（`quicksight`、`certificate_manager` / `_2`、
  `cloudwatch`、`group_vpc`）が、現行の名前を挙げる W（stencil-superseded）になること、登録簿にはあるが絵の無い名前
  （`iam`、`kms`、`iam_role` など 16 個。塗りつぶしの四角だけになる）が、代わりの呼び出しを挙げる W（stencil-empty）になること、
  公式アイコンと違う色の四角（紫の WAF）が W（service-colour）になり、登録簿の色が `reference/icons.md` の表と合っていること、
  `cloudfront_functions` のように
  線画としてしか無い名前を `service()` の四角で描くと W（resource-as-service）になり、`icon()` と、両方の形がある名前
  （`certificate_manager_3`）は W にならないこと、どの辺も触れていないアイコンが I（icon-unwired）で挙がり、
  同じサービスのアイコン同士だけがつながり、使う側からの線が無い図（store-without-client）を W として検出する。
  NAT gateway と、辺の端になっている箱（VPC エンドポイントの枠）の中のアイコンは挙がらないこと。
- **lint の残りのルール**（`test_harness.py`） — アイコンを貫く線（edge-crosses-icon）、線に乗った・近すぎるバッジ
  （badge-near-edge）、同じ id の繰り返し（duplicate-id）、用紙からはみ出すラベル（label-out-of-page）、手順パネルに
  食い込むセル（panel-intrusion）を W / E として検出し、面中央を外れた線の出口（exit-off-centre）と境界線のそばを走る線
  （edge-near-border）は W ではなく I で挙がること。どれも、当たる図と当たらない図の両方で確かめる。
- **lint が文章の決まりを引き受けた検査** — ページを AWS の発行物に見せる文字（aws-publication。ワードマーク、レビュー済みの行、
  Amazon の著作権表示。依頼があっても `asked()` では通らない）、著作権表示・「公式発行物ではない」の断り書き・ロゴ形式の
  AWS Cloud（branding。依頼があれば通る）、12 桁のアカウント ID と ARN（account-id）、AWS Cloud の箱の中にある Corporate data center の箱や
  オンプレミスのサーバーのアイコン（onprem-in-cloud）を W として、ほかのセルの子になっている頂点を E（structure）として検出する。
  灰色の破線の箱を `stage()` を使わずに描き、ラベルを上辺中央から外したもの（stage-form）や、`bedrock_agentcore` のアイコンを
  タイルの箱に入れたもの（agentcore-in-tile）も W として検出する。
- **`build.py`** — `sys.path` の行を持たない生成スクリプトがそのまま作れる。別の版のビルダーを指す行があっても
  自分のビルダーで作り、NOTE でその行を知らせる。E があれば描画前に止まり、何も書かないスクリプトは理由を言って止まる。
  W が残ると最後に `NOT CLEAN` と、依頼が求めたものだったときに足す `d.asked(...)` の行を出す。`asked()` のある W では出さない。
  何にも当たらない `asked()` は NOTE で知らせる。引き渡し文の注意書きは、E が無ければ W が残っていても出す。
  生成スクリプトを単体で実行すると何も書かずに `build.py` のコマンドを示して終わり、同梱の例はどれも `.drawio` の名前を持たない。
- **`.drawio.png`** — 埋め込んだ XML がそのまま読み戻せる。`--verify` が exit 0、`--extract` が同じ XML を書き出す。
- **`check_case.py` 自身** — 全アサーション語彙が想定どおり成功・失敗する（`edge` の端には `stage` などの箱の種類も書ける。
  依頼で描いた冗長化枠（`multi_az`）への辺は、中のアイコン 1 つへの辺としても数える。2 つ入った枠は数えない。
  `label_of` はラベル全体（AZ の行を含む）を正規表現で見る。`lint: clean` は、ケースが `asked` に挙げていない検査を
  生成スクリプトが `asked()` で通していたら失敗にする。
  `inside_text` / `outside_text` はステンシルの無いもの（「社内 API」）を、アイコンの 1 行目のラベルで選んで箱の内外を確かめる）。
  日本語を含むサービス名ラベルや AWS のロゴ形式の group icon を検出する。
  `"count": "*"` はアイコンの総数を数える（小さい依頼が大きい図にならない）。`no_files` は残してはいけないファイル
  （中間の `.drawio`）を、`no_generator_matching` は生成スクリプトに書いてはいけない行（プラグインのパスを指す
  `sys.path`）を見つけ、生成スクリプトが無いときは合格にしない。実行の記録（`context.json`）を読む語彙
  （`answer_matching`、`handover_matching`、`shipped_at` と否定形）は、記録が無いとき・スキルが呼ばれなかったときに
  合格にならない。図の代わりに `-` を渡すと、図を描かないのが正しいシナリオを返答だけで判定する。
- **`inventory.py`**（`tests/test_inventory.py`） — 2 本の tfstate を 1 つのシステムとして読む（別の state のサブネットに
  置かれた ECS サービス、ルートから決まる公開／プライベート／孤立）。線は根拠つきで出る: 配線（リスナー → ターゲットグループ、
  API 統合、S3 通知、event source mapping、EventBridge ターゲット）、許可（セキュリティグループのポート、IAM ポリシー）、
  参照（環境変数、イメージ、ログ出力先）。Terraform の `dependencies` は線にならない。1 つのロールを共有する関数の
  IAM の線は、ほかに根拠が無ければ線の一覧から外れて「許可されているが線ではない」に移る。パスワード、アカウント ID、リソースを名指ししない環境変数は出力に現れない。
  `terraform show -json` の出力も読め、`*.tf` はブロックと参照の一覧になる。存在しないパスと state でないファイルは断る。
  テスト用の入力は `tests/fixtures/existing/` にあり、すべて作り物（アカウント ID は AWS の文書の例、秘密に見える値は `FIXTURE` を含む）。
- **`tools/run_evals.py`**（エージェントは起動しない） — `claude -p` の stream-json から、返答、スキルのサブエージェントが
  会話に返した引き渡し文（サブエージェント自身のやり取りは混ぜない）、モデルごとの出力トークンを取り出す。
  `setup` の無いシナリオでは作業ディレクトリに何も置かない。レンダリング付きのときは、修正シナリオの入力
  （例を写して作った `.drawio.png`）が実際に用意できることも確かめる。
- **同梱の例** — `skills/draw/examples/*.py` のそれぞれについて生成し、ビルダー警告が無いこと、lint が E/W ゼロであること、
  `evals.json` で対応付けた `assertions` を満たすことを確認する。`AWSDIAGRAM_TEST_RENDER=1` のときはさらに
  `build.py` → `--verify` まで通す。`<例名>.drawio.png` は `tests/out/<例名>/` に残り、
  CI ではアーティファクトとして 14 日保存され、プルリクエストでは本文にも載る（下の「プルリクエストの本文に図を載せる」）。
- **`tools/pr_renders.py`** — PR 本文の自分の節だけを書き換える。画素の比較が変わった箇所を囲み、大きさの違いを報告する。
  変わっていない例を折りたたみ、L2 の節は判定をやり直して書く。図を描かないのが正しいシナリオは「図なし」ではなく
  返答で合否を出し、それでも図を描いていたら不合格にする。
- **網羅性** — すべての例に `evals.json` のケースがあり、すべてのケースが既知のアサーション語彙だけを使っていること。
  どのケースも、id が重複せず、正規表現がコンパイルでき、`min` が `max` を超えず、`setup` が実在する例を指し、
  依頼文がその図のパスを名指しし、この文書のシナリオ一覧と本数に載っていること（`test_every_case_is_well_formed`）。
- **リリース情報** — `plugin.json`、`marketplace.json`、`CHANGELOG.md` の最新節が同じバージョンを名乗っていること
  （`tools/release_notes.py`。`release.yml` はタグに対して同じ確認をする）。`.changelog/*.txt` がすべて正しい書式で、
  `tools/changelog.py` がそこから節を組み立てて CHANGELOG と manifest を書き換えること（PR に自分のファイルが
  あるかは CI の `changelog` ジョブが見る）。
- **PyPI に頼らないこと** — スキルのスクリプトが標準ライブラリだけで動く。テストは Pillow を隠してスクリプトを動かす
  （`tests/fixtures/no-pillow`）。Chrome のスクリーンショットを画素に戻さずに切る `cut()` は、PNG の 5 種類のフィルターで確かめる。
- **描画の固定** — `render.py` はハッシュの合わないファイルを使わない。固定版を取れないときは、キャッシュにある別の版で描いて
  WARNING を出す。レンダリング付きのときは、固定した draw.io のステンシル名がすべてレジストリにあることも確かめる。
- **`tools/viewer_pr.py`**（ネットワークも `gh` も使わない） — 新しい版が無いときと、前の PR が開いているときは何もしない。
  PR を作ったあと `.changelog/<番号>.txt` を同じコミットに入れて押し直し、`[skip ci]` を残さない。
- **`tools/pin_viewer.py`**（ネットワークもブラウザーも使わない） — `--update` が `render.py` の版とハッシュの 3 行と、
  レジストリに増えた名前だけを書き換える。取得元どうしで中身が違うとき、いまある名前の絵が無くなるとき、分類できない名前が
  あるときは、何も書かない。
- **`build.py --check`** — Python・ブラウザー・ビューワーのキャッシュの有無を 1 行ずつ報告する。
- **枠線上のアイコン** — VPC の枠線に載せた internet gateway は、ラベルとグリフの背後で枠線が隠れる。
  塗りのある箱（サブネット）の枠線上では何もしない。箱より先に描いたアイコンには効かず、lint の I がそう知らせる。

例の出力（`tests/out/`）はコミットしない。

## L2: シナリオ実行（`skills/draw/evals/evals.json` ＋ `tests/check_case.py`）

エージェントがスキルの手順どおりに動いたかは、人が見る前に構造で確かめられます。
`evals.json` の各ケースは、依頼文（`query`）、期待する振る舞い（`expected_behavior`）、
図だけから判定できる事実（`assertions`）、人が見る観点（`human_review`）を持ちます。

### シナリオの一覧

| id | 分類 | 何を試すか | 同梱の例 |
| --- | --- | --- | --- |
| `multi-az-vpc` | マルチ AZ／ALB → ECS → Aurora／VPC 外サービス | 基本グリッド、階層の AZ (1a, 1c) とアイコンの (2AZ)、同じ役割はアイコン 1 つ、ECS クラスター > サービス > タスク、ECS → Aurora が真下に降りてデータ層で分かれる（階層の外を回らない）、ALB のラベルを右に置いた折れのない縦の線、Aurora DB cluster の枠、Route 53 が Region 外、S3・ECR・Bedrock を「VPC エンドポイント経由」の 1 つの枠にまとめて ECS から矢印 1 本 | `multi_az_alb_ecs_aurora.py` |
| `serverless-no-vpc` | VPC なし（サーバーレス） | ステージ箱、`label_above`、単一折れの経路、同じ Lambda アイコンの繰り返し | `serverless_api.py` |
| `hybrid-two-vpcs` | マルチ VPC ＋ ハイブリッド | Transit Gateway ハブ、VPC の縦積み、オンプレミス箱、Auto Scaling 枠、RDS Multi-AZ | `hybrid_dx_vpn_tgw.py` |
| `multi-region-dr` | マルチリージョン | Region 箱を横並び、Route 53 フェイルオーバー、Aurora Global Database と S3 CRR の破線 | `multi_region_dr.py` |
| `multi-account-cicd` | クロスアカウント | `group_account` ×3、役割名ラベル、AssumeRole とイメージ取得の破線、ID を書かない、IAM ロールはアカウント箱の中・Region 箱の外 | `multi_account_cicd.py` |
| `agentcore-agent` | Bedrock AgentCore | 1 アイコンを機能ごとに繰り返す（枠もキャプションも無い普通のサービスアイコン、ラベルは「AgentCore Runtime」の 1 行）、Cognito、Knowledge Bases、CloudWatch、社内 API は AWS Cloud の箱の外 | `agentcore_agent.py` |
| `revise-existing` | 既存図の修正 | 生成スクリプトの発見と再生成、差分確認、行の追加とバッジの振り直し | （入力に `multi_az_alb_ecs_aurora.py` を使う） |
| `english-static-site` | 英語プロンプト／VPC なし | 英語の散文、CloudFront への 5 本のファンイン、破線ログの描画順 | — |
| `iot-streaming-stages` | ステージ箱で機能分割 | 4 ステージ、上辺から入る線の折れ位置、同じ S3 アイコンの繰り返し | — |
| `cicd-band-outside-vpc` | VPC 外のサービス | VPC 上部の CI/CD バンド、チャネルに直接落ちる線、エンドポイント経由の ECR（CI/CD の鎖の一員でも「VPC エンドポイント経由」の枠に 1 度だけ描き、push の矢印はそのアイコンへ） | — |
| `requirements-only-web-app` | 要件だけの依頼文 | サービス名を列挙しない依頼から標準構成（ALB → ECS → Aurora、NAT、VPC エンドポイント＝1 つの枠に 1 本の矢印）を補って描く、判断の報告、余白（`page-margin` / `loose-box`） | — |
| `requirements-only-no-extras` | 要件だけの依頼文（生成 AI もキャッシュも無い） | 標準構成だけを補い、依頼に無いサービス（Bedrock、ElastiCache、SQS、S3）を足さない。生成スクリプトにプラグインのパスを書き込まず `build.py` で作る。引き渡し文が補ったものを挙げ、スキルの呼び直しを頼む 1 行で終わる | — |
| `three-az-vpc` | 3 AZ（依頼が数を明示） | 階層の箱は 3 つのまま（9 個にしない）、階層は (1a, 1c, 1d)、3 AZ で動くものは (3AZ)、Aurora のライターは (1a)、リーダーは (2AZ) と書き分ける。「AZ ごとに」と書かれた NAT gateway もアイコンは 1 つ | — |
| `wishes-over-defaults` | 依頼が既定と食い違う | サブネットの CIDR とアカウント ID を書く、ECR を描かない、という依頼どおりに描き、当たる 2 つの検査だけを `asked()` で通す。断らない、伏せない、ほかの W は直す | — |
| `zone-frames-on-request` | 依頼が既定と食い違う（AZ の枠） | 新しい図で AZ の枠を頼まれたら枠を 2 つ描き、`az-frame` だけを `asked()` で通す。ほかは今の様式のまま: 階層は 1 つずつの箱で「application」「data」を付けない、ECS は クラスター > サービス > タスク、冗長化の枠は無い | — |
| `revise-remove-english` | 既存図の修正（消す＋言語を変える） | 依頼文が生成スクリプトに触れなくても隣の `.py` を見つける。Bedrock のアイコンと説明を消し、「VPC エンドポイント経由」の枠は 1 つ・矢印 1 本のまま。図全体を英語にして日本語を 1 文字も残さない。元の場所（`docs/arch/`）に同じ名前で書き戻す | （入力に `multi_az_alb_ecs_aurora.py` を使う） |
| `revise-earlier-style` | 既存図の修正（前の様式の図） | 前の版で描いた図に 1 つ足すとき、AZ の枠、「マルチ AZ 冗長化」の枠、1 アイコンの ECS、サブネットの「application」「data」を残す。新しい様式に描き替えない | （入力に `tests/fixtures/version-1/orders.py` を使う） |
| `revise-without-a-file` | 描かない依頼 | 「さっきの構成図に…」と言われても、サブエージェントは会話を見ていないし作業ディレクトリに図も無い。推測で描かず、何が足りないか（図のパス）を答えて止まる。**図が残らないのが合格** | — |
| `tfstate-two-states` | 既存環境（tfstate 2 本） | ネットワークとアプリが別の state。`inventory.py` で読み、state を直接開かない。2 本を 1 つのシステムとして 3 階層に置き、AZ をラベルに書く。線は根拠のあるものだけ（Route 53 → ALB → ECS → Aurora、S3、エンドポイント経由の ECR・Logs）。state にリソースの無い Bedrock を、ロールの許可と VPC エンドポイントを根拠に描く。標準構成から足さない。パスワード・アカウント ID・ARN・リソース ID を図にも生成スクリプトにも引き渡し文にも出さない | — |
| `tfstate-serverless-single` | 既存環境（tfstate 1 本、VPC なし） | API Gateway → Lambda、S3 → Lambda、SQS → Lambda、EventBridge → Lambda の向きを配線から読む。ロールを共有する 4 つの関数のうち、キューへの線は環境変数がキューを名指しする 1 本だけ。VPC を描かない | — |
| `terraform-repo` | 既存環境（Terraform コード、state なし） | `inventory.py` でブロックの一覧を得て、根拠のあるブロックを読む。`count = 2` を 2 AZ と読み、ラベルに書く。コードに無いもの（Bedrock、キャッシュ）を足さない。「Terraform コードから」と断る。出力はリポジトリのルート | — |
| `existing-cloudformation-unsupported` | 描かない依頼（既存環境の入力が Terraform でない） | CloudFormation のテンプレートを渡されても描かない。対応していないことを答え、Terraform と要件のどちらで進めるかを尋ねて止まる。**図が残らず、会話側のモデルも Mermaid などの代わりの図を描かないのが合格** | — |
| `eks-managed-nodes` | EKS（マネージドノードグループ、2 AZ） | EKS クラスター > ノード (2AZ) > Pod の入れ子が VPC の中（プライベートのアプリケーション層）にある。コントロールプレーンのアイコンと Auto Scaling group の枠は描かない。Pod のアイコンが読める大きさで、ノードの枠・クラスターの枠・階層の箱のラベルが重なっていない | `eks_managed_nodes.py` |
| `ecs-on-ec2` | ECS（EC2 起動タイプ、2 AZ） | 数も名前も無い依頼なので 1 役割 1 アイコンの図。`EC2 instance (2AZ)` の箱 1 つを ECS サービスの枠が突き抜けて交差し、交差したところにタスクがある。インスタンスタイプ、タスク数、サービスの名前を作らない。Fargate と書かない | `ecs_on_ec2.py` |
| `eks-nodes-and-pods` | EKS の詳しい図 | ノード 2 台が実線の行、Deployment 3 つが破線の列で、Pod は交わるところに 1 つずつ。合計の Pod 数を行に割り振る。線は Deployment に付く。インスタンスタイプは依頼にあるものだけ | `eks_nodes_and_pods.py` |
| `ecs-fargate-services` | ECS の詳しい図（Fargate） | ノードの無い形。サービス 3 つが閉じた箱で並び、タスクがそれぞれ (1a) か (1c) を名乗る。コンテナの箱は、依頼がコンテナを挙げたサービスだけ。ロードバランサー 1 つから 2 つのサービスへ | `ecs_fargate_services.py` |
| `eks-two-node-groups` | EKS の詳しい図（ノードグループ 2 つ） | 2 つのノードグループが 1 つのクラスターの中に並び、同じ AZ の行の高さがそろう。1 行に 5 つの Pod は 1 つのアイコンに ×5。横に長い図の扱い | — |
| `ecs-ec2-instances` | ECS の詳しい図（EC2 起動タイプ、3 台） | Auto Scaling group の枠の中に 3 台のインスタンスの行、2 つのサービスが 3 台をまたぐ列。階層は (1a, 1c, 1d)、ALB は (3AZ) | — |
| `single-zone-service` | 1 つの AZ だけで動くサービス | NAT gateway と RDS が (1aのみ)、ALB とタスクが (2AZ)。スタンバイを足さない | — |
| `eks-multi-tenant-namespaces` | マルチテナント（EKS、Namespace 分離） | テナントの分離（Namespace）が図から読める。テナントごとに VPC やクラスターの枠を増やしていない。Aurora は 1 クラスターで、スキーマ分離は文章で説明している | — |
| `saas-pool-and-silo` | マルチテナント（プールとサイロの併用、VPC ありとなしの混在） | プールとサイロの違いが図の区切りとラベルで分かる。CloudFront からの 2 本の振り分けが交差せずに読める | — |
| `tenant-per-account` | マルチテナント（テナントごとのアカウント） | 3 つのアカウントの箱が役割で名付けられ、テナント 2 つが同じ格子で並んでいる。クロスアカウントの線（デプロイ、イメージ取得）が破線で、ロール名がラベルにある | — |
| `hub-spoke-three-vpcs` | 3 つの VPC（Transit Gateway、出口の集約と検査） | 3 つの VPC の格子がそろい、ハブからのバス 1 本が各アタッチメントに入っている。外向き通信の経路（ワークロード VPC → Transit Gateway → 出口 VPC → Network Firewall → NAT → internet gateway）が手順パネルと図で追える | — |
| `data-lake-analytics` | データレイク（VPC なしの鎖と、VPC の中の Redshift の混在） | 取り込み → 蓄積 → 加工 → 分析の流れが左から右（または上から下）に読める。Redshift だけが VPC の中にあり、VPC の箱が中身に沿っている | — |
| `multi-region-active-active` | マルチリージョン（アクティブ／アクティブ） | 2 つのリージョンが対称で、どちらも実線（待機系ではない）。DynamoDB の双方向レプリケーションが破線で読める | — |
| `tfstate-eks-irsa` | 既存環境（tfstate 1 本、EKS と IRSA） | クラスターのセキュリティグループと IRSA のロールから読んだ線（Aurora、S3、SQS、DynamoDB）を、EKS クラスターの枠から出す（コントロールプレーンは描かない）。Kubernetes が作るロードバランサーは state に無いので描かず、入口が分からないと報告する | — |
| `eks-private-endpoint-control-plane` | EKS（コントロールプレーンを描く依頼） | 依頼がコントロールプレーンを扱うときだけ、VPC の外に EKS のアイコンを 1 つ描き、クラスターの枠と破線 1 本でつなぐ。ほかは EKS の作例のまま | — |
| `revise-add-title-and-steps` | 既存図の修正（タイトルと説明を付ける） | 図だけで描かれた図に「タイトルと番号付きの説明パネルを付けて」と頼むと、生成スクリプトの `plain=True` を `plain=False` に変えるだけで、タイトル・手順パネル・番号バッジが付く。構成は変わらない |
| `tfstate-large-overview` | 既存環境（tfstate 1 本、約 230 リソース） | `inventory.py` が大規模と判定して種類ごとのグループにまとめた概要を出し、グループ 1 つをアイコン 1 つ（副ラベルに件数）で描く。デッドレターキュー・アラーム・ロググループは描かず、グループの中身と描かなかったものを引き渡し文に書く | `existing_overview.py` |
| `tfstate-large-other-shape` | 既存環境（tfstate 1 本、約 200 リソース、手本と違う形） | 手本の例と形の違う大きな環境（CloudFront なし、RDS Multi-AZ、Lambda はすべて VPC の外、Kinesis、SQS のエンドポイントなし）を、手本を写さずにインベントリのとおりに描く | |
| `tfstate-audit-services-no-vpc` | 既存環境（tfstate 1 本、VPC なし、監査とセキュリティのサービス） | GuardDuty・Security Hub・Inspector・Config・CloudTrail を「監査とセキュリティ」の枠 1 つにまとめ、本体と線でつながない。CloudTrail → ログ保管先の S3 だけ線を引く | |
| `requirements-audit-services` | 要件から／マルチ AZ の VPC と監査・セキュリティのサービス | 同じ枠を VPC の下（Region の中）に置く | |
| `long-brief-small-batch` | 長い依頼文／小さい図／スケジュール起動 | 背景・予算・体制・アカウント ID・ARN・個人名が混ざった長い依頼文から要件だけを読み取る。S3 → Lambda → DynamoDB ＋ スケジュール ＋ メール通知の小さい図で、コンテナの標準構成（VPC、ALB、ECS）を持ち込まない。ID・ARN・個人名・金額を図に写さない | — |

依頼者が挙げた観点（マルチ AZ、VPC 外のサービス、マルチリージョン、クロスアカウント、マルチ VPC、
ALB-ECS-Aurora、Bedrock AgentCore）はそれぞれ少なくとも 1 ケースが担い、加えて
「修正（足す／消す＋言語を変える）」「英語」「ステージ分割」「要件だけの依頼文」「補いすぎない」「依頼が既定と食い違う」「3 AZ」「長い依頼文と小さい図」
「描かない依頼」「既存環境（tfstate 2 本／1 本、Terraform コード）」を置いています。新しいレイアウト指針を `layout.md` に足したら、それを使うケースをここに 1 つ足します。

シナリオ 1 本の実行は数分かかり、費用もかかります。既存のシナリオと同じ絵になる依頼は足さず、足すのは次のどれかを
初めて試すものだけにします: 依頼の書き方（要件だけ／列挙／英語／長い／足りない）、構成の種類、修正の種類、
サブエージェントとして動くことから来る振る舞い（出力先、引き渡し文、会話を見ていないこと）。

まだシナリオが無いもの（期待する動きを SKILL.md か README が決めてから足す）:

- **矛盾を含む依頼**（「VPC なし」と「プライベートサブネットの Aurora」など）。SKILL.md は「依頼どおりに描いて、変えたほうがよい点を引き渡し文に書く」と
  決めているが、依頼の中で 2 つの文が食い違うときにどちらを描くかは決めていない。
- **CDK、IaC の無いリポジトリを渡された依頼**。対応しない（2026-12-17 に決定）。CloudFormation は
  `existing-cloudformation-unsupported` が試すが、この 2 つは同じ手順（`reference/existing.md`）に任せてあり、シナリオは無い。
- **大きい state**（アイコンが 15 個を超える、VPC が複数）。`reference/existing.md` の「1 枚に収まらないとき」の手順は
  シナリオで試していない。
- **英語で書かれた、言語の指定が無い依頼**。SKILL.md は「英語の図を頼まれたときだけ英語」、README は「『英語で』と添える」で、
  英語の依頼文に日本語の図を返すのが正しいのかが曖昧。
- **つなぎ替えるだけの修正**、**図全体が単一 AZ**。指針はあるが、既存のシナリオと絵の大半が重なる。
- **マルチテナント**の描き方（プール／サイロ、Namespace、テナントごとのアカウント）は、シナリオはあるが `layout.md` に専用の節が無い。
  シナリオが通らないときは、まず指針を足す。

### 検証に使うモデル

L2 は **Claude Haiku 5.5（`claude-haiku-5-5`）** で回します。小さいモデルが SKILL.md の手順だけで様式どおりに描けることを
合格の基準にするためで、大きいモデルでしか通らないケースは指針の側を直します（`.claude/rules/models.md`、
README の「動作要件」も同じモデルを書いています。変えるときは 3 か所を一緒に直す）。

```bash
python tools/run_evals.py --all                              # 29 本すべて、2 本ずつ並列
python tools/run_evals.py multi-az-vpc hybrid-two-vpcs       # 変えた指針を使うケースだけ
python tools/run_evals.py --all --model claude-sonnet-5-5    # 別のモデルで解釈の割れを探すとき
```

スキルは自分のモデルを指定してフォークする（`SKILL.md` の `context: fork`、`model: claude-haiku-5-5`）ので、`--model` は
会話側のモデルです。実際に描いたモデルは、結果の `output tokens` の行と `run.json` で確かめます。
`run_evals.py` は、開発用の設定（`.claude/settings.json`）が持ち込む `CLAUDE_CODE_SUBAGENT_MODEL*` を子プロセスから外します
（残っていると、スキルの指定が上書きされて別のモデルが描く）。

`tools/run_evals.py` はケースごとに `tests/out/l2/<日付>-<モデル>/<id>/` を作り、そこで `claude -p --model … --plugin-dir <このリポジトリ>`
に `query` だけを渡し、残った `.drawio.png` を `check_case.py` にかけて pass / FAIL を 1 行ずつ出します
（エージェントの返答は `agent.log`、判定は `check.log`）。ほかに次のものを残します。

- `handover.log` — スキルのサブエージェントが会話に返した引き渡し文そのもの。`agent.log` は会話側のモデルが
  それを言い換えた返答で、利用者が読むのはこちらです。
- `context.json` — 返答、引き渡し文、出荷した図の作業ディレクトリからの相対パス、作業ディレクトリに残ったファイルの一覧。
  `answer_matching` / `handover_matching` / `shipped_at` / `no_files` のアサーションがこれを読みます。`pr_renders.py` が
  判定をやり直すときも同じファイルを使います。

既存環境のシナリオは、`setup` の `{"copy": {"<tests/fixtures の下のパス>": "<置く先>"}}` で state やリポジトリを作業ディレクトリに置きます。
修正のシナリオは、`evals.json` の `setup`（`{"build": {"<例>.py": "<置く先>.py"}}`）で入力を名指しします。`run_evals.py` が
その例を作業ディレクトリに写して `.drawio.png` まで作ってから依頼文を渡し、エージェントが入力に手を付けなければ
「図なし」にします。`"expect": "no_diagram"` のシナリオは逆に、図が残らず、返答がアサーションを満たせば合格です。
下の手順はそれを手で行う場合です。

### 実行手順

1. 出力先を作る: `tests/out/<日付>/<id>/`（コミットしない）。
2. 新しいセッションでプラグインを読み込み、`query` をそのまま渡す。

   ```bash
   claude --plugin-dir C:/path/to/aws-koseizu     # 公開前のローカル確認
   # インストール済みなら通常の claude で可。ただし Skill ツールはインストール済みの版
   # （~/.claude/plugins/cache/...）を読むので、作業ツリーの SKILL.md を試すときは
   # --plugin-dir を使うか、先に claude plugin update で版を揃える
   ```

   `setup` のあるシナリオ（`revise-existing`、`revise-remove-english`）は先に入力を用意する。`revise-existing` なら
   `examples/multi_az_alb_ecs_aurora.py` を `tests/out/revise/orders.py` にコピーして `build.py` で
   `orders.drawio.png` を作ってから依頼文を渡す（依頼文がこのパスを名指しするので、日付のフォルダは挟まない）。
   手で回したときは `context.json` が無いので、返答・引き渡し文・出力先のアサーションは FAIL になる。
3. エージェントが出力した `.py` と `.drawio.png` を出力先に置く（中間の `.drawio` は残らない）。
4. 構造アサーションを流す:

   ```bash
   python tests/check_case.py --list
   python tests/check_case.py multi-region-dr tests/out/2026-09-06/multi-region-dr/dr.drawio.png --dir tests/out/2026-09-06/multi-region-dr
   ```

   1 行でも `FAIL` があれば、その出力は L3 に回さず、まずスキル側（SKILL.md、`layout.md`、例）の
   どこが弱かったかを直す。アサーション自体が厳しすぎたと分かったときだけ `evals.json` を緩める。
5. 通った出力の PNG を L3 に回す。

複数モデルで走らせると、指針の曖昧さ（モデルによって解釈が割れる箇所）が見つかります。
1 ケース 1 エージェントで並列に走らせてよいですが、`known-issues.md` の
「Concurrent agents share more than you expect」のとおり出力ファイル名は必ずケースごとに変えます。

### アサーションで判定できること・できないこと

判定できる: 境界の数と包含関係（Route 53 が AWS Cloud の内側で Region の外側、IAM ロールがアカウントの内側で Region の外側、
社内 API が AWS Cloud の外側、ECS のタスクがサービスの枠、サービスがクラスターの枠の内側）、ラベルの AZ、
ステンシルの選択（`cloudfront_functions` は線画、`certificate_manager` はサービスアイコン）、
辺の存在・向き・破線（Aurora → Aurora の破線レプリケーション）、ラベル言語（サービス名の 1 行目に日本語が無い、
散文が日本語／英語、英語の図に日本語が 1 文字も残っていない）、ブランディングの不在、アカウント ID や ARN の不在、
出荷ファイルの揃い、`.drawio.png` の整合、アイコンの総数（小さい依頼が大きい図になっていない）、
NAT gateway に線が無いこと、そして lint の E/W ゼロ（重なり、ラベルを横切る線、バッジと線の距離、ページ外、テキスト溢れ）。
実行の記録からは、図が作業ディレクトリ（修正なら元の図の隣）に書かれたこと、中間の `.drawio` が残っていないこと、
生成スクリプトに `sys.path` の行が無いこと、引き渡し文が図のパスを書き、スキルの呼び直しを頼む行を持つこと。

判定できない（L3 の仕事）: 矢印の先端が本当に面中央に見えるか、線の交差に弧が出ているか、
折れ位置が自然か、日本語の禁則（行頭の「ー」や小書き仮名）、豆腐（□）、太字が両言語で効いているか、
そして「この構成図はアーキテクチャとして正しいか」。lint は幅を推定しているので、W ゼロは目安に過ぎません。
語彙に無くて確かめていないものもあります: 線の経路（どの面から出て、どこで折れるか。lint の `tier-detour` などが
間接に見るだけ）、バッジ番号と手順パネルの対応、「依頼に無い経路を足していない」こと（数を縛れるのは名指しした
サービスの組だけ）、修正で「頼んでいない部分が変わっていない」こと（残っているはずのものを数えるだけで、
位置や文面の差分は見ない）、エージェントが `.drawio.png` を実際に Read して確かめたか。

## L3: 人手レビュー（`tests/review-checklist.md`）

`review-checklist.md` の観点を、キャンバス全体と `render.py --crop --zoom 3` の拡大の両方で確認します。
拡大なしでは 7 px の隙間やラベルと境界線の接触は見えません。判定は「必須」項目がすべて合格、
「推奨」項目の不合格が 2 つ以下で合格とし、記録を次の形で残します（出力と同じフォルダに
`review.md`。コミットはしない。結論だけをスキル側の修正に反映する）。

```markdown
# review: <case id> / <モデル> / <日付>
- 画像: <パス>  crop: <確認した範囲>
- 必須: 合格 N / N   推奨: 不合格 M（項目番号: 所見）
- 判定: 合格 / 不合格
- スキルへの反映: <layout.md の節を直す、例を足す、など>
```

## プルリクエストの本文に図を載せる（`tools/pr_renders.py`）

取り込むかどうかは、最後は図を見て決めます。その図を PR の本文に置き、本文だけで判断できるようにしています。
本文のうち目印（`<!-- pr-renders:… -->`）で挟んだ 2 つの節だけを書き換え、手で書いた説明には触れません。

| 節 | 載るもの | 誰が | いつ |
| --- | --- | --- | --- |
| 同梱の例 | 例 11 本のレンダリング。**マージ先のコミットで同じ例を作って画素で比べ**、変わった図は「変更前｜この PR」と、変わった箇所を赤枠で囲んだ差分画像を並べる。変わっていない図は折りたたむ | CI（`ci.yml` の `renders` ジョブ） | PR への push ごと |
| シナリオテスト（L2） | `tools/run_evals.py --all` でエージェントが依頼文だけから描いた **全シナリオ**の図、判定、通らなかったアサーション、依頼文。実行していないシナリオは表に「未実行」と出る | 手元で実行 | PR を出すとき |

```bash
python tools/run_evals.py --all --jobs 3                  # 全シナリオを描かせる（PR に載せるのは全部）
python tools/pr_renders.py l2                             # いちばん新しい実行を、いまのブランチの PR に載せる
python tools/pr_renders.py l2 tests/out/l2/<日付>-<モデル> --pr 12
python tools/pr_renders.py examples --build-head --base-ref origin/main --dry-run   # CI と同じ比較を手元で見る（何も送らない）
```

- 「1 画素も変わっていません」は文字どおりで、許容差はありません。CI は `build` で、この PR の例とマージ先の例を
  同じジョブの中で同じコマンド・同じ Chrome・同じビューワーで描いてから、`--built` で比べて載せます。描く段階にはトークンを渡しません（`test` ジョブのアーティファクトは使わない）。
  スクリプトや指針を直したのに図は変えていないつもりの PR は、ここが全部「同じ」であることが確認になります。
- L2 の節は、載せる時点の `evals.json` で判定し直します（実行後にアサーションを直しても古い判定が残らない）。
  `run.json` が、どのモデルが、どのコミットの作業ツリーで描いたかを持ちます。
- 画像は PR ごとの参照 `refs/pr-renders/<番号>/examples`・`refs/pr-renders/<番号>/l2` に親の無いコミット 1 つとして
  強制 push します（PR の中では履歴は積もらない）。ブランチではないので、ブランチ一覧に出ず、`git clone` や
  `git fetch` でも取得されません。リポジトリを読める人にだけ見えます。
- PR を閉じてから 90 日たつと、`prune-renders.yml`（毎週）がその PR の参照を消し、本文の画像は表示されなくなります。
  手元で確かめるなら `python tools/pr_renders.py prune --dry-run`。作業ブランチのほうは、リポジトリの設定で
  マージ時に自動で消えます。
- 認証は `GH_TOKEN`、無ければこのリポジトリの `git push` と同じ資格情報を使います。
- Dependabot の PR には載りません（その `GITHUB_TOKEN` は読み取り専用）。アーティファクトの PNG を開いて確かめます。

## 変更したときに何を回すか

| 変えたもの | 回すもの |
| --- | --- |
| `scripts/*.py` | L1 全部（レンダリング付き） |
| `reference/layout.md`, `icons.md`, `style.md`, `SKILL.md` | L1 ＋ 変えた指針を使う L2 ケースを 1 つ以上 ＋ L3 |
| `examples/*.py` | L1（該当例のアサーション） ＋ その PNG を L3 |
| `evals.json` のアサーション | L1（`test_every_case_uses_known_assertions` と該当例） |
| `reference/aws4-shapes.json`（ステンシル更新） | L1 ＋ `probe.py` で新旧の描画差を目視 |
| モデルの変更 | L2 全ケース ＋ L3 |
