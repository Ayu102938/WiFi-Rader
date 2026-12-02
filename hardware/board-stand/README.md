# ESP32 ボード用スタンド（S3 / WROOM）

Wi-Fi CSI の送信機に使っている 2 種類のボードを、**アンテナを上に向けて**机に
立てるためのスタンドです。どちらも USB ケーブルを挿したまま置けます。

| ボード | プロファイル | STL | 3MF | プレビュー |
|---|---|---|---|---|
| ESP32-S3（27.94 × 57.15 mm、u.FL 外部アンテナ） | `s3` | `s3.stl` | `s3.3mf` | `s3-preview.png` |
| ESP32-WROOM（27.9 × 48.2 mm、ピンヘッダ付き） | `wroom` | `wroom.stl` | `wroom.3mf` | `wroom-preview.png` |

### S3 はアンテナ台（マスト）版

S3 は**背面のマストに SMA バルクヘッドを立てる版**（`s3.stl`）を印刷しています。
基板を**上下逆（基板のアンテナ側が下、Type-C が上）**にセットすると、ケーブルが
上向きに出て扱いやすいためです。

- 外部ホイップは背面のマストの棚（縦穴 Ø6.5 mm、上面 卓上 22 mm）に固定して真上に立てる
- Type-C は上を向くので、プラグ用の逃げは不要。ポスト上端は卓上 38 mm
- スロットは幅 +0.4 mm / 厚み +0.5 mm の初期値のまま（印刷して問題なかった値）

棚は**背壁と左右の側壁**で受けています。以前は背壁（厚さ 3 mm）だけから 13 mm
張り出していたため、サポートなしでは最初の層が垂れました。いまは左右の壁が棚の両端を
支えるので、張り出しは壁と壁の間の **10 mm の橋渡し**になり、中央は Ø6.5 mm の穴で
抜けています。バルクヘッドのナットは前面の開口から差し込んで締めます。

`stand.py` が唯一のソースです。寸法を変えて再生成できます。

**3MF はそのままスライサーに読み込めます**（Bambu Studio / OrcaSlicer / PrusaSlicer など）。
中身はメッシュ＋単位（millimeter）だけで、印刷設定やサポート設定は含みません。
スライサー側で 0.2 mm レイヤー・壁 3 周・インフィル 15〜20% を選んでください。
底面が Z=0、ベース板を下にした向きで入っているので、回転は不要です。

```bash
uv run --with cadquery --with cairosvg --with pillow python hardware/board-stand/stand.py s3
uv run --with cadquery --with cairosvg --with pillow python hardware/board-stand/stand.py wroom
```

## S3 用（`s3.stl`）

![s3](s3-preview.png)

- ベース **55.9 × 50.0 × 4.0 mm**（角 R3）
- 左右 2 本のポストが基板の**左右の縁を挟む**（面を覆うのは片側 4 mm ずつ）
- ポスト上端は卓上 **38 mm**、基板上端は **75.2 mm** → **上 37 mm は完全に自由**
- 基板下端は卓上 **18 mm**。基板は**上下逆**に入れるので USB-C 2 口は上を向く
- ベース前中央を切り欠き、ケーブルを真下に逃がせる
- 背面の**マスト**: 背壁 3 mm ＋ 左右の側壁 3 mm の上に棚 **16 × 16 × 4 mm**
  （上面 卓上 22 mm）、中央に **Ø6.5 mm の縦穴**。ホイップは真上に立つ
- 棚の下は**三方（背・左・右）で支えられ、前面は開口**。バルクヘッドのナットは
  前面から差し込んで締める

マストの寸法（`stand.py` の `mast_*`）:

| 項目 | 値 |
|---|---|
| 棚 | 16 × 16 mm、厚さ 4 mm、上面 卓上 22 mm |
| 穴 | Ø6.5 mm（`mast_hole_d`）。SMA ねじは 6.35 mm |
| 背壁 / 側壁 | 3 mm / 3 mm |
| 壁に囲まれた開口 | 幅 10 mm × 奥行 13 mm、前面開放 |
| ナットの差し込み | 前面から棚の下へ。Ø9.2 mm のナットで干渉 0 を確認済み |

寸法の要点:

| 項目 | 値 |
|---|---|
| スロット幅 | 2.10 mm（基板厚 1.6 + 0.5） |
| スロット入り口 | 2.5 mm の面取り |
| アンテナ穴 | Ø6.5 mm（SMA ねじ 6.35 mm）。実測が 5.3 mm なら `mast_hole_d=5.4` |

## WROOM 用（`wroom.stl`）

![wroom](wroom-preview.png)

WROOM はピンヘッダで厚く、しかもヘッダが**長辺に沿っている**ため、S3 のように
縁を挟む方式が使えません（挟むとピンに当たる）。そこで**下端をソケットで受ける**形に
しています。

- ソケット内寸 **28.7 × 21.9 mm**（基板 27.9 幅、ヘッダ込み厚 21.1 + 余裕 0.8）
- 基板の下端は卓上 **18 mm**。座面と前面リップは**幅 24 mm にわたって開口**していて、
  Type-C プラグの胴体（約 13 mm）が通る。ベース側は幅 12.4 mm の切り欠きから前へ抜ける
- ソケットは**10° 後ろに傾斜**。基板は背後の壁にもたれるので、前へ倒れない
- 前面の**リップ**（高さ 12 mm）が基板の前滑りを止める。ピンには触れない
- 側面・背面の壁は卓上 42 mm まで。基板上端は 66.2 mm なので、モジュールは壁より上に出る
- 背面に S3 と**同じアンテナ用の壁**（20 × 5 × 高さ 45 mm、卓上 40 mm に **Ø6.4 mm の横穴**）。
  ソケットが 10° 傾くので、壁は**ソケットの後端から 8 mm 離して**ある（u.FL ケーブルと
  フランジが入る余地）。ナットとホイップは壁の奥側（ソケットと反対側）
- ベースは **55.7 × 66.0 × 4.0 mm**。座面と同じ **24 mm 幅の開口**を、前面から
  **基板の下まで**通してある。下部の電源ケーブルはプラグごと真下へ抜けられる
  （左右の翼は奥でつながるので 1 ピース）
- 電源は**中央の Micro-B** を想定。開口は X 2〜25.9 mm（コネクタ中心 ±12 mm）で、
  プラグ幅 20 mm まで干渉しないことを数値で確認済み

寸法の要点:

| 項目 | 値 | 備考 |
|---|---|---|
| 基板幅 / 高さ | 27.9 / 48.2 mm | 実測値 |
| ピンの張り出し | 11 mm（`pin_out`） | 実測して調整 |
| ヘッダの厚み | 8.5 mm（`header_out`） | 実測して調整 |
| ソケット内寸 | 28.7 × 21.9 mm | 基板 + 0.8 mm |
| 座面の開口 | 幅 24 mm | Type-C プラグ用 |
| 傾斜 | 10° | 倒れ防止。`lean` で変更 |
| アンテナ穴 | Ø6.4 mm、卓上 40 mm | S3 と同じ（`ant_hole_d` で変更） |
| 全体外形 | 55.7 × 66.0 × 45.0 mm | |

## 印刷

どちらも共通です。

- 素材: PLA か PETG
- ファイル: `.3mf`（推奨）または `.stl`
- レイヤー: 0.2 mm、壁 3 周、インフィル 15〜20%
- **サポート不要**（S3 のスロットは縦溝、WROOM のソケットは開いた箱）
- 向き: ベース板を下にしてそのままスライス
- きつい場合は `slot_clear` / `socket_clear` を少し増やす
- **サポート不要**: ベッド接地部を除いて、45° を超えるオーバーハングは **97 mm²**
  （S3 のマストの棚の下面だけ。左右の壁に挟まれた 10 mm の橋渡しで、中央は Ø6.5 の穴。
  PrusaSlicer はこの層をブリッジとして検出し、サポートを生成しない）
- スライサーでの実測（PrusaSlicer 2.9.7 / 220 × 220 × 250 mm ベッド / 0.4 mm ノズル /
  0.2 mm レイヤー / 壁 3 周 / インフィル 20%）: S3 **1 時間 42 分、19.8 g（PLA）**
- 3MF はオブジェクトが元の座標にあるので、開いたら **Arrange（配置 / 整列）** で
  ベッド中央へ寄せてください

## 組み立て

**S3**

1. 基板を**上下逆**（アンテナ側が下、Type-C が上）にして、上からスロットに差し込む
   （入り口は面取り付き）
2. 下端が座面に当たるまで落とす
3. USB-C ケーブルを上から差す
4. u.FL の SMA 側をマストの棚の穴に上から通し、**前面の開口から**ナットを差し込んで締める
5. ホイップを上からねじ込む

**WROOM**

1. 基板の下端（USB 側）をソケットに上から差し込む
2. 背面の壁にもたれるまで入れる（10° 傾く）
3. 電源ケーブルを座面の開口から真下へ出す（ベースは中央が開いている）
4. u.FL の SMA 側をアンテナ壁の横穴に差し、奥側でナットを締める
5. ホイップを奥側にねじ込み、L 字を回して真上に向ける

### スライサー（FlashForge Adventurer 5M Pro）

PrusaSlicer に FlashForge のプロファイルはありません。実機用には:

- **OrcaSlicer**: Adventurer 5M 系のプロファイル入り（おすすめ）
- **FlashPrint**: 純正。3MF をそのまま開ける
- **PrusaSlicer**: カスタムプリンタ（220 × 220 × 250、0.4 mm、marlin flavor）を作れば
  スライスできる（上の数値はこの構成で計測）

## English

Parametric stands for the two CSI boards, generated from one script:
`stand.py s3` and `stand.py wroom`.

The S3 board (27.94 x 57.15 mm) is gripped by its side edges and sits upside
down, antenna down and Type-C up, with the top 37 mm free. A mast at the back
carries a 16 x 16 mm shelf 22 mm above the table with a 6.5 mm vertical hole
for the SMA bulkhead; the shelf rests on a back wall and two side walls, so its
only unsupported ceiling is the 10 mm bridge between them, and the bulkhead nut
goes in through the open front. The WROOM board (27.9 x 48.2 mm) is too thick
to grip - the pin headers run along both long edges - so its lower end drops
into a socket that leans back 10 degrees, with the bottom edge 18 mm above the
table and a channel through the seat for the USB cable. Both carry the same
antenna wall: a 6.4 mm horizontal hole 40 mm above the table for the SMA
bulkhead, with the nut and the whip behind it. Print flat on the base, no
supports. All dimensions are parameters at the top of `stand.py`.
