# 変更履歴

利用者から見える変更をすべてここに載せます。書式は [Keep a Changelog](https://keepachangelog.com/ja/1.1.0/)、
番号は [Semantic Versioning](https://semver.org/lang/ja/) に従います。版数の読み方、何を「公開 API」と
数えるか、リリースの手順は [docs/versioning.md](docs/versioning.md) にあります。

`## [x.y.z] - YYYY-MM-DD` の節がそのままタグ `vx.y.z` の GitHub Release 本文になります
（`.github/workflows/release.yml`）。

**このファイルは手で編集しません。** プルリクエストは `.changelog/<PR 番号>.txt` に変更を書き、リリースのときに
`python tools/changelog.py release <版>` がここに節を足します（[.changelog/README.md](.changelog/README.md)）。
まだリリースしていない変更は `python tools/changelog.py preview` で見られます。1.0.0 の節だけは手で書いたものです。

## [2.0.0] - 2026-12-31

図の様式が変わるので MAJOR です。前の版で作った生成スクリプトはそのままビルドできます。既存の図を直すときは、依頼が新しい様式を求めないかぎり、階層の名前（「application」「data」）も含めて、その図の描き方を保ちます。`az=` も `label=` も渡さない `subnet()` は前の版と同じ名前を付け、ビルドがそのことを NOTE で知らせます。

### 互換性のない変更

- マルチ AZ の図から AZ の枠と「マルチ AZ 冗長化」の枠を無くしました。サブネットは階層ごとに 1 つの箱のまま、ラベルは `Private subnet (1a, 1c)` のように AZ の名前だけを添え、「application」「data」は付けません。アイコンは動いている AZ の数（`ALB (2AZ)`）、Aurora のライターのような一員は自分の AZ（`(1a)`）、1 つの AZ だけのサービスは `(1aのみ)` と書きます。同じ役割のもの（ロードバランサー、NAT gateway、タスク）はアイコン 1 つ、役割の違うもの（Aurora のライターとリーダー）は別々のアイコンです。（[#5](https://github.com/quadruple-o/aws-koseizu/pull/5)）
- Amazon ECS をクラスター > サービス > タスク、Amazon EKS をクラスター > ノード > Pod の入れ子で描きます。EC2 起動タイプの ECS では、サービスの枠が EC2 インスタンスの箱をまたぎます。（[#5](https://github.com/quadruple-o/aws-koseizu/pull/5)）
- 依頼に描き方の希望があれば、既定の様式より優先します。サブネットの CIDR、AZ の枠、AZ ごとのアイコン、アカウント ID、AWS のロゴなども、頼まれれば描きます。生成スクリプトは `d.asked("<lint の検査>", "<依頼の言葉>")` でそれを示し、その警告は引き渡しを止めません。シークレットと、AWS の公式発行物に見せる表示は、頼まれても描きません。（[#5](https://github.com/quadruple-o/aws-koseizu/pull/5)）

### 追加

- ノード、Pod、ECS のサービスやタスク、コンテナの数や名前を依頼に書くと、1 つずつ描きます。ノードは AZ ごとの行、Deployment と ECS サービスはノードをまたぐ列です。書かなければ 1 役割 1 アイコンの図です。例を 3 つ足しました（`eks_nodes_and_pods.py`、`ecs_fargate_services.py`、`ecs_on_ec2.py`）。（[#5](https://github.com/quadruple-o/aws-koseizu/pull/5)）
- ビルダーに `ContainerGrid` を足しました。ノードと Deployment（ECS サービス）を宣言すると、すべての箱の位置を計算します。（[#5](https://github.com/quadruple-o/aws-koseizu/pull/5)）
- `subnet()`、`service()`、`icon()`、`group()`、`frame()` に `az=` を足しました。`az="1a, 1c"` と渡すと、サブネットには `(1a, 1c)`、ほかには `(2AZ)` と書きます。（[#5](https://github.com/quadruple-o/aws-koseizu/pull/5)）

### 変更

- 作例ページ: 依頼文でタイトルと説明パネルを頼んでいる 2 つの作例（マルチ AZ の ECS、Transit Gateway のハイブリッド）を、タイトル・番号バッジ・説明パネル付きの図にしました。（[#3](https://github.com/quadruple-o/aws-koseizu/pull/3)）
- lint に検査を 2 つ足しました。`gateway-off-border` は VPC の境界線から外れた internet gateway、`box-over-border` は収まるはずの枠からはみ出した箱を報告します。`label-crosses-border` は、枠の左上のアイコンを別の枠の線が横切るときも報告します。（[#5](https://github.com/quadruple-o/aws-koseizu/pull/5)）
- 作例ページの図を新しい様式で描き直し、ECS と EKS の詳しい例を 3 つ足しました。（[#6](https://github.com/quadruple-o/aws-koseizu/pull/6)）
- lint に検査を 5 つ足しました。`label-too-close` はほかのアイコンや枠線にほとんど触れているラベル、`edge-jog` は端の手前で数 px ずれて矢じりが横を向く線、`endpoint-from-outside` は VPC の外から VPC エンドポイントの枠へ引いた線、`engine-icon` は要らないエンジン別のアイコンと文字だけのアイコン、`service-as-resource` はサービス名を付けた部品の線画を報告します。（[#6](https://github.com/quadruple-o/aws-koseizu/pull/6)）
- 既存の lint の検査を広げました。`box-over-border` は外側の枠線と重なっている箱、`container-levels` は Pod の無いノードも報告します。（[#6](https://github.com/quadruple-o/aws-koseizu/pull/6)）
- 「各 AZ に追加」のような、動く場所や台数を述べた依頼は、1 アイコンで `(2AZ)` と描きます。`d.asked("zone-twins", …)` は、描き方を述べた言葉だけを受け付けます。（[#6](https://github.com/quadruple-o/aws-koseizu/pull/6)）
- 大規模な環境の概要図では、まとめたリソースの名前と、設定から読んだ図であることを、描き終えたときの説明に必ず書きます。（[#6](https://github.com/quadruple-o/aws-koseizu/pull/6)）
- Terraform のコードから描くとき、`count = 2` の Aurora はライターとリーダーに分けて描きます。VPC エンドポイントの無い環境では、同じものが呼ぶ 3 つ以上のリージョナルサービスを「リージョナルサービス」の枠にまとめ、矢印を 1 本にします。（[#6](https://github.com/quadruple-o/aws-koseizu/pull/6)）

### 修正

- 作例ページの説明パネル付きの図で、オレンジと赤のアイコンが同じ色になっていたのを直しました。（[#6](https://github.com/quadruple-o/aws-koseizu/pull/6)）

## [1.0.0] - 2026-12-18

最初の公開版です。

### 追加

- 要件から AWS 構成図を描く `draw` スキル。AWS のリファレンスアーキテクチャ図の様式で、draw.io で編集できる
  `.drawio.png` と、その生成スクリプトを渡す。描くのは Claude Haiku 5.5 のサブエージェントで、会話のコンテキストを使わない。
- いまある環境から描く: Terraform の state（1 本でも複数でも）と Terraform のコードを読み、あるものだけを描く。
  サービス間の線は、設定に根拠（配線、セキュリティグループと IAM の許可、環境変数などの参照）があるものだけを描き、
  線ごとの根拠を報告する。state は同梱の `inventory.py` が読み、パスワード、アカウント ID、ARN は図にも報告にも出ない。
- 図は既定で「図だけ」。タイトルと番号付きの説明パネルは、依頼が求めたときに付く。番号付きの説明は、どちらの場合も報告に入る。
- 大きな環境（アイコンにできるリソースが 30 個超）は概要図になる: 同じ種類のリソースを件数つきのアイコン 1 つにまとめ、
  まとめた中身と描かなかったものを報告する。
- GuardDuty、Security Hub、Inspector、Config、CloudTrail などは「監査とセキュリティ」の枠 1 つにまとめ、本体とは線でつながない。
- 図の検査（`lint.py`）と描画（`render.py`）: 重なり、ラベルを横切る線、文字あふれ、古いアイコン、様式からの逸脱を
  機械で検査し、headless Chrome で実際に描画して確かめてから渡す。
- 同梱の例 8 本: マルチ AZ の VPC、Amazon EKS、大きな既存環境の概要、サーバーレス、ハイブリッド接続、マルチリージョン DR、
  クロスアカウント CI/CD、Bedrock AgentCore。図は [docs/gallery.md](docs/gallery.md) で見られる。

[2.0.0]: https://github.com/quadruple-o/aws-koseizu/compare/v1.0.0...v2.0.0
[1.0.0]: https://github.com/quadruple-o/aws-koseizu/releases/tag/v1.0.0
