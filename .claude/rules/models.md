# どのモデルで作業し、どのモデルで検証するか

このリポジトリで Claude Code が作業するときの決まりです（2026-11-23 に決定）。

## 検証は Claude Haiku 5.5

スキルの検証（`tests/README.md` の L2: `skills/draw/evals/evals.json` の依頼文を新しいエージェントに渡して描かせる）は
**Claude Haiku 5.5（`claude-haiku-5-5`）** で行う。小さいモデルが SKILL.md の手順だけで様式どおりの図を描けることが
合格の基準で、上位のモデルでしか通らない指針は指針の側を直す。

```bash
python tools/run_evals.py --all                          # 既定のモデルが claude-haiku-5-5
python tools/run_evals.py multi-az-vpc hybrid-two-vpcs   # 変えた指針を使うケースだけ
```

`tools/run_evals.py` はケースごとに `claude -p --model claude-haiku-5-5 --plugin-dir .` を起動し、出力を
`tests/check_case.py` で判定する。

- Agent ツールのサブエージェントはモデルを選べない（下の設定で Sonnet に固定される）ので、検証には使わない。
  `tools/run_evals.py` が `claude -p --model` で別プロセスを起動する。
- README の「動作要件」と `tests/README.md` は、検証に使うモデルを Haiku 5.5 と書いている。検証のモデルを変えるときは
  この 3 か所（このファイル、README、`tests/README.md`）を一緒に直す。
- リリースの前に、そのリリースで変えた指針を使う L2 ケースを Haiku 5.5 で通す。通していないケースがあれば
  「検証済み」と書かない。

## 利用者の図も Haiku 5.5 のフォークが描く

`skills/draw/SKILL.md` の frontmatter（`context: fork`、`model: claude-haiku-5-5`）で、スキルは会話のモデルに関係なく
Haiku 5.5 のサブエージェントで動く。検証したモデルと利用者の図を描くモデルを同じにするため。

- `CLAUDE_CODE_SUBAGENT_MODEL` ＋ `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` はこの指定を上書きする（実機で確認）。
  下の設定がまさにそれなので、**このリポジトリから起動した `claude` ではスキルが Sonnet で動く**。
  `tools/run_evals.py` は子プロセスからこの環境変数を外している。手で試すときも `env -u` で外す。
- フォークは会話を見ない。続きの修正はスキルを呼び直してもらう必要があり、SKILL.md の説明と引き渡し文の最後の 1 行が
  それを頼んでいる。この 2 か所を消すと、会話側のモデルが生成スクリプトを自分で直してしまう（実機で確認）。

## 描き直しはサブエージェント（Claude Sonnet 5.5）

同梱の例の描き直しや、様式の変更をリポジトリ全体に反映する作業のように、メインのセッションのコンテキストを
大きく使う作業はサブエージェントに任せる。`.claude/settings.json` がサブエージェントのモデルを
`claude-sonnet-5-5` に固定している。

- 描いたエージェントとは別のエージェントが `tests/review-checklist.md` でレビューする。
- サブエージェントには作業ツリーの `skills/draw/SKILL.md` を読ませる（Skill ツールはインストール済みの版を読む）。
