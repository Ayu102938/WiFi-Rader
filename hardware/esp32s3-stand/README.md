# ESP32-S3 用スタンド（アンテナ上向き）

Wi-Fi CSI の送信機に使っている ESP32-S3 ボードを、**アンテナを上に向けて**机に
立てるためのスタンドです。下辺の USB-C 2 口は塞がず、ケーブルを挿したまま置けます。

![preview](preview.png)

- 対象ボード: **27.94 mm 幅 × 57.15 mm 奥行き**の ESP32-S3（手元の 2 台）
- 出力: `stand.stl`（印刷用）、`stand.py`（寸法を変えて再生成するスクリプト）

## 形状

- ベース板 **55.9 × 46.0 × 4.0 mm**（角 R3）
- 左右 2 本のポストが基板の**左右の縁を挟む**（面を覆うのは片側 4 mm ずつ）
- ポストの上端は **卓上 38 mm**。基板の上端は **75.2 mm** なので、**上 37 mm は完全に自由**（アンテナ部 5.3 mm 幅は何にも触れない）
- 基板の下端は**卓上 18 mm**。USB-C プラグを挿す空間を確保
- ベースの前中央を**切り欠き**（X 7〜20.9 mm、前後 -9〜18 mm）してあるので、ケーブルは真下に逃がせる
- 基板の落下防止の座面（4 mm 幅の棚）は左右の縁のみ。USB-C ポートはその間に来る
- 背面に**アンテナマスト**: 卓上 22 mm の高さに 16 × 16 mm の棚があり、中央に **Ø6.5 mm** の縦穴。
  SMA / RP-SMA のバルクヘッドコネクタを通して裏からナットで固定すると、ホイップが真上に立つ。
  棚の下は 9 mm 径 × 6 mm の空間が空いていて、ナットを横から入れられる

## 寸法と公差

| 項目 | 値 | 備考 |
|------|-----|------|
| 基板幅 | 27.94 mm | スロット幅は +0.4 mm |
| 基板高さ | 57.15 mm | |
| 基板厚 | **1.6 mm（仮定）** | 実測して違えば `BOARD_T` を変更 |
| スロット幅 | 2.10 mm | 基板厚 + 0.5 mm（片側 0.25 mm の余裕） |
| 座面高さ | 18 mm | USB-C プラグの空間 |
| ポスト上端 | 38 mm | アンテナ領域を空ける |
| アンテナ穴 | Ø6.5 mm | SMA / RP-SMA のバルクヘッド（ねじ径 6.35 mm）。緩い場合は 6.35 に |
| 棚の上面 | 卓上 22 mm | 下のナット用に 9 mm 径 × 6 mm の空間 |
| 全体外形 | 55.9 × 50.0 × 38.0 mm | |

基板厚はノギスで測ってください。1.6 mm が一般的ですが、コネクタ実装や
フレックス基板だと変わります。**きつい場合は `SLOT_CLEAR` を 0.6〜0.8 に**、
緩い場合は 0.3 に下げてください。

## 印刷

- 素材: PLA か PETG
- レイヤー: 0.2 mm、壁 3 周、インフィル 15〜20%
- **サポート不要**（スロットは縦方向の溝で、オーバーハングなし）
- 向き: ベース板を下にしてそのままスライス
- 収縮を見込むなら、印刷後にスロットを軽くヤスリで慣らす

## 組み立て

1. 基板を上からスロットに差し込む（入り口は 2.5 mm の面取り付き）
2. 下端が座面に当たるまで落とす
3. USB-C ケーブルを下から差す
4. u.FL ケーブルの SMA 側をマストの穴に通し、裏からナットで固定する
5. ホイップアンテナを上向きに取り付ける

アンテナを立てても倒れにくいよう、ベースは後ろに 34 mm 張り出しています。長く重い
ホイップを使う場合は `BASE_BACK` を増やしてください。

緩い場合は、基板の裏に薄いテープを 1〜2 枚貼ると安定します。

## 寸法を変えて作り直す

`stand.py` 冒頭のパラメータを編集して再生成します（CadQuery が必要）。

```bash
# STL と preview.png を生成
uv run --with cadquery --with cairosvg --with pillow python hardware/esp32s3-stand/stand.py
```

基板が違うサイズのときは `BOARD_W` / `BOARD_H` / `BOARD_T` を変えるだけで、
ポスト位置・座面・ケーブル逃げは自動で追従します。

## English

A parametric desk stand for the ESP32-S3 boards used as CSI transmitters
(27.94 x 57.15 mm). The board stands upright with the antenna up: the two
side posts grip its edges, the top 37 mm stay free, the bottom edge sits
18 mm above the table so both USB-C ports stay usable, and the base is cut
away underneath them for the cables. A mast at the back carries a 6.5 mm
vertical hole for the SMA bulkhead of the external antenna, with room for
the nut underneath, so the whip stands straight up. Slot is board thickness
+ 0.5 mm (1.6 mm assumed). Print flat on the base, no supports. Regenerate
with `uv run --with cadquery --with cairosvg --with pillow python stand.py`.
