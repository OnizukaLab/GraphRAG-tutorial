# GraphRAG-tutorial

GraphRAG チュートリアル「GraphRAG: 基礎から最新動向」のスライドと、日本語ナレーション付きの説明動画です。

## スライド

- [スライドを開く（PDF）](https://onizukalab.github.io/GraphRAG-tutorial/slides/)
- [LaTeX ソース](slides/latex/)（日本語版は `main_j.tex`、LuaLaTeX を使用）

## 説明動画

| 動画 | 内容 | PDF のページ |
|---|---|---|
| [▶ graphrag_bridge_ja.mp4](https://onizukalab.github.io/GraphRAG-tutorial/videos/graphrag_bridge_ja.mp4) | GraphRAG：bridge entity を辿る | p.9 |
| [▶ hipporag_ppr_ja.mp4](https://onizukalab.github.io/GraphRAG-tutorial/videos/hipporag_ppr_ja.mp4) | HippoRAG：PPR による連想検索 | p.41 |
| [▶ gpcst_subgraph_ja.mp4](https://onizukalab.github.io/GraphRAG-tutorial/videos/gpcst_subgraph_ja.mp4) | G-PCST：賞金を集めて最小コストでつなぐ | p.14 |

ページは PDF ファイルの通し番号です。ナレーションは AI 音声合成（edge-tts、`ja-JP-NanamiNeural`）です。

## ナレーションの作成

`narration/` に、場面ごとの読み上げ文（JSON）と合成スクリプトがあります。`ffmpeg` と `pip install edge-tts` が必要です。音声なしの元動画はこのリポジトリに含めていません。

```
python narration/tts_narration_graphrag.py --video demo1.mp4 --scenes narration/demo1_bridge.json --out graphrag_bridge_ja.mp4
```
