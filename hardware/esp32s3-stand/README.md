# ESP32-S3 用スタンド（アンテナ上向き）

Wi-Fi CSI の送信機に使っている ESP32-S3 ボードを、**アンテナを上に向けて**机に
立てるためのスタンドです。下辺の USB-C 2 口は塞がず、ケーブルを挿したまま置けます。

![preview](preview.png)

- 対象ボード: **27.94 mm 幅 × 57.15 mm 奥行き**の ESP32-S3（手元の 2 台）
- 出力: `stand.stl`（印刷用）、`stand.py`（寸法を変えて再生成するスクリプト）

## 形状

- ベース板 **55.9 × 50.0 × 4.0 mm**（角 R3）
- 左右 2 本のポストが基板の**左右の縁を挟む**（面を覆うのは片側 4 mm ずつ）
- ポストの上端は **卓上 38 mm**。基板の上端は **75.2 mm** なので、**上 37 mm は完全に自由**（アンテナ部 5.3 mm 幅は何にも触れない）
- 基板の下端は**卓上 18 mm**。USB-C プラグを挿す空間を確保
- ベースの前中央を**切り欠き**（X 7〜20.9 mm、前後 -9〜18 mm）してあるので、ケーブルは真下に逃がせる
- 基板の落下防止の座面（4 mm 幅の棚）は左右の縁のみ。USB-C ポートはその間に来る
- 背面に**アンテナ用の壁**（20 mm 幅 × 5 mm 厚 × 高さ 45 mm）。卓上 **40 mm** の位置に
  **Ø6.4 mm の横穴**が貫通している
- ホイップは**L 字（直角）コネクタ**なので、コネクタ軸を水平にすると 90° の屈曲で
  ホイップが**真上**に立つ。軸を水平にできるよう、穴は「縦穴の棚」ではなく**壁の横穴**にしてある
- バルクヘッドは手前（基板側）から差し込み、**ナットは壁の手前**で締める。u.FL ケーブルも
  同じ側に出るので、基板の u.FL まで無理なく届く。ホイップは壁の奥に立ち、基板の PCB と
  干渉しない
- 壁の根元には**補強の三角リブ**（前側 10 × 14 mm）

## 寸法と公差

| 項目 | 値 | 備考 |
|------|-----|------|
| 基板幅 | 27.94 mm | スロット幅は +0.4 mm |
| 基板高さ | 57.15 mm | |
| 基板厚 | **1.6 mm（仮定）** | 実測して違えば `BOARD_T` を変更 |
| スロット幅 | 2.10 mm | 基板厚 + 0.5 mm（片側 0.25 mm の余裕） |
| 座面高さ | 18 mm | USB-C プラグの空間 |
| ポスト上端 | 38 mm | アンテナ領域を空ける |
| アンテナ穴 | Ø6.4 mm 横穴、卓上 40 mm | SMA / RP-SMA のねじ径は 6.35 mm。**実測が 5.3 mm なら 5.4 に** |
| 壁 | 20 × 5 × 45 mm | ナットは壁の手前（基板側） |
| 全体外形 | 55.9 × 50.0 × 45.0 mm | ホイップ込みの高さは約 148 mm |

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
4. u.FL ケーブルの SMA 側を壁の横穴に**手前から**通し、手前側でナットを締める
5. ホイップを奥側にねじ込み、L 字部分を回して**真上**を向ける

ホイップ（全長 10.8 cm、L 字の付け根から上）は壁の奥に立ちます。倒れやすさが気になる
場合は `BASE_BACK`（ベースの後ろ側の張り出し）を増やしてください。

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
away underneath them for the cables. A wall at the back carries a 6.4 mm
horizontal hole 40 mm above the table for the SMA bulkhead of the external
antenna; the whip has a right-angle base, so a horizontal hole is what makes
it stand upright, with the nut and the pigtail on the board side. Slot is board thickness
+ 0.5 mm (1.6 mm assumed). Print flat on the base, no supports. Regenerate
with `uv run --with cadquery --with cairosvg --with pillow python stand.py`.
