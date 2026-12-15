# Layout Tool 日本語ガイド

3D モデルの部品をグループ化し、分解図を作成して、アニメーションの動きを検証できます。基本機能は Python だけで動作します。

[14 秒のデモ](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/reel.mp4) · [Blender のサンプル](../demos/) · [MCP の設定](code-mode.md)

Python 3.11 以降の仮想環境を有効にして、プロジェクトのルートで次のコマンドを実行します。

```sh
python -m pip install ".[code]"
python examples/level.py
python examples/code_demo.py
python examples/mcp_demo.py examples/motor.json
```

**ランプの傘は水平を保てるか**

開始時と終了時の姿勢が同じでも、途中で傘が傾くことがあります。アームを 35° 持ち上げ、傘を逆方向に 30° 回すと、拡散板の両端の高低差が 49 フレーム中 45 フレームで許容値を超えます。逆回転を 35° にすると、全フレームで両端の高さが一致します。[検証コード](../examples/level.py)

**エージェントで動きを修正する**

部品名は翻訳せず、元の ID を使います。部品の境界ボックスとコントロールを登録したら、同じ接続で `rig_id` と新しいキーフレームを送ります。17 部品のモーターでは、同じ結果を得るための入力が 2,424 トークンから 1,207 トークンに減りました。初回登録のコストは別です。[測定条件](mcp.md#reproduce-the-context-measurement)

分解図は部品の位置関係を示すものです。移動中に部品同士が干渉しないかどうかは、別途確認してください。
