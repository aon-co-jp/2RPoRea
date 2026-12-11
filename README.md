# 2RPoRea

**日本語**: さまざまな言語・フレームワークで作られたプロジェクトを、**RPoRea**(RPoem と Reaxt を統合したフレームワーク。Reaxt は React・Next.js・Nuxt.js・Nest.js を統合したフレームワークで、画面もサーバー側も含む)へ変換するためのツールです。姉妹の [2RFastAPI](https://github.com/aon-co-jp/2RFastAPI)・[2Poem](https://github.com/aon-co-jp/2Poem)・[2FastAPI](https://github.com/aon-co-jp/2FastAPI) と同じ流儀で作ります。**現在は最初の一歩(検出 `scan`)だけです。変換そのものは開発中で、まだ動きません。**
**English**: A tool to convert projects written in many languages and frameworks to **RPoRea** (a framework that integrates RPoem and Reaxt; Reaxt itself integrates React, Next.js, Nuxt.js and Nest.js, covering both the UI and the server side). It follows the same style as its siblings [2RFastAPI](https://github.com/aon-co-jp/2RFastAPI), [2Poem](https://github.com/aon-co-jp/2Poem) and [2FastAPI](https://github.com/aon-co-jp/2FastAPI). **Today only the first step exists (detection, `scan`). Conversion itself is under development and does not work yet.**

## 使い方 / Usage
```bash
pip install .                      # 開発中 / under development
2rporea scan ./my-project          # バックエンドとフロントエンドを検出 / detect backends and frontends
```

## 検出できるもの / What `scan` detects
| 種別 / Kind | 対象 / Targets |
|---|---|
| バックエンド / backend | Python(Flask・Django・FastAPI)、Java(Spring・JAX-RS・Servlet・Spark)、COBOL、PHP(Laravel)、Node.js(Express・Nest.js) |
| フロントエンド / frontend | React、Next.js、Nuxt.js、Vue |

ファイルと依存の名前だけで判定し、コードは実行しません。`node_modules`・`target`・`.git` などは見ません。 / Detection uses file names and dependency names only; nothing is executed. `node_modules`, `target`, `.git` and similar are skipped.

## これからの予定 / Plan (not done yet)
1. バックエンドの変換: Python は 2Poem の仕組み、Java は [Java_to](https://github.com/aon-co-jp/Java_to)、COBOL は [COBOL_to](https://github.com/aon-co-jp/COBOL_to) を RPoem 向けに呼ぶ。 / Backend conversion by delegating to 2Poem (Python), Java_to (Java) and COBOL_to (COBOL), targeting RPoem.
2. 画面側と Node 系サーバー側の変換: React・Next.js・Nuxt.js・Vue のコンポーネント・ルート・データ取得と、Nest.js・Express のサーバー側を **Reaxt**(Rust だけ)へ。1から作る大きな仕事で、近道はしません。 / UI and Node-style server conversion: React / Next.js / Nuxt.js / Vue components, routes and data fetching, plus Nest.js / Express server code, to **Reaxt** (Rust only). This is a large from-scratch job and we take no shortcuts.
3. Node.js・TypeScript は、2RFastAPI と同様に例外的に選べるようにし、**選ばない**こともできるようにする。 / Node.js and TypeScript are an optional exception (as in 2RFastAPI), and choosing neither must also work.

## 現況・未了 / Status (2026-11-25)
**日本語**: `scan` と単体テスト3件(Python+React/Next、Java+COBOL+PHP+Nest、`node_modules` の除外)が動きます。変換は未着手です。実機(Mac・iPhone)の確認も未了です。
**English**: `scan` and 3 unit tests (Python + React/Next, Java + COBOL + PHP + Nest, `node_modules` skipping) work. Conversion is not started. Real Mac/iPhone checks are open.

ライセンス / License: MIT

## 2026-11-25 追記: `convert`(バックエンド) / Update: `convert` (backend)
**日本語**: `2rporea convert <path> -o <out>` を追加。Python は 2Poem、Java は Java_to、COBOL は COBOL_to を `--target rpoem` で呼び、出力先に `backend-*` を作ります。PHP・Node 系サーバー・画面側(React/Next/Nuxt/Vue)は**まだ変換できず**、黙って捨てずに `MIGRATION.md` へ TODO として残します。Flask の小さな例で実行確認済み、試験5件成功。Java_to / COBOL_to は実行ファイルを PATH、`TORPOREA_JAVA_TO` / `TORPOREA_COBOL_TO`、または隣の `target/release` から探します。
**English**: Added `2rporea convert <path> -o <out>`. It calls 2Poem (Python), Java_to (Java) and COBOL_to (COBOL) with `--target rpoem`, writing `backend-*` under the output. PHP, Node-style servers and frontends (React/Next/Nuxt/Vue) **cannot be converted yet**; they are never dropped silently but listed as TODO in `MIGRATION.md`. Verified end to end on a small Flask example; 5 tests pass. Java_to / COBOL_to binaries are found on PATH, via `TORPOREA_JAVA_TO` / `TORPOREA_COBOL_TO`, or in a sibling `target/release`.

<!-- directive-20261125-1130 -->
## 2026-11-25 指示(11:30 まで確認不要) / Directive (no confirmation until 11:30)
**日本語**: 2026-11-25 11:30 まで、未了は確認なしで完成まで自動で進める。需要が少ない・必要性が低いと判断される、あるいは1から大規模に作り直す必要があっても、別の方式で済ませず、正面から作り直す。同時に開発する対象: COBOL_to・Java_to・RFastAPI・2RFastAPI(他の言語・フレームワークから RFastAPI 互換へ。Node.js・TypeScript は例外的に選べ、選ばない選択も可能)・RMojo・RPoRea(RPoem と Reaxt の統合)・2RPoRea(他の言語・フレームワークから RPoRea へ)・Reaxt(React+Next.js+Nuxt.js+Nest.js の統合)。1つ変えたら他を確認し、README・CLAUDE・PORTING・POLICY を日英で同じ日に更新する。
**English**: Until 2026-11-25 11:30, carry unfinished work through to completion automatically without asking. Even if demand looks low or a large from-scratch rewrite is needed, do not substitute another approach; do the real work. Developed together: COBOL_to, Java_to, RFastAPI, 2RFastAPI (converts other languages and frameworks to RFastAPI-compatible code; Node.js and TypeScript are an optional exception and choosing neither is allowed), RMojo, RPoRea (RPoem and Reaxt integrated), 2RPoRea (converts other languages and frameworks to RPoRea) and Reaxt (React + Next.js + Nuxt.js + Nest.js integrated). When one changes, check the others and update README, CLAUDE, PORTING and POLICY in Japanese and English the same day.

<!-- directive-20261125-mojo -->
## 2026-11-25 追記: RFastAPI は Mojo から使えること / Addendum: RFastAPI must be usable from Mojo
**日本語**: RFastAPI は **Mojo から使用できる仕様**を保つ(Python 構文・Rust 実装・Mojo 対応、Windows では RMojo の `compat/wsl-bridge` 経由で WSL 上の Mojo を使う)。2RFastAPI の変換結果も Mojo から使えること。現状: `mojo/` は参照実装で、段階B・Cのサーバーは実験的。Mojo からの呼び出しの実機確認は、確認済みの範囲だけを「確認済み」と書く。11:30 まで確認なしで自動で進める。
**English**: RFastAPI keeps the **specification of being usable from Mojo** (Python syntax, Rust core, Mojo support; on Windows the real Mojo in WSL is driven through RMojo's `compat/wsl-bridge`). Output of 2RFastAPI must be usable from Mojo too. Current state: `mojo/` is a reference implementation and its stage B/C servers are experimental. Only what was actually run is called "verified". Continue automatically without asking until 11:30.

## 2026-11-25 追記: 移植対象の一覧 / Update: porting inventory
**日本語**: `convert` が、Express・Nest の経路と Next/Nuxt のページ、React/Vue のコンポーネントを `MIGRATION.md` の「Reaxt porting inventory」に一覧します(`inventory.py`)。**コードの変換ではなく**、Reaxt への移植で何を覆うべきかを具体的にするためのものです。テスト6件成功。
**English**: `convert` now lists Express/Nest routes, Next/Nuxt pages and React/Vue components under "Reaxt porting inventory" in `MIGRATION.md` (`inventory.py`). This is **not code conversion**; it makes the Reaxt port's scope concrete. 6 tests pass.

## 2026-11-25 追記: Reaxt サーバーの雛形生成 / Update: Reaxt server scaffold
**日本語**: `convert` が、Express/Nest の経路ごとに Reaxt のアクション(GET は Query)を持つ Rust の雛形 `reaxt-server/` を出力します(`reaxt_gen.py`)。各ハンドラーは **HTTP 501 と TODO を返すだけ**で、業務ロジックは移していません。生成物は Reaxt(`../Reaxt`)に対して `cargo check` が通ることを確認済み(2経路の例)。画面側(ページ・コンポーネント)の Reaxt 生成は未了。テスト7件成功。
**English**: `convert` now emits `reaxt-server/`, a Rust scaffold with one Reaxt action per Express/Nest route (GET becomes a query) (`reaxt_gen.py`). Every handler **only returns HTTP 501 with a TODO**; no business logic is ported. The output passes `cargo check` against Reaxt (`../Reaxt`) on a 2-route example. Frontend (pages/components) generation is still open. 7 tests pass.

## 2026-11-25 追記: 画面側ページの Reaxt 雛形 / Update: Reaxt page scaffold
**日本語**: `convert` が、Next/Nuxt のページごとに Reaxt の `pages/` 規約(`blog/[slug].rs`、`[...rest].rs`)で `.page(...)` を `reaxt-server/` に追加します。中身は「TODO: port page …」を出すだけで、**コンポーネント・状態・データ取得は移していません**。経路+ページ入りの例で `cargo check` が通ることを確認(サーバー起動・描画の確認は未了)。テスト8件成功。React Router など設定ベースのルートは未対応で、MIGRATION.md の一覧に出るのみ。
**English**: `convert` now adds a `.page(...)` per Next/Nuxt page to `reaxt-server/`, using Reaxt's `pages/` naming (`blog/[slug].rs`, `[...rest].rs`). Each page only renders "TODO: port page ..."; **components, state and data fetching are not ported**. `cargo check` passes on a routes-plus-pages example (starting the server and rendering are not verified). 8 tests pass. Config-based routes such as React Router are not handled and only appear in the MIGRATION.md inventory.

## 2026-11-25 追記: Node.js・TypeScript は選べる/選ばない / Update: Node.js and TypeScript are optional
**日本語**: `2rporea convert --node` を付けたときだけ、`node-client/`(TypeScript の Connect クライアントと `package.json`・`tsconfig.json`)を追加します。**既定は付けない**(Rust だけ)で、その場合も `reaxt-server/` と `MIGRATION.md` は完全に出ます。生成した TypeScript は **`tsc` でのコンパイルを未確認**(Node.js 環境で未実行)。テスト10件成功(既定で `node-client` が出ないこと、`--node` で出ることを確認)。
**English**: Only with `2rporea convert --node` is `node-client/` added (a TypeScript Connect client plus `package.json` and `tsconfig.json`). **The default is off** (Rust only), and the result is still complete: `reaxt-server/` and `MIGRATION.md` are written either way. The generated TypeScript has **not been compiled with `tsc`** (not run in a Node.js environment). 10 tests pass (no `node-client` by default; present with `--node`).

## 2026-11-25 追記: 静的 JSX・状態・React Router の移植と実描画の確認 / Update: JSX, state, React Router, verified rendering
**日本語**: `jsx.py` を追加。ページ/コンポーネントの **JSX を Reaxt の VNode へ変換**(要素・属性・`className→class`・テキスト)、`useState(リテラル)` を `use_state`、`onClick={() => setN(n + 1)}`(と `setX(リテラル)`)を `on_click` へ変換します。React Router(`<Route path element>`、`{path, element}`)も一覧とページ生成に含めました。**実機確認**: 生成した `reaxt-server` を起動し、HTTP で `count=0` と `data-rx-click` のボタンが SSR で返ることを確認(テスト11件成功)。**まだ移していないもの(黙って捨てず、ページの `data-todo` と TODO 表示に出す)**: `useEffect`・`fetch`/`axios` によるデータ取得、リテラル以外の初期値、複雑なハンドラー・式、props、子コンポーネントの展開。クリックでの更新は**ブラウザ側 WASM のハイドレーション用バンドルを生成していないため未確認**(SSR の初期描画までが確認済み)。
**English**: Added `jsx.py`. It **converts a page/component's JSX to a Reaxt VNode** (elements, attributes, `className→class`, text), `useState(literal)` to `use_state`, and `onClick={() => setN(n + 1)}` (and `setX(literal)`) to `on_click`. React Router (`<Route path element>`, `{path, element}`) is now in the inventory and page generation. **Verified on a real run**: the generated `reaxt-server` was started and returned `count=0` plus a `data-rx-click` button over HTTP via SSR (11 tests pass). **Not yet ported (never silently dropped; shown in the page's `data-todo` and in the TODO text)**: `useEffect`, data fetching via `fetch`/`axios`, non-literal initial values, complex handlers and expressions, props, and expansion of child components. Click-driven updates are **unverified because the browser-side WASM hydration bundle is not generated** (only the initial SSR render is verified).

## 2026-11-25 追記: 子コンポーネントの展開 / Update: child component inlining
**日本語**: 状態(useState)を持たない子コンポーネント(例 `<Nav />`)を、同じ JSX 変換で親の中に展開します(深さ5まで)。**実機確認**: 生成した reaxt-server を起動し、親の `count=0` とボタン、子の `<nav>` が SSR で返ることを確認。**未対応**: props は渡さず(`data-todo` に 'props … not passed' と出す)、状態を持つ子は展開しません。fetch/useEffect のデータ取得も未移植です。
**English**: Child components without state (e.g. `<Nav />`) are now inlined into the parent by the same JSX conversion (up to depth 5). **Verified on a real run**: the generated reaxt-server returned the parent's `count=0` and button plus the child's `<nav>` over SSR. **Not handled**: props are not passed (reported in `data-todo` as 'props … not passed'), children with state are not inlined, and fetch/useEffect data loading is still unported.


## 2026-11-25 追記: 文字列リテラル props の受け渡し / Update: string-literal props
**日本語**: 親が `<Nav title="x" />` のように渡した**文字列リテラルの props**を、子の `{title}` / `{props.title}` に反映します。**実機確認**: 生成サーバーを起動し `<a href="/">x</a>` が SSR で返ることを確認(テスト12件成功)。**未対応**: 式の props(`{x}`)は `data-todo` に出す、fetch/useEffect、WASMハイドレーション、生成 TypeScript の `tsc` 確認(`tsc` 未導入、導入はダウンロード許可待ち)。
**English**: String-literal props passed by the parent (`<Nav title="x" />`) now fill the child's `{title}` / `{props.title}`. **Verified on a real run**: the generated server returned `<a href="/">x</a>` over SSR (12 tests pass). **Not handled**: expression props (`{x}`) are reported in `data-todo`; fetch/useEffect, WASM hydration, and a `tsc` check of the generated TypeScript (`tsc` is not installed; installing needs download permission).


## 2026-11-25 追記: Java_to / COBOL_to 委譲の実行確認 / Update: Java_to and COBOL_to delegation verified
**日本語**: 最小の Spring Boot(1経路)と COBOL(DISPLAY のみ)を混ぜたソースで `2rporea convert` を実行し、`java_to` と `cobol_to` が `--target rpoem` で呼ばれ、どちらも終了コード0で `backend-java`・`backend-cobol` を出力、MIGRATION.md に ok と記録されることを確認しました。**未確認**: 出力した RPoem プロジェクトの `cargo build` と起動(今回は生成までを確認)。
**English**: Running `2rporea convert` on a mixed source (a minimal Spring Boot app with one route plus a DISPLAY-only COBOL program) called `java_to` and `cobol_to` with `--target rpoem`; both exited 0, wrote `backend-java` and `backend-cobol`, and MIGRATION.md recorded ok. **Not verified**: `cargo build` and startup of the generated RPoem projects (only generation was checked).


## 2026-11-25 追記: 委譲出力の cargo check / Update: cargo check of delegated output
**日本語**: 前項の `backend-java`(Spring 1経路)と `backend-cobol`(DISPLAY のみ)を `cargo check`(RPoem へのパス依存)に通し、どちらも成功しました(COBOL 側は非 snake_case 名の警告1件のみ)。**未確認**: 起動して HTTP で応答を見る確認と、業務ロジックの同等性。
**English**: `cargo check` passes on the previous entry's `backend-java` (one Spring route) and `backend-cobol` (DISPLAY only), both with path dependencies on RPoem (one non-snake-case warning on the COBOL side). **Not verified**: starting them and checking HTTP responses, and business-logic equivalence.


## 2026-11-25 現状と完成予定 / Status and plan (as of 11:25)
**日本語**
- **済み(実行して確認)**: `scan`(検出)、`convert`(Python=2Poem・Java=Java_to・COBOL=COBOL_to を RPoem 向けに委譲。Java と COBOL は生成し `cargo check` 成功まで確認)、移植対象の一覧(MIGRATION.md)、Reaxt サーバー雛形(経路ごとの 501 アクション)、ページ生成(静的 JSX・`useState`・`onClick`・React Router)、状態なし子コンポーネントの展開、文字列リテラル props の受け渡し、`--node` による TypeScript クライアント(任意)。生成サーバーは起動して SSR 描画を確認。テスト12件成功。
- **作業途中(未コミット・未完成)**: `fetch`/`axios` を検出して Server Action に対応付ける変更(`jsx.py`・`reaxt_gen.py`・`tests/test_reaxt_gen.py`)。**テスト1件が失敗中**で、完成するまで確認済みとは書かない。並行エージェントを停止した際に途中で止まった。
- **未実施・未確認**: 委譲出力の起動と HTTP 応答の確認、WASM ハイドレーション生成(クリック更新の確認)、生成 TypeScript の `tsc` 確認(`tsc` 未導入)、式の props・状態を持つ子の展開、PHP・Express・Nest の業務ロジックの移植、`pl2pl` 統合、毎晩の自動追従、紹介ページ。
- **完成予定(この順)**: (1) fetch の Server Action 化を直してテスト成功、(2) 委譲出力の起動確認、(3) WASM ハイドレーション、(4) 式 props と状態付き子、(5) 2RFastAPI の対応言語拡張(Java/COBOL 委譲、Node/TS 任意選択)、(6) Java_to の `@Mappings`・`expression=`、COBOL_to の警告修正と起動確認、(7) RFastAPI の Mojo 実機確認。ユーザーの「一旦停止」により、ループと並行エージェントはすべて停止中。
**English**
- **Done (run and verified)**: `scan`; `convert` (Python via 2Poem, Java via Java_to, COBOL via COBOL_to, all targeting RPoem; Java and COBOL output was generated and passed `cargo check`); the porting inventory (MIGRATION.md); the Reaxt server scaffold (one 501 action per route); page generation (static JSX, `useState`, `onClick`, React Router); inlining of stateless child components; string-literal props; the optional TypeScript client via `--node`. The generated server was started and its SSR render checked. 12 tests pass.
- **In progress (uncommitted, unfinished)**: detecting `fetch`/`axios` and mapping it to a Server Action (`jsx.py`, `reaxt_gen.py`, `tests/test_reaxt_gen.py`). **One test is failing**, so this is not called verified until it is fixed. It was cut off midway when the parallel agents were stopped.
- **Not done / not verified**: starting the delegated output and checking HTTP responses; WASM hydration generation (and checking click updates); a `tsc` check of the generated TypeScript (`tsc` not installed); expression props and expanding children that have state; porting PHP / Express / Nest business logic; `pl2pl` integration; nightly auto-follow; an intro page.
- **Plan (in order)**: (1) fix the fetch-to-Server-Action change and get tests passing; (2) start the delegated output; (3) WASM hydration; (4) expression props and stateful children; (5) 2RFastAPI source-language expansion (Java/COBOL delegation, optional Node/TS); (6) Java_to `@Mappings` and `expression=`, COBOL_to warning fix and startup check; (7) a real-device Mojo check of RFastAPI. At the user's "stop", the loop and all parallel agents are halted.

## PHP(Laravel)→RPoem / PHP (Laravel) to RPoem (2026-11-25)
**日本語**: `python -m torporea convert <Laravelのフォルダー> -o <出力>` で `backend-php`(RPoem サーバー)を作ります。return 1つだけの単純な本体は中身まで訳し、それ以外は 501(TODO)で返します。
**English**: `python -m torporea convert <Laravel folder> -o <out>` writes `backend-php` (an RPoem server). Bodies that are a single simple return are translated; everything else answers 501 (TODO).

## Perl→RPoem / Perl to RPoem (2026-11-25)
**日本語**: Mojolicious::Lite・Dancer2 のアプリも `convert` で `backend-perl`(RPoem サーバー)にします。単純な1つの応答だけ中身まで訳し、それ以外は 501(TODO)です。
**English**: Mojolicious::Lite and Dancer2 apps are converted by `convert` into `backend-perl` (an RPoem server). Only a single simple response is translated; everything else answers 501 (TODO).

## 2026-11-25 追記: PATCH と単純なローカル変数 / PATCH and simple local variables
**日本語**
- RPoem の互換層に `patch()` を追加(RPoem `178d6d4`、実 TCP の試験つき)。PHP・Perl 変換は PATCH 経路も出力し、件数は `PATCH routes` として報告する。
- PHP は `$x = 式;` を並べた後の `return 式;`、Perl は `my $x = 式;` を並べた後の最後の文を訳す(式は文字列・ルート引数の連結、PHP は配列リテラルも可)。関数呼び出しや if などを含む本体は従来どおり 501。
- **確認済み(実際に起動)**: 例を変換・ビルド・起動し、PHP の `PATCH /greet/Taro` 200「Hi Taro!」、`GET /cfg` 200 `{"v":2}`、`DELETE /x` 501、同じ経路への GET は 405。Perl の `PATCH /greet/Taro` 200「Hi Taro!」、`POST /users` 501。テスト23件成功。
- **未了**: `$request` の入力・if・関数呼び出しを含む本体、CGI.pm・Catalyst。

**English**
- Added `patch()` to RPoem's compatibility layer (RPoem `178d6d4`, with a real-TCP test). PHP and Perl conversion now emit PATCH routes; the count is reported as `PATCH routes`.
- PHP bodies of `$x = EXPR;` statements followed by `return EXPR;`, and Perl bodies of `my $x = EXPR;` statements followed by a translatable final statement, are now translated (EXPR = strings joined with route parameters; PHP also array literals). Bodies with function calls, `if` and so on still answer 501.
- **Verified (actually started)**: samples converted, built and started. PHP: `PATCH /greet/Taro` 200 "Hi Taro!", `GET /cfg` 200 `{"v":2}`, `DELETE /x` 501, GET on the PATCH-only path 405. Perl: `PATCH /greet/Taro` 200 "Hi Taro!", `POST /users` 501. 23 tests pass.
- **Open**: bodies using `$request` input, `if` or function calls; CGI.pm and Catalyst.

## Versionless API の方針 / Versionless API policy (2026-11-25)
**日本語**: このリポジトリのAPIは **Versionless**(URL・パッケージ名に `v1` 等を付けず、互換性を壊さず足すだけで進化させる)。欄は足すだけ・足す欄は省略可能・知らない欄は無視・名前変更は新名を足して旧を非推奨に(期限は既定で6か月以上、使用0を確認してから削除)・enumは未知の値を許容・安全上の緊急修正は例外。既存の `.v1` は呼び出し側を壊さないよう当面残し、版なしの別名を追加して段階的に畳む。詳細・出典は [`runo/API-POLICY.md`](https://github.com/aon-co-jp/runo/blob/main/API-POLICY.md) 末尾。適用はこれから順に行う。
**English**: This repository's APIs are **Versionless**: no `v1` in URLs or package names; evolve by adding only, without breaking compatibility. Only add fields, new fields are optional, ignore unknown fields, rename by adding the new name and deprecating the old (default deadline 6 months or more, remove only after confirming zero use), tolerate unknown enum values, emergency security fixes are the exception. Existing `.v1` names stay for now so callers do not break; a versionless alias is added and `.v1` is retired in stages. Details and sources: the end of [`runo/API-POLICY.md`](https://github.com/aon-co-jp/runo/blob/main/API-POLICY.md). Rollout is step by step.

## API 方針: REST 全廃・gRPC / Connect へ
**日本語**: このリポジトリでは **REST API を新規に作らない**。ブラウザ・`curl` から呼ぶ API は **Connect の単純呼び出し**(`POST /<パッケージ>.<Service>/<Method>`、`content-type: application/json`)、サービス間は **gRPC / gRPC-web**。GraphQL は読み取り専用。既存の REST は触るときに移し、移したら旧経路は消す。JSON は RJSON(`from_str_secure` / `parse_secure`)で読む。例外は相手の規格が形を決めるもの(ACME、OAuth/OIDC のコールバック、第三者の Webhook、ヘルスチェック、静的ファイル、OTLP)のみ。迷ったら Connect。正本は [`runo/API-POLICY.md`](https://github.com/aon-co-jp/runo/blob/main/API-POLICY.md)。
**English**: This repository **does not add new REST APIs**. APIs called from browsers or `curl` use **Connect unary calls** (`POST /<package>.<Service>/<Method>`, `content-type: application/json`); service-to-service calls use **gRPC / gRPC-web**. GraphQL is read-only. Existing REST is migrated when touched and the old route is removed. Read JSON with RJSON (`from_str_secure` / `parse_secure`). Exceptions are only shapes dictated by someone else's standard (ACME, OAuth/OIDC callbacks, third-party webhooks, health checks, static files, OTLP). When in doubt, use Connect. Source of truth: the link above.

## 完成まで作り切る方針 / Finish everything policy (2026-11-27)
**日本語**: 全リポジトリで、**未確認は自動で確認し、未実施は実施し、未了は完成させる**(確認を求めず進める)。使用頻度が低いと判断される機能や、**1から作り直す大規模開発になる内容でも、やめずに最後まで開発・TEST・DEBUGする**(別の方式で済ませない、後回しにしない)。進め方: 調査(英語・日本語の検索とGitHub) → 設計 → 実装 → 実機/実データで確認 → 失敗は原因を直して再試験 → README・CLAUDE・PORTING・POLICY を日英で更新 → push。「できた」と書くのは実測した範囲だけ、確認できなかった所は「未確認」と正直に書く。例外(確認を取る): 元に戻せない削除、秘密の公開、所有者の認証・決済・実機操作が要るもの、利用者のシステム設定の変更。
**English**: In every repository, **verify what is unverified, do what is not yet done, and finish what is unfinished** automatically, without asking. Even features that look rarely used, or work that means **a large rewrite from scratch, are developed, tested and debugged to the end** (no substituting another approach, no postponing). Method: research (English and Japanese search plus GitHub) -> design -> implement -> verify on real devices or data -> fix causes and retest on failure -> update README, CLAUDE, PORTING and POLICY in Japanese and English -> push. Write "done" only for what was measured, and say "unverified" honestly for the rest. Exceptions that still need confirmation: irreversible deletions, publishing secrets, anything needing the owner's authentication, payment or real-device actions, and changes to the user's system settings.

## 2026-11-27 追記: PHP の `if ($経路パラメータ == "文字列")` / Update: PHP if on a route parameter
**日本語**: Laravel の本体で、`if ($name === 'admin') { return ...; }`(`==` `===` `!=` `!==`、経路パラメータと文字列リテラルの比較、`else` あり・なし、連鎖も可)を、Rust の `if params.get("name").unwrap_or("") == "admin" { .. } else { .. }` に訳すようにした(`php.py` の `translate` が `("if", ...)` を返す)。中身が単純な `return` だけのときに限り、それ以外(関数呼び出し・経路パラメータでない変数・入れ子)は従来どおり 501。**実測**: 単体テスト25件成功。さらに `routes/web.php` を `2rporea convert` で変換して `cargo build`、起動し、`GET /hello/admin` が 200 `Hello boss`、`GET /hello/Taro` が 200 `Hi Taro`(WSL Ubuntu-24.04)。**未了**: `$request` の入力・関数呼び出しを含む本体、Perl 側の `if`、CGI.pm・Catalyst。
**English**: In Laravel bodies, `if ($name === 'admin') { return ...; }` (`==`, `===`, `!=`, `!==`; a route parameter against a string literal; with or without `else`; chains allowed) is translated to Rust `if params.get("name").unwrap_or("") == "admin" { .. } else { .. }` (`translate` in `php.py` returns `("if", ...)`). Only when the branches are simple `return`s; anything else (function calls, variables that are not route parameters, nesting) still answers 501. **Measured**: 25 unit tests pass. Also converted `routes/web.php` with `2rporea convert`, ran `cargo build` and started it: `GET /hello/admin` gave 200 `Hello boss` and `GET /hello/Taro` gave 200 `Hi Taro` (WSL Ubuntu-24.04). **Open**: bodies using `$request` input or function calls, `if` on the Perl side, CGI.pm and Catalyst.


## 2026-11-28 08:13 PHP変換(ビュー)のまとめ / PHP view conversion summary
**日本語**: `Route::view` と Blade を変換時に解決できる範囲が広がった。数値(小数・`abs`/`intval`/`floor`/`ceil`/`round`/`number_format`)、三項演算子・比較、`request('k')`(エスケープ済み)、配列の添字・連想配列・配列の配列、`@foreach`(キー、`$loop` の各値、`parent`、入れ子、外側から展開する入れ子での `$loop`、`@continue`/`@break`)、`@forelse`。どれも変換したサーバーを curl で実測済み、テスト84件成功。解決できないものは従来どおり501のTODO。未了: `withInput`(セッション層が要る)。
**English**: More of `Route::view` and Blade is now resolved at convert time: numbers (floats, `abs`/`intval`/`floor`/`ceil`/`round`/`number_format`), ternaries and comparisons, `request('k')` (escaped), array indexes, associative and nested arrays, `@foreach` (keys, every `$loop` value, `parent`, nesting, `$loop` and `@continue`/`@break` in loops unrolled from the outside) and `@forelse`. All measured with curl against the converted server; 84 tests pass. Anything unresolved stays a 501 TODO. Open: `withInput` (needs a session layer).

- 08:14 `@for` の減少・刻み(`$i--`・`+= N`・`-= N`、`>`/`>=`/`!=`)に対応、curlで実測。 / `@for` counting down and steps supported, measured with curl.
- 08:15 `@for` の範囲に `count($xs)`・整数データ `$n` を使えるように、curlで実測。 / `@for` bounds from `count($xs)` and integer `$n`, measured with curl.
- 08:16 `@while` の条件に `count($xs)`・整数データ `$n` を使えるように、curlで実測。 / `@while` bounds from `count($xs)` and integer `$n`, measured with curl.
- 08:18 `@while` の刻み(`$i += N`・`$i -= N`)に対応、curlで実測。 / `@while` steps (`+= N`, `-= N`), measured with curl.
- 08:19 `@foreach(range(A, B[, 刻み]))` に対応、curlで実測。 / `@foreach(range(A, B[, step]))` supported, measured with curl.
- 08:21 ビューの計算式(`{{ $n * 3 }}` など)と要素への関数(`strtoupper($xs[0])`・`strlen('abc')`)に対応、curlで実測。 / View arithmetic and functions on items, measured with curl.
- 08:22 データなしビューの計算式にも対応、curlで実測。 / Arithmetic in views without data, measured with curl.
- 08:24 配列の関数(`max`・`min`・`end`・`reset`・`array_sum`・`in_array`の三項)に対応、curlで実測。 / Array helpers, measured with curl.
- 08:25 `str_pad`・`sprintf` に対応、curlで実測。 / `str_pad` and `sprintf`, measured with curl.
- 08:27 関数の引数に配列の要素(`$xs[0]`・`$u['k']`)を使えるように、curlで実測。 / Array items as function arguments, measured with curl.
- 08:29 文字列の連結(`.`)と配列の要素を使った計算に対応、curlで実測。 / Concatenation and arithmetic on items, measured with curl.
- 2026-11-28 比較の三項演算子 `{{ L op R ? 'a' : 'b' }}` に対応 / comparison ternary in views (96 tests, /tz measured).
- 2026-11-28 `@if(L op R)` の比較式に対応 / comparison @if (97 tests, /iz measured).
- 2026-11-28 入れ子の比較 @if に対応 / nested comparison @if (98 tests, /nz measured).
- 2026-11-28 @elseif の比較式に対応 / comparisons in @elseif (99 tests, /ez measured).
- 2026-11-28 単純な @if($k) と @elseif の不具合を修正 / fixed plain @if($k) with @elseif (100 tests, /pz measured).
- 2026-11-28 単純な変数の @elseif に対応 / plain-variable @elseif (101 tests, /vz measured).
- 2026-11-28 withInput() と old() に対応(クッキーで1回だけ受け渡し) / withInput() and old() via a one-request cookie (102 tests, /ozp and /oz measured).
- 2026-11-28 withInput の only/except に対応 / withInput with only/except (103 tests, /ozo and /oze measured).
- 2026-11-28 withErrors と @error・$errors->first に対応 / withErrors, @error and $errors->first (104 tests, /ozx and /oz3 measured).
- 2026-11-28 $errors->any/has/all に対応、エラーの順番を Laravel と同じに / $errors->any/has/all, Laravel order kept (105 tests, /oz4 measured).
- 2026-11-28: `$request->validate()` の単純な規則に対応 / simple-rule validate() supported (see PORTING.md).
- 2026-11-28: validate() に email・confirmed / email and confirmed rules (see PORTING.md).
- 2026-11-28: back()->with() と session() / back()->with() and session() (see PORTING.md).
- 2026-11-28: @if(session('k')) に対応 / @if(session('k')) supported (see PORTING.md).
- 2026-11-28: redirect('/path')->with() / redirect('/path')->with() (see PORTING.md).
- 2026-11-28: with() に $request->input() / with() of request input (see PORTING.md).
- 2026-11-28: with() にルート引数 / with() of a route parameter (see PORTING.md).
- 2026-11-28: with() の連結 / chained with() (see PORTING.md).
- 2026-11-28: session() の既定値 / session() default (see PORTING.md).
- 2026-11-28: with() に文字列の連結 / with() of concatenation (see PORTING.md).
- 2026-11-28: validate() に alpha・alpha_num・in・between / more validate() rules (see PORTING.md).
- 2026-11-28: @session ディレクティブ / @session directive (see PORTING.md).
- 2026-11-28: with() に文字列関数 / string functions in with() (see PORTING.md).
- 2026-11-28: strtolower 実測 / strtolower measured (see PORTING.md).
- 2026-11-28 `@method('PUT')` を隠し入力へ変換(実測一致) / `@method` converts to the hidden field (measured).
- 2026-11-28 `@json($k)` を json_encode($v,15) 相当に変換(実測一致) / `@json` matches json_encode($v,15) (measured).
- 2026-11-28 `@checked/@selected/@disabled/@readonly/@required($k)` を変換(実測一致) / attribute directives converted (measured).
- 2026-11-28 属性ディレクティブの比較式(`@selected($c == 'jp')`)に対応(実測一致) / comparison arguments for attribute directives (measured).
- 2026-11-28 `@switch`/`@case`/`@default` を変換(実測一致) / `@switch` converted (measured).
- 2026-11-28 `@class`/`@style` を変換(実測一致) / `@class`/`@style` converted (measured).
- 2026-11-28 `@class`/`@style` の比較式に対応(実測一致) / comparison conditions in `@class`/`@style` (measured).
- 2026-11-28 ビューデータの入れ子配列・整数に対応(実測一致) / nested arrays and integers in view data (measured).
- 2026-11-28 `@switch` の数値 `@case` に対応・既存の不具合修正(実測一致) / numeric `@case` and a fix (measured).
- 2026-11-28 `@csrf` を変換(トークン発行・再利用を実測、POST 検証は未了) / `@csrf` converted (issue/reuse measured; POST check open).
- 2026-11-28 CSRF 照合(不一致で419、`RPOREA_CSRF=0` で無効)を実装・実測 / CSRF verification (419; `RPOREA_CSRF=0` disables), measured.
- 2026-11-28 `_method` の振り分け(フォームの PUT/PATCH/DELETE)を実装・実測 / method spoofing implemented and measured.
- 2026-11-28 CSRF except(validateCsrfTokens/$except)対応、実測済み / CSRF except paths supported, measured.
- 2026-11-28 @csrf+@method 通しフォーム試験成功(実測) / end-to-end form test passed (measured).
- 2026-11-28 検証ルール12種を追加(実測済み)、unique/existsはDB層待ち / 12 more validation rules (measured); unique/exists await a DB layer.
- 2026-11-28 with() に ucwords/lcfirst/strrev/ltrim/rtrim(実測済み) / more with() functions (measured).
- 2026-11-28 with() の関数を2段まで入れ子に(実測済み)。再開メッセージは PORTING.md 末尾 / nested with() functions (measured); resume message at the end of PORTING.md.
- 2026-11-28 with() の入れ子を3段まで(実測済み) / with() nesting up to three levels (measured).

- 2026-11-28 Blade レイアウト(@extends/@section/@yield/@include)対応・実測済み / Blade layouts supported and measured (PORTING.md)

- 2026-11-28 @include のデータ受け渡し(文字列)対応・実測済み / @include with literal data, measured (PORTING.md)

- 2026-11-28 @stack/@push・@parent 対応・実測済み / @stack/@push and @parent, measured (PORTING.md)

- 2026-11-28 @prepend・@once・@hasSection 対応・実測済み / @prepend, @once, @hasSection, measured (PORTING.md)

- 2026-11-28 @sectionMissing 対応・入れ子 @if は 501 で安全化・実測済み / @sectionMissing; nested @if gives 501, measured (PORTING.md)

- 2026-11-28 @hasSection 内の入れ子 @if 対応・実測済み / nested @if inside @hasSection, measured (PORTING.md)

- 2026-11-28 @include の変数値対応・実測済み / @include with variable values, measured (PORTING.md)

- 2026-11-28 @includeIf/When/Unless 対応・実測済み / @includeIf/When/Unless, measured (PORTING.md)

- 2026-11-28 @includeFirst・@each 対応、@forelse の @empty 認識の修正・実測済み / @includeFirst, @each, @forelse @empty fix, measured (PORTING.md)

- 2026-11-28 @include の配列参照の値に対応・実測済み / @include with array-lookup values, measured (PORTING.md)

- 2026-11-28 @include の関数呼び出しの値に対応・実測済み / @include with function-call values, measured (PORTING.md)

- 2026-11-28 入れ子の関数を配列の参照に・@include の値にも対応・実測済み / nested functions over array lookups, in views and @include, measured (PORTING.md)

- 2026-11-28 @verbatim 対応・実測済み / @verbatim, measured (PORTING.md)

- 2026-11-28 @env・@production 対応(実行時の APP_ENV)・実測済み / @env and @production (APP_ENV at run time), measured (PORTING.md)
- 2026-11-28 @env の中に Blade の部品 / Blade pieces inside @env (113 tests pass)
- 2026-11-28 翻訳 __()・@lang・trans() / Translations at convert time (113 tests pass)
- 2026-11-28 翻訳の :name 差し込み / Translation placeholders (113 tests pass)
- 2026-11-28 trans_choice・@choice / Pluralization (113 tests pass)
- 2026-11-28 trans_choice の数に変数 / Variable counts (113 tests pass)
- 2026-11-28 翻訳の差し込みに変数 / Variable placeholder values (113 tests pass)
- 2026-11-28 config() の値 / Config values (113 tests pass)
- 2026-11-28 env() 由来の config を実行時に / env()-backed config at run time (113 tests pass)
- 2026-11-28 config の入れ子の鍵 / Nested config keys (113 tests pass)
- 2026-11-28 config の鍵は同じ階層だけで探す / Config keys match at their own level (113 tests pass)
- 2026-11-28 日付 date()・now() / Dates at run time (113 tests pass)
- 2026-11-28 日付に app の時間帯 / App timezone for dates (113 tests pass)
- 2026-11-28 時間帯の残りを実測 / Remaining timezone checks measured
- 2026-11-28 日付の書式文字を追加 / More date format letters (113 tests pass)
- 2026-11-28 now() の year/month/day/hour/dayOfWeek / Carbon properties (113 tests pass)
- 2026-11-28 now()->minute/second / Minute and second (113 tests pass)
- 2026-11-28 toDateString() など / Date string helpers (113 tests pass)

## 2026-12-02 Express 自明ハンドラーの変換 / Trivial Express handlers
**日本語**: Express の**自明なハンドラー**(本体が `res.json(<JSONリテラル>)` / `res.send('文字列')` だけ、`return` と `status(200)` は可)を、Reaxt アクションの**リテラル応答**へ変換します(`express_body.py`)。それ以外(変数・計算・DB・`req` の利用)は従来どおり501のTODO。**実機確認**: 生成サーバーを起動し curl で `GetPing`→200 `"pong"`、`GetInfo`→200(JSON文字列)、変換できない `Calc`→501 を確認、`cargo build` 成功、テスト115件成功。**注意**: 出力型が `String` のため JSON は文字列として返ります(型付き出力は未了)。ステータスコード指定・ミドルウェア・Nest の本体は未対応。
**English**: **Trivial Express handlers** (the body is only `res.json(<JSON literal>)` or `res.send('string')`, optionally `return`ed and `status(200)`) are converted into **literal responses** of Reaxt actions (`express_body.py`). Anything else (variables, computation, DB, use of `req`) stays a 501 TODO. **Verified on a real run**: the generated server answered `GetPing` 200 `"pong"`, `GetInfo` 200 (a JSON string) and the unconvertible `Calc` 501 via curl; `cargo build` passes; 115 tests pass. **Note**: the output type is `String`, so JSON comes back as a string (typed output is open). Status-code handling, middleware and Nest bodies are not handled.

## 2026-12-02 Express: 型付き出力・ステータス・req.params/query / Typed output, status, params/query
**日本語**: 自明な Express ハンドラーの JSON リテラルを、文字列でなく**型付き**(`wire_struct!` の構造体、bool/i64/f64/String/Vec/入れ子)で返すようにした(`express_gen.py`)。`req.params.x`(パスの `:x`)と `req.query.x` は入力構造体のフィールド(query は `Option<String>`)になる。`res.status(4xx/5xx).json(..)` は `Denied::new(N, メッセージ)`。2xx(200以外)のステータスは Reaxt では指定できないので注記して 200 で返す。null・空配列・混在配列・クラス外のキーは従来どおり JSON 文字列にフォールバック、それ以外は 501。**実測**: WSL Ubuntu-24.04 で生成サーバーを `cargo build` し curl で確認(GetInfo は型付きJSON、`/users/:id` は id と query の有無で `q` が値/null、404 は `{"code":"not_found",...}`、201指定は200、null入りは文字列、非自明は501)。pytest 114件成功。**未了**: `req.body`、変数・関数呼び出しを含むハンドラー、2xx ステータスの実指定(Reaxt 側の機能が要る)。
**English**: JSON literals of trivial Express handlers are now returned as **typed** output (`wire_struct!` structs with bool/i64/f64/String/Vec/nested) instead of a string (`express_gen.py`). `req.params.x` (the `:x` of the path) and `req.query.x` become fields of an input struct (query is `Option<String>`). `res.status(4xx/5xx).json(..)` becomes `Denied::new(N, message)`. A non-200 2xx status cannot be set in Reaxt, so it is noted and answered with 200. Null, empty or mixed arrays and odd keys fall back to the JSON string as before; anything else stays 501. **Measured**: the generated server was built with `cargo build` in WSL Ubuntu-24.04 and checked with curl (typed JSON for GetInfo; `/users/:id` returns `q` as a value or null; 404 gives `{"code":"not_found",...}`; a 201 answers 200; a null literal is a string; non-trivial stays 501). 114 pytest tests pass. **Open**: `req.body`, handlers with variables or calls, real 2xx statuses (needs Reaxt support).

## 2026-12-02 Express の 2xx ステータス(201 など)に対応 / Express 2xx statuses now supported

**日本語**: Reaxt に成功ステータス指定(`ModuleActions::action_status`)が入ったので、express_gen は `res.status(201).json(..)` などを `.action_status(&A, |..| Ok((201, ..)))` として出力するようにした(以前の「2xx は注記して 200 で返す」は 200 以外の 2xx については置き換え。3xx は従来どおり注記して 200)。Reaxt が `method_status` を持つ版であることが要る。**実測**: pytest 115件成功(`test_express_201_uses_action_status` を追加)、生成サーバーを WSL Ubuntu-24.04 で `cargo build` し curl で `POST /mk`→201 Created `{"ok":true}`、`GET /ping`→200 `"pong"`。
**English**: Now that Reaxt can set the success status (`ModuleActions::action_status`), express_gen emits `res.status(201).json(..)` and similar as `.action_status(&A, |..| Ok((201, ..)))`. This replaces the earlier "note it and answer 200" for non-200 2xx statuses; 3xx is still noted and answered with 200. It needs a Reaxt that has `method_status`. **Measured**: 115 pytest tests pass (`test_express_201_uses_action_status` added); the generated server was built with `cargo build` in WSL Ubuntu-24.04 and curl showed `POST /mk` -> 201 Created `{"ok":true}` and `GET /ping` -> 200 `"pong"`.

## 2026-12-02 Express の redirect と応答ヘッダーの変換 / Express redirect and response headers

**日本語**: express_gen が `res.redirect(url)`・`res.redirect(301, url)`・`res.status(302).redirect(url)` と、リテラルの応答ヘッダー(`res.set('K','V')`・`res.set({K:'V'})`・`res.header`・`res.setHeader`、チェーンでも先頭の文でも可)を `.action_reply(&A, |..| Ok(ActionReply::redirect(302, "/new").header(..)))` へ変換するようにした(Reaxt の `action_reply` が要る)。変換しない(501のTODOのまま・黙って落とさない): `content-length`/`content-type` 等の設定、改行入りの値、テンプレート文字列の URL、301/302/303/307/308 以外の redirect。エラー応答(4xx/5xx)のヘッダーは落とすので注記する。Location の無い素の 3xx は従来どおり注記して 200。**実測**: pytest 116件成功(`test_express_redirect_and_headers` 追加)、生成サーバーを WSL Ubuntu-24.04 で `cargo build` し curl -i で `/old`=302+`location: /new`、`/moved`=301、`POST /mk`=201+`X-Trace: t1`、`/c`=302+`location: /z`+`X-A: a`、`Content-Length` を設定するルート=501 TODO、`/ping`=200 を確認。**未了**: `res.cookie`、動的な URL(`req.params` 入り)、`res.type`、Nest の `@Redirect`/`@Header`。
**English**: express_gen now converts `res.redirect(url)`, `res.redirect(301, url)`, `res.status(302).redirect(url)` and literal response headers (`res.set('K','V')`, `res.set({K:'V'})`, `res.header`, `res.setHeader`, as chain links or leading statements) into `.action_reply(&A, |..| Ok(ActionReply::redirect(302, "/new").header(..)))` (needs a Reaxt with `action_reply`). Not converted, and never silently dropped (they stay 501 TODOs): setting `content-length`/`content-type` and similar, values with line breaks, template-string URLs, and redirect statuses other than 301/302/303/307/308. Headers on error responses (4xx/5xx) are dropped and noted. A bare 3xx without Location is still noted and answered with 200. **Measured**: 116 pytest tests pass (`test_express_redirect_and_headers` added); the generated server was built with `cargo build` in WSL Ubuntu-24.04 and `curl -i` showed `/old` = 302 with `location: /new`, `/moved` = 301, `POST /mk` = 201 with `X-Trace: t1`, `/c` = 302 with `location: /z` and `X-A: a`, the route that sets `Content-Length` = 501 TODO, and `/ping` = 200. **Open**: `res.cookie`, dynamic URLs (with `req.params`), `res.type`, Nest `@Redirect`/`@Header`.

## 2026-12-02 Express の res.cookie・res.type・動的 redirect の変換 / Express res.cookie, res.type and dynamic redirect

**日本語**: express_gen が `res.cookie(名前, 値[, {httpOnly, secure, sameSite, maxAge, path, domain}])` を `Set-Cookie`(値は encodeURIComponent 相当、Path 既定 `/`、Max-Age は ms を秒へ、同名の複数 cookie は複数行)へ、`res.type('json'|'html'|'text'|'xml'|'css'|'js'|'csv')`(`res.contentType` も)を Content-Type へ、`res.redirect(`/u/${req.params.id}`)` や `'/u/' + req.params.id` を `format!` + `encode_uri_component` の動的リダイレクトへ変換する。インジェクション対策: cookie 名はトークン文字のみ、path/domain の `;`・改行、未知の sameSite、リテラルでない値は 501 のまま。許可リスト外の type(`application/x-evil` 等)も 501。動的リダイレクトは先頭が `/`(`//` は不可)のリテラルで始まることを必須にして外部サイトへの誘導を防ぎ、値は全て%エンコードする(改行も無害化)。Reaxt 側は `Reply::content_type`/`ActionReply::content_type`(許可リスト、外は500)と `reaxt::backend::encode_uri_component` を追加(cookie は既存の `.header("set-cookie", ..)` で足りる)。実測: WSL(Ubuntu-24.04)で生成物を `cargo build` し curl -i で、`Set-Cookie: sid=a%20b; Path=/app; Max-Age=3600; HttpOnly; Secure; SameSite=Lax`、2本の `Set-Cookie`、`content-type: text/html; charset=utf-8`、`302 location: /profile/a%20b%2F..%2Fx%250d%250aSet-Cookie%3A%20z%3D1/home` を確認。pytest 117件・Reaxt の cargo test 全件成功。未対応: clearCookie、署名付き cookie、query/式を含むリダイレクト、type 指定時の本文は JSON 文字列のまま(生HTMLではない、既存の send と同じ)。
**English**: express_gen now converts `res.cookie(name, value[, {httpOnly, secure, sameSite, maxAge, path, domain}])` to `Set-Cookie` (value percent-encoded like encodeURIComponent, Path defaults to `/`, Max-Age from ms to seconds, several cookies become several lines), `res.type('json'|'html'|'text'|'xml'|'css'|'js'|'csv')` (and `res.contentType`) to Content-Type, and `res.redirect(`/u/${req.params.id}`)` or `'/u/' + req.params.id` to a dynamic redirect built with `format!` + `encode_uri_component`. Injection safety: cookie names must be token characters; `;` or newlines in path/domain, an unknown sameSite and non-literal values stay 501; types outside the allow list (such as `application/x-evil`) stay 501. A dynamic redirect must start with a literal `/` (not `//`) so it cannot send users to another site, and every value is percent-encoded (newlines are neutralised). Reaxt gained `Reply::content_type` / `ActionReply::content_type` (allow list, anything else gives 500) and `reaxt::backend::encode_uri_component`; cookies need nothing new beyond the existing `.header("set-cookie", ..)`. Measured: generated app built with `cargo build` in WSL (Ubuntu-24.04) and checked with curl -i: `Set-Cookie: sid=a%20b; Path=/app; Max-Age=3600; HttpOnly; Secure; SameSite=Lax`, two separate `Set-Cookie` lines, `content-type: text/html; charset=utf-8`, and `302 location: /profile/a%20b%2F..%2Fx%250d%250aSet-Cookie%3A%20z%3D1/home`. 117 pytest tests and all Reaxt cargo tests pass. Not done: clearCookie, signed cookies, redirects with query strings or expressions; with `type` the body is still a JSON string (not raw HTML), as with the existing `send`.


## 2026-12-02 express_gen 追記 / Update
**日本語**: express_gen が `res.clearCookie(名前[, {path, domain}])`(Express と同じく `名前=; Path=..; Expires=Thu, 01 Jan 1970 00:00:00 GMT`、path/domain の `;`・改行や他のオプションは501のまま)と、`res.redirect` の動的URLに `req.query.x`(`req.params` との併用可)を追加。値は `encode_uri_component` で全て%エンコードし、先頭が `/`(`//` 不可)のリテラルで始まるものだけ変換するので外部サイトへの誘導はできない。クエリが無いときは Express の `undefined` 文字列でなく空文字にする。**実測**: WSL Ubuntu-24.04 で生成物を `cargo build` し curl -i で、`302 location: /login` + `Set-Cookie: sid=; Domain=example.com; Path=/app; Expires=Thu, 01 Jan 1970 00:00:00 GMT`、`/next/` + 改行入りの値が `%0D%0A..` に無害化、`/n/a%20b/q%3F`、危険な path と `res.redirect(req.query.to)` は501を確認。pytest 118件・Reaxt cargo test 61件成功(Reaxt は無変更)。**未了**: 署名付き cookie、式を含むリダイレクト、Nest の `@Redirect`。
**English**: express_gen now converts `res.clearCookie(name[, {path, domain}])` (like Express: `name=; Path=..; Expires=Thu, 01 Jan 1970 00:00:00 GMT`; `;` or line breaks in path/domain and other options stay 501) and allows `req.query.x` (with `req.params`) in dynamic `res.redirect` URLs. Every value goes through `encode_uri_component`, and only targets starting with a literal `/` (not `//`) are converted, so no off-site redirect is possible. A missing query becomes an empty string, not Express's `undefined` text. **Measured**: the generated app was built with `cargo build` in WSL Ubuntu-24.04 and `curl -i` showed `302 location: /login` with `Set-Cookie: sid=; Domain=example.com; Path=/app; Expires=Thu, 01 Jan 1970 00:00:00 GMT`, `/next/` with a line-break value neutralised to `%0D%0A..`, `/n/a%20b/q%3F`, and 501 for an unsafe path and for `res.redirect(req.query.to)`. 118 pytest tests and 61 Reaxt cargo tests pass (Reaxt unchanged). **Open**: signed cookies, expressions in redirects, Nest `@Redirect`.

- **2026-12-02 署名付き cookie / Signed cookies**: **日本語**: Express の `res.cookie(name, 'リテラル', {signed:true, ..})` を、cookie-parser 形式(`s:<値>.<HMAC-SHA256のbase64、`=`なし>`、全体をencodeURIComponent)で実行時に署名する Reaxt コードへ変換し、`req.signedCookies.x` を json/send の値で検証つきで読めるようにした。**署名鍵はコードに書かず環境変数 `COOKIE_SECRET` から読む**(未設定なら発行は 500、読み取りは空文字)。改ざん・未署名・欠落は空文字(Express の `false`/`undefined` とは異なる)。生成物の Cargo.toml に hmac 0.12・sha2 0.10・base64 0.22 を足す(署名を使うときだけ)。**実測**: WSL Ubuntu-24.04 で生成アプリを `cargo build` し curl で、ログイン応答の Set-Cookie が独立に計算した Python の HMAC と一致、正しい cookie で `{"sid":"u 1"}`、改ざん・無しは `""`、鍵なしは 500。pytest 121件成功(Reaxt は無変更)。**未確認**: 本物の Express/cookie-parser との相互検証(この PC に node が無い)、`signed:true` で `maxAge` が動的な場合、`req.signedCookies` のリダイレクトでの利用。**未了**: 式を含む redirect、Nest `@Redirect`。 / **English**: Express `res.cookie(name, 'literal', {signed:true, ..})` is converted to Reaxt code that signs at run time in the cookie-parser format (`s:<value>.<base64 HMAC-SHA256 without padding>`, all passed through encodeURIComponent), and `req.signedCookies.x` can be read with verification in json/send values. **The signing key is never in the code; it is read from the environment variable `COOKIE_SECRET`** (unset: issuing returns 500, reading yields an empty string). Tampered, unsigned or missing cookies read as an empty string (Express gives `false`/`undefined`). The generated Cargo.toml gains hmac 0.12, sha2 0.10 and base64 0.22 only when signing is used. **Measured**: the generated app was built with `cargo build` in WSL Ubuntu-24.04 and checked with curl: the login Set-Cookie equals an independently computed Python HMAC, a valid cookie returns `{"sid":"u 1"}`, tampered or absent returns `""`, and no key gives 500. 121 pytest tests pass (Reaxt unchanged). **Unverified**: cross-check against real Express/cookie-parser (no node on this PC), and using `req.signedCookies` inside redirects. **Open**: expressions in redirects, Nest `@Redirect`.

## 2026-12-02 Nest 変換(最小版) / Nest conversion (minimal)
**日本語**: Nest の `@Controller`+`@Get/@Post` のうち、静的 `@Redirect('url', 3xx)`、リテラルを返すメソッド(`@HttpCode` 可)、`@Param`/`@Query` を返すメソッドを Reaxt へ変換する(生成物の実ビルド・実測済み)。`@Body`・動的 redirect・DI・Guard・Pipe・Interceptor は未対応で、MIGRATION.md の TODO に残る。クエリ未指定は Nest では `undefined`、こちらは `null`。
**English**: For Nest `@Controller` + `@Get/@Post`, we convert static `@Redirect('url', 3xx)`, methods returning a literal (with optional `@HttpCode`) and methods returning `@Param`/`@Query` values to Reaxt (real builds measured). `@Body`, dynamic redirects, DI, Guards, Pipes and Interceptors are unsupported and stay as TODO in MIGRATION.md. An absent query is `undefined` in Nest but `null` here.

## 2026-12-03 CI の追加と対応範囲 / CI added and conversion coverage

**日本語**: push のたびに `pytest` を実行する CI を追加(手元で126件成功)。依存ライブラリはありません。**変換できる範囲**: Python は 2Poem、Java は Java_to、COBOL は COBOL_to に任せて RPoem 向けに変換。PHP(Laravel)・Perl(Mojolicious/Dancer)は経路を作り、文字列をそのまま返す処理だけ訳して他は501。画面側は静的な JSX だけを Reaxt へ移し、状態・副作用・データ取得は移しません。それ以外の言語は MIGRATION.md に TODO として出します。どの言語とフレームワークの組み合わせでも変換できる状態ではありません。

**English**: Added CI running `pytest` on every push (126 pass locally). No runtime dependencies. **Coverage**: Python goes to 2Poem, Java to Java_to, COBOL to COBOL_to, all targeting RPoem. PHP (Laravel) and Perl (Mojolicious/Dancer) get routes; only literal responses are translated, others return 501. On the frontend only static JSX moves to Reaxt (no state, effects or data fetching). Other languages are listed as TODO in MIGRATION.md. Arbitrary language/framework combinations are not supported yet.

## 2026-12-03 REST 全廃の移行計画の出力 / REST-to-Connect migration plan output

**日本語**: `2rporea convert` は、見つけた REST 経路(Express・Nest・Laravel)を1つずつ RPC(`POST /app.Api/<名前>`)に対応づけた `CONNECT_PLAN.md` と `api.proto` を出力します。版の区切り(`v1` など)は名前に入れません。`protoc` 3.21 で構文を確認、`pytest` は129件成功。**未了**: これは設計図で、サーバーやクライアントのコードは書き換えません。生成される PHP・Perl のサーバーは元の URL のままです。クエリ・本文・応答の項目は手で足す必要があります。

**English**: `2rporea convert` now writes `CONNECT_PLAN.md` and `api.proto`, mapping each REST route found (Express, Nest, Laravel) to one RPC (`POST /app.Api/<Name>`). Version segments such as `v1` are left out of names. Syntax checked with `protoc` 3.21; 129 `pytest` pass. **Open**: this is a design aid; no server or client code is rewritten, and generated PHP/Perl servers still keep the original URLs. Query, body and response fields must be added by hand.

## 2026-12-03 2RPoRea の Reaxt 出力を実行して修正 / Ran and fixed 2RPoRea's Reaxt output

**日本語**
- 直した点: (1) 生成する `Cargo.toml` の Reaxt の場所が出力フォルダー内を指していた。既定を `../../Reaxt`(`reaxt-server` から見た相対)にし、`--reaxt-path` を追加。(2) 呼び出し名の版 `app.v1.Routes` を `app.Routes` に変更(Versionless)。(3) 画面部品の取り出しでファイル全体を読み、別の部品を表示していた。指定の部品だけを読むようにした。(4) 生成コードの先頭の説明を実態に合わせた。
- 確認(WSL): Express 2経路+React 1画面の小さな例を変換してビルド。画面200、呼び出しは200と201、`x-reaxt` ヘッダーなしは403。試験130件成功。
- 未了: React Router の `<Routes>` は移植しない。画面の `data-todo` に元ファイル名が HTML に出る。波括弧の警告が1件。Nest・Laravel の出力の実行は未確認。

**English**
- Fixed: (1) the generated `Cargo.toml` pointed Reaxt inside the output folder; the default is now `../../Reaxt` (relative to `reaxt-server`) with a new `--reaxt-path`. (2) Versioned call names `app.v1.Routes` are now `app.Routes`. (3) The component lookup read the whole file and rendered another component; it now reads only the named one. (4) The header comment of generated code now matches reality.
- Verified on WSL: a small example (two Express routes, one React page) converts and builds; the page returns 200, calls return 200 and 201, calls without the `x-reaxt` header get 403. 130 tests pass.
- Open: React Router `<Routes>` is not ported; the page's `data-todo` attribute exposes the source file name in HTML; one unused-braces warning; Nest and Laravel outputs not run.

**再開メッセージ / Resume message**: 前の続きです。`F:\runo\PORTING.md` の末尾を読み、2RPoRea の Nest・Laravel の出力の実行確認と、画面の `data-todo` に元ファイル名が出る点を直してください。 / Continuing: read the end of `F:\runo\PORTING.md`, then run 2RPoRea's Nest and Laravel outputs and stop the source file name leaking through `data-todo`.

## 2026-12-03 2RPoRea: 元ファイル名の非表示と Nest・Laravel の実行確認 / Source names hidden; Nest and Laravel outputs run

**日本語**
- 画面の HTML に元ファイル名と移植メモが出ていたので、生成する Rust のコメントに移した。HTML には経路名だけを出す。試験131件成功。
- 確認(WSL): Nest の小さな例(GET と POST)は 200・201、壊れた JSON は 400。Laravel の小さな例は訳せた経路が 200、訳せない経路が 501、無い経路が 404。
- 未了: Laravel の出力は使わない補助関数も含み、長くて読みにくい。React Router の `<Routes>` は移植しない。`--rpoem-path` と `--reaxt-path` で基準が違う。

**English**
- The served HTML exposed source file names and porting notes; they now live in Rust comments and the HTML only names the route. 131 tests pass.
- Verified on WSL: a small Nest example (GET and POST) returns 200 and 201, broken JSON 400. A small Laravel example returns 200 for the translated route, 501 for the untranslated one and 404 for unknown paths.
- Open: Laravel output includes unused helpers, so it is long and hard to read; React Router `<Routes>` is not ported; `--rpoem-path` and `--reaxt-path` are resolved from different bases.

**再開メッセージ / Resume message**: 前の続きです。`F:\runo\PORTING.md` の末尾を読み、2RPoRea の Laravel 出力から使わない補助関数を省く修正を進めてください。 / Continuing: read the end of `F:\runo\PORTING.md`, then drop unused helpers from 2RPoRea's Laravel output.

## 2026-12-03 2RPoRea: Laravel 出力の未使用ヘルパーを削除 / Unused helpers removed from Laravel output

**日本語**
- 生成する `main.rs` には、使うヘルパーと依存だけを入れる。小さな例で 294 行が 28 行になった。試験132件成功。
- 確認(WSL): 単純な例はビルドでき、200。入力検証のある例もビルドでき、正しい送信は 200、CSRF 不一致は 419、検証失敗は 302 で元の画面へ戻る。
- 未了: 試した例の中で、`@csrf` を含む Blade 画面の経路と、`validate` のあと `redirect()->withInput()` を返す経路は訳せず 501。

**English**
- The generated `main.rs` now includes only the helpers and dependencies it uses; a small example went from 294 to 28 lines. 132 tests pass.
- Verified on WSL: the simple example builds and returns 200. A validating example builds; a valid post returns 200, a CSRF mismatch 419, a failed validation 302 back to the referrer.
- Open: in the samples tried, a Blade view route containing `@csrf` and a route returning `redirect()->withInput()` after `validate` were not translated (501).

**再開メッセージ / Resume message**: 前の続きです。`F:\runo\PORTING.md` の末尾を読み、2RPoRea の Laravel で訳せなかった Blade 画面と redirect の経路を調べてください。 / Continuing: read the end of `F:\runo\PORTING.md`, then investigate the untranslated Blade view and redirect routes in 2RPoRea's Laravel conversion.

## 2026-12-03 2RPoRea: 訳せなかった Laravel の経路に対応 / Previously untranslated Laravel routes

**日本語**
- `return redirect('/path')->withInput();` と、画面を返すだけのクロージャ(`return view('name');`、`fn () => view('name')`)を訳せるようにした。直前の記録の「訳せず501」の2件はこれで解消(試した見本の範囲)。
- `composer.json` に `laravel/framework` があれば Laravel と判定する(`routes/web.php` に `use Illuminate` が無い小さな例は、以前は「認識できない」だった)。
- 確認: 試験134件成功。WSL で画面の経路は200、`withInput` の経路は302・location・入力を保持する Cookie。
- 未確認: データを渡す `view()`、コントローラー内の `view()`。

**English**
- `return redirect('/path')->withInput();` and view-only closures (`return view('name');`, `fn () => view('name')`) are now translated, resolving the two 501 cases in the previous note (for the samples tried).
- A project is detected as Laravel when `composer.json` lists `laravel/framework` (small samples without `use Illuminate` were previously not recognised).
- Verified: 134 tests pass. On WSL the view route returns 200 and the `withInput` route returns 302 with the location and an old-input cookie.
- Unverified: `view()` with data and `view()` inside controllers.

**再開メッセージ / Resume message**: 前の続きです。`F:\runo\PORTING.md` の末尾を読み、2RPoRea のデータ付き `view()` とコントローラー経由の画面を確かめてください。 / Continuing: read the end of `F:\runo\PORTING.md`, then check data-passing `view()` and controller views in 2RPoRea.

## 2026-12-03 2RPoRea: データ付き view とコントローラーの view / view() with data and from controllers

**日本語**
- 固定の文字列データを渡す `view('a', ['name' => 'x'])`、`->with('name', 'y')`、`view` を返すだけのコントローラーの GET を訳せるようにした。値は HTML エスケープされる。
- 確認: 試験135件成功。WSL でビルドし、4経路が200(`<b>` はエスケープ)。
- 未対応(501のまま): 経路の引数や変数・関数の結果を `view` に渡すもの。

**English**
- `view('a', ['name' => 'x'])` with literal data, `->with('name', 'y')` and GET controller methods that only return a view are now translated; values are HTML-escaped.
- Verified: 135 tests pass. Built on WSL; the four routes return 200 (`<b>` is escaped).
- Not supported (still 501): passing route parameters, variables or function results into a view.

**再開メッセージ / Resume message**: 前の続きです。`F:\runo\PORTING.md` の末尾を読み、2RPoRea の経路引数を渡す `view()` への対応を進めてください。 / Continuing: read the end of `F:\runo\PORTING.md`, then support route parameters passed into `view()` in 2RPoRea.

## 2026-12-03 2RPoRea: 経路引数を渡す view / Route parameters passed into a view

**日本語**
- `Route::get('/p/{n}', function ($n) { return view('a', ['name' => $n]); });` を訳せるようにした。値は URL デコードしてから HTML エスケープする(`+` はそのまま)。
- 条件: テンプレートが変数を `{{ $name }}` としてだけ使い、`@` の命令を含まないこと。それ以外は安全のため 501 のまま。
- 確認: 試験136件成功。WSL で `<script>` がエスケープされて表示され、5経路すべて200。

**English**
- `Route::get('/p/{n}', function ($n) { return view('a', ['name' => $n]); });` is now translated; the value is percent-decoded (`+` kept) and then HTML-escaped.
- Condition: the template uses its variables only as `{{ $name }}` and has no `@` directives; otherwise the route stays 501 for safety.
- Verified: 136 tests pass. On WSL `<script>` is rendered escaped and all five routes return 200.

**再開メッセージ / Resume message**: 前の続きです。`F:\runo\PORTING.md` の末尾を読み、変換系の未確認項目(rust-wasm 画面、RMojo、Windows 上の生成)を進めてください。 / Continuing: read the end of `F:\runo\PORTING.md`, then work on the unverified converter items (rust-wasm page, RMojo, generation on Windows).

## 2026-12-10 Flask・Bottle の変換と Perl(Mojolicious・Dancer)の拡張 / Flask and Bottle conversion; Perl extended

**日本語**
- `pyweb.py` を追加。Flask と Bottle のアプリを `ast` で読み(実行しない)、RPoem サーバー(`backend-pyweb/`)へ変換する。以前は Flask も 2Poem へ委譲していたが、Flask・Bottle はこちらで直接変換する(Django・FastAPI は従来どおり 2Poem)。
- 訳せるもの: 文字列・f-string・`+` の連結、`str()`、整数の `+ - *`、経路引数(`<name>`、Flask `<int:x>`、Bottle `<x:int>` は数字以外で 404)、クエリ(Flask `request.args.get(k[, 既定][, type=int])`、Bottle `request.query.get(k)`・`request.query.k`)、dict/list/`jsonify` の JSON(値に経路引数・クエリ可、未指定クエリは `null`)、`(本文, 状態)`・`(本文, 状態, {ヘッダー})`、`abort(N[, 'msg'])`。
- Perl の拡張: JSON の値に経路引数とクエリ(`$c->param`・`query_parameters->get`、無いときは undef = `null`)、`render(..., status => N)`、Dancer の `status N;` と `set serializer => 'JSON'` での `return {...}`。経路引数は URL デコードする(Mojolicious・Dancer と同じ)。
- 訳せないもの(DB・関数呼び出し・`if`・`request.args['k']`・`path`/`float` 変換子・`Content-Type` 等のヘッダー)は 501 で、MIGRATION.md の「Routes answering 501」に経路と理由を出す。
- 実測(WSL Ubuntu-24.04): `examples/fw/{flask,bottle,mojolicious,dancer}` を変換して `cargo build`、curl で 8 経路×4 を確認。例: Flask `/items/7?q=x`→`{"id":7,"next":8,"q":"x"}`、`/items/abc`→404、`/search?page=3`→`"page":3`、`POST /items`→201+`x-kind: item`、`/gone`→410、`/db`→501。Perl は `/hello/A%20B`→`Hello, A B!`、`/items/7`→`{"id":"7","q":null}`。pytest 142件成功(`tests/test_fw.py` 追加)。
- 差・未了: JSON のキーは並べ替えて出す(Flask の既定と同じ、Bottle は元の順)。Flask/Perl の経路は Reaxt アクション(`reaxt-server`)には出さず RPoem のみ。Axum・Poem・Laravel への出力生成器はこのリポジトリに無いため、その確認は対象外。

**English**
- Added `pyweb.py`. Flask and Bottle apps are read with `ast` (never run) and converted to an RPoem server (`backend-pyweb/`). Flask used to be delegated to 2Poem; Flask and Bottle are now converted here directly (Django and FastAPI still go to 2Poem).
- Translated: strings, f-strings, `+` concatenation, `str()`, integer `+ - *`, route parameters (`<name>`; Flask `<int:x>` and Bottle `<x:int>` give 404 for non-digits), query values (Flask `request.args.get(k[, default][, type=int])`, Bottle `request.query.get(k)` and `request.query.k`), JSON from dict/list/`jsonify` (values may use route parameters and queries; a missing query is `null`), `(body, status)` and `(body, status, {headers})`, and `abort(N[, 'msg'])`.
- Perl extended: route parameters and query values inside JSON (`$c->param`, `query_parameters->get`; missing means undef = `null`), `render(..., status => N)`, Dancer `status N;` and `return {...}` under `set serializer => 'JSON'`. Route parameters are percent-decoded, as Mojolicious and Dancer do.
- Not translated (DB, function calls, `if`, `request.args['k']`, `path`/`float` converters, headers such as `Content-Type`): 501, listed with the reason under "Routes answering 501" in MIGRATION.md.
- Measured on WSL Ubuntu-24.04: `examples/fw/{flask,bottle,mojolicious,dancer}` converted, built with `cargo build`, 8 routes x 4 checked with curl. E.g. Flask `/items/7?q=x` -> `{"id":7,"next":8,"q":"x"}`, `/items/abc` -> 404, `/search?page=3` -> `"page":3`, `POST /items` -> 201 with `x-kind: item`, `/gone` -> 410, `/db` -> 501; Perl `/hello/A%20B` -> `Hello, A B!`, `/items/7` -> `{"id":"7","q":null}`. 142 pytest tests pass (`tests/test_fw.py` added).
- Differences / open: JSON keys are emitted sorted (Flask's default; Bottle keeps source order). Flask/Perl routes go to RPoem only, not to Reaxt actions (`reaxt-server`). This repository has no Axum, Poem or Laravel output generator, so that check does not apply.

## 2026-12-10 Flask・Bottle・Perl: 分岐・POST 本文・Reaxt アクション / Branches, POST bodies, Reaxt actions

**日本語**
- **分岐**: Flask・Bottle の `if`/`elif`/`else`(`not`・`and`・`or`、文字列や整数との `==`/`!=`、値の真偽)を Rust の `if` に訳す。`if` の後に続く文は else 側につなぐ。どの分岐でも return しない経路は 501。
- **POST 本文**: Flask `request.form.get(k[, 既定])`、`request.get_json()`/`request.json` とその別名の `.get(k)`(JSON 以外の要求は Flask と同じく 415)。Bottle `request.forms.get`・`request.json.get`(415 にはしない)。Perl は `$c->req->json->{k}`・Dancer `body_parameters->get(k)`(クエリ・form・JSON をまとめた入力から読み、JSON の数値はそのまま)。
- **JSON のキー順**: Flask は並べ替え(Flask の既定)、Bottle は元の順(生成物の `serde_json` に `preserve_order`)、Perl は並べ替え。
- **Reaxt アクション(RPoRea)**: Flask・Bottle・Perl の経路も `reaxt-server` のアクションに出す(`reaxt_bridge.py`)。固定の文字列・JSON・状態・ヘッダー・`abort` は本体ありで、ほかは 501 の TODO。RPoem 側(`backend-pyweb`・`backend-perl`)が完全な訳を持つ。
- **実測(WSL Ubuntu-24.04)**: 4つの見本の RPoem 出力をビルドして curl で確認した。Flask `/greet`→400 `{"error":"name required"}`、`?name=admin`→403、`?name=Bo`→`Hi Bo`、form→201 `{"kind":"form","title":"A b"}`、JSON `{"n":5,...}`→`{"msg":"hey","n":5}`、`{"n":0}`→422、form 本文→415。Bottle は `{"title":"A b","kind":"form"}`(元の順)。Mojolicious・Dancer は重複した form 値の後者(`z`)と、未指定の `null`。Reaxt 出力は4つともビルドし、Connect の呼び出しで GetRoot 200、GetStatus 200、GetGone 410、Items 201(Bottle は 200)、GetDb 501。pytest 145件成功。
- **差・未了**: Bottle に JSON 以外の本文で `request.json.get` を呼ぶと、元のアプリは 500、こちらは `null`。Mojolicious の `$c->req->json->{k}` は form 本文の値も読む(元は undef)。Reaxt アクションの JSON は型付けせず文字列で返す(`null` を含むため)。分岐・本文・経路引数の文字列を使う経路の Reaxt 側は 501。

**English**
- **Branches**: Flask/Bottle `if`/`elif`/`else` (`not`, `and`, `or`, `==`/`!=` against strings or ints, truthiness) become Rust `if`s; statements after an `if` continue on the else side. A path that returns nothing on some branch stays 501.
- **POST bodies**: Flask `request.form.get(k[, default])`, `request.get_json()`/`request.json` and aliases with `.get(k)` (non-JSON requests get 415, as in Flask); Bottle `request.forms.get` and `request.json.get` (no 415); Perl `$c->req->json->{k}` and Dancer `body_parameters->get(k)` (read from the merged query/form/JSON input; JSON numbers keep their type).
- **JSON key order**: Flask sorted (its default), Bottle source order (`preserve_order` on the generated `serde_json`), Perl sorted.
- **Reaxt actions (RPoRea)**: Flask, Bottle and Perl routes also become `reaxt-server` actions (`reaxt_bridge.py`). Literal text, JSON, status, headers and `abort` are ported; the rest are 501 TODOs. The RPoem side (`backend-pyweb`, `backend-perl`) holds the full translation.
- **Measured (WSL Ubuntu-24.04)**: the four samples' RPoem outputs were built and checked with curl: Flask `/greet` -> 400 `{"error":"name required"}`, `?name=admin` -> 403, `?name=Bo` -> `Hi Bo`, form -> 201 `{"kind":"form","title":"A b"}`, JSON `{"n":5,...}` -> `{"msg":"hey","n":5}`, `{"n":0}` -> 422, a form body -> 415; Bottle returns `{"title":"A b","kind":"form"}` (source order); Mojolicious and Dancer take the last duplicate form value (`z`) and give `null` when absent. All four Reaxt outputs built; Connect calls gave GetRoot 200, GetStatus 200, GetGone 410, Items 201 (Bottle 200), GetDb 501. 145 pytest tests pass.
- **Differences / open**: Bottle `request.json.get` with a non-JSON body gives 500 in the original but `null` here; Mojolicious `$c->req->json->{k}` also reads form values (undef in the original); Reaxt action JSON is an untyped string (it contains `null`); routes using branches, bodies or route-parameter strings are 501 on the Reaxt side.

## 2026-12-10 型付き Reaxt アクション・Blueprint・MethodView・本文の差の解消 / Typed Reaxt actions, Blueprint, MethodView, body fixes

**日本語**
- **(a)(b) Reaxt アクション**: `reaxt_bridge.py` を作り直した。Flask・Bottle・Perl の応答の木から、型付きのアクションを直接出す。入力は経路引数(`String`)とクエリ(`Option<String>`)の `wire_struct!`、出力は文字列か型付き JSON(`null`・未指定クエリは `Option<String>`、配列は `Vec<T>`)。分岐は Rust の `if`、4xx/5xx と `abort` は `Denied`、200 以外の 2xx は `action_status`、単一の応答のヘッダーは `action_reply`。int 変換子は数字以外で 404。本文(form/JSON)を読む経路は 501 のまま。
- **(c)** Bottle で JSON 以外の本文に `request.json.get` を使うと、元と同じ 500 にした。Mojolicious の `$c->req->json->{k}` は JSON 本文のときだけ値を返す(それ以外は undef = `null`)。
- **(d)** Flask の Blueprint(`Blueprint(url_prefix=)`、`register_blueprint(url_prefix=)` が優先、ファイルをまたいで名前で対応)と `MethodView`(`add_url_rule(view_func=X.as_view(..))`)に対応した。
- **実測(WSL Ubuntu-24.04)**: Reaxt は4つともビルドし、Connect の呼び出しで確認した。Flask は `GetItemsByItemId {"item_id":"7"}`→`{"id":7,"next":8,"q":null}`、`"abc"`→404、`GetGreet {}`→400 `name required`、`admin`→403、`Bo`→`"Hi Bo"`、`DeleteApiNotesByNoteId`→204、`GetGone`→410、`GetDb`→501。Perl は `GetItemsById`→`{"id":"7","q":null}`。RPoem は `/api/ping`→`{"pong":true}`、`/api/notes/5?mode=x`→`{"id":5,"mode":"x"}`、`/old/ping`→404、Bottle の form 本文の `api/echo`→500、Mojolicious→`{"n":null}`。pytest 147件成功。
- **未了**: Reaxt アクションで本文(form/JSON)を受ける経路、Bottle の `mount`/`merge`、Flask の `before_request` など。

**English**
- **(a)(b) Reaxt actions**: `reaxt_bridge.py` was rewritten to emit typed actions directly from the Flask/Bottle/Perl response trees. Input is a `wire_struct!` of path parameters (`String`) and query values (`Option<String>`); output is a string or typed JSON (`null` and absent queries as `Option<String>`, arrays as `Vec<T>`). Branches become Rust `if`s, 4xx/5xx and `abort` become `Denied`, a non-200 2xx uses `action_status`, and headers on a single-leaf handler use `action_reply`. Int converters answer 404 for non-digits. Routes reading request bodies (form/JSON) stay 501.
- **(c)** Bottle `request.json.get` with a non-JSON body now answers 500 like the original; Mojolicious `$c->req->json->{k}` only reads a JSON body (undef = `null` otherwise).
- **(d)** Flask Blueprints (`Blueprint(url_prefix=)`; `register_blueprint(url_prefix=)` wins; matched by name across files) and `MethodView` (`add_url_rule(view_func=X.as_view(..))`) are supported.
- **Measured (WSL Ubuntu-24.04)**: all four Reaxt outputs built and were checked with Connect calls: Flask `GetItemsByItemId {"item_id":"7"}` -> `{"id":7,"next":8,"q":null}`, `"abc"` -> 404, `GetGreet {}` -> 400 `name required`, `admin` -> 403, `Bo` -> `"Hi Bo"`, `DeleteApiNotesByNoteId` -> 204, `GetGone` -> 410, `GetDb` -> 501; Perl `GetItemsById` -> `{"id":"7","q":null}`. RPoem: `/api/ping` -> `{"pong":true}`, `/api/notes/5?mode=x` -> `{"id":5,"mode":"x"}`, `/old/ping` -> 404, Bottle `api/echo` with a form body -> 500, Mojolicious -> `{"n":null}`. 147 pytest tests pass.
- **Open**: request bodies in Reaxt actions, Bottle `mount`/`merge`, Flask `before_request` and similar hooks.

## 2026-12-10 Perl の under/group・Dancer の prefix、Reaxt の form 入力 / Perl under/group, Dancer prefix, form input in Reaxt

**日本語**
- **Mojolicious::Lite**: `under '/p';` を、囲む `group { ... }`(無ければファイルの残り)の経路の前に付ける。同じ階層で後の `under` は前を置き換え、入れ子は外から順につなぐ。`under '/p' => sub {...}` は認証などの関所なので、その後ろの経路は訳さず 501 にする。
- **Dancer**: `prefix '/p' => sub { ... };` はブロックの中、`prefix '/p';` は次の `prefix` まで(`prefix undef;` で解除)。
- **Reaxt の form 入力**: Flask・Bottle・Mojolicious の form の値(`request.form.get`・`request.forms.get`・`$c->param`)を、アクションの入力の `Option<String>` フィールドとして受ける。JSON 本文の値は型が決まらないので 501 のまま。
- **実測(WSL Ubuntu-24.04)**: RPoem では Mojolicious の `/admin`→`admin home`、`/admin/users/7`→`{"user":"7"}`、関所の後ろの `/secret/data`→501。Dancer の `/v/info`→`{"scope":"v"}`、`/w/ping`→`w-pong`、`/after`→`after`。Reaxt の `Form` は `{}`→`untitled`(Flask・Bottle)/`null`(Mojolicious)、`{"title":"T1"}`→`T1`。既存の見本の経路も再確認した。pytest 148件成功。
- **未了**: Reaxt での JSON 本文、Bottle の `mount`/`merge`、Flask の `before_request` などのフック、Mojolicious の `under` の関所の中身の変換。

**English**
- **Mojolicious::Lite**: `under '/p';` prefixes the routes in the enclosing `group { ... }` (or the rest of the file). A later `under` at the same level replaces the earlier one; nested levels join from the outside in. `under '/p' => sub {...}` is a gate (authentication and the like), so routes behind it are not translated and answer 501.
- **Dancer**: `prefix '/p' => sub { ... };` applies inside the block, and `prefix '/p';` applies until the next `prefix` (`prefix undef;` resets).
- **Form input in Reaxt**: form values in Flask, Bottle and Mojolicious (`request.form.get`, `request.forms.get`, `$c->param`) are received as `Option<String>` fields of the action input. JSON body values have no fixed type, so they stay 501.
- **Measured (WSL Ubuntu-24.04)**: RPoem: Mojolicious `/admin` -> `admin home`, `/admin/users/7` -> `{"user":"7"}`, `/secret/data` behind the gate -> 501; Dancer `/v/info` -> `{"scope":"v"}`, `/w/ping` -> `w-pong`, `/after` -> `after`. Reaxt `Form`: `{}` -> `untitled` (Flask, Bottle) / `null` (Mojolicious); `{"title":"T1"}` -> `T1`. The existing sample routes were rechecked. 148 pytest tests pass.
- **Open**: JSON bodies in Reaxt, Bottle `mount`/`merge`, Flask hooks such as `before_request`, translating the body of a Mojolicious `under` gate.

## 2026-12-10 Flask の before_request・Bottle の mount・要求ヘッダー / Flask before_request, Bottle mount, request headers

**日本語**
- **Flask `before_request`**: アプリの `@app.before_request` は全経路、Blueprint の `@bp.before_request` はその Blueprint の経路の前に、変換した経路の木へつなぐ(アプリ → Blueprint → 経路の順)。フックは `if` と `abort`・`return 応答` で書かれ、何も返さなければ経路へ進む。訳せないフックがあると、それが付く経路は安全のため 501(MIGRATION.md に理由)。
- **要求ヘッダー**: `request.headers.get('X'[, 既定])` を訳す(名前の大小は区別しない)。Reaxt アクションの入力にはヘッダーが無いため、ヘッダーを読む経路(フック経由を含む)の Reaxt 側は 501。
- **Bottle `mount`**: `parent.mount('/p', child)` で子アプリの経路を `/p` の下に置く。
- **実測(WSL Ubuntu-24.04、RPoem 出力)**: `/api/ping` はトークンなしで 401 `{"error":"bad token"}`、`X-Token: t1` で `{"pong":true}`、`/api/whoami` は `{"agent":"bot/1"}`、User-Agent なしで `unknown`、`DELETE /api/notes/5` はトークンなしで 401。Bottle は `/sub/hi`→`sub hi`、`/hi`→404。既存の見本の経路と Reaxt アクションも再確認した。pytest 149件成功。
- **差・未了**: Flask の `get_json()` の 415 判定は、フックより先に行われる(元はフックが先)。`after_request`・`teardown_request`・Bottle の `hook`・`merge`、Reaxt での JSON 本文は未対応。

**English**
- **Flask `before_request`**: an app-level `@app.before_request` is spliced in front of every route, and a Blueprint's `@bp.before_request` in front of that Blueprint's routes (app, then Blueprint, then the view). A hook is written with `if` plus `abort` or `return <response>`; when it returns nothing the view runs. If a hook cannot be translated, the routes it guards answer 501 for safety (with the reason in MIGRATION.md).
- **Request headers**: `request.headers.get('X'[, default])` is translated (names are case-insensitive). A Reaxt action input carries no headers, so routes reading headers (including through hooks) are 501 on the Reaxt side.
- **Bottle `mount`**: `parent.mount('/p', child)` serves the child app's routes under `/p`.
- **Measured (WSL Ubuntu-24.04, RPoem output)**: `/api/ping` gives 401 `{"error":"bad token"}` without a token and `{"pong":true}` with `X-Token: t1`; `/api/whoami` gives `{"agent":"bot/1"}`, or `unknown` without a User-Agent; `DELETE /api/notes/5` without a token gives 401. Bottle `/sub/hi` -> `sub hi`, `/hi` -> 404. The existing sample routes and the Reaxt actions were rechecked. 149 pytest tests pass.
- **Differences / open**: Flask's `get_json()` 415 check runs before the hooks (the original runs hooks first). `after_request`, `teardown_request`, Bottle `hook` and `merge`, and JSON bodies in Reaxt are not handled.

## 2026-12-10 after_request・Bottle の hook・415 の順序 / after_request, Bottle hooks, 415 ordering

**日本語**
- **`get_json()` の 415 判定**: 経路の処理の位置で行うようにし、`before_request` のフックの後になった(元の Flask と同じ順)。Bottle の 500 も同じ。
- **Flask `after_request`**: `resp.headers['K'] = 'v'` / `resp.headers.set('K', 'v')` のあと `return resp` するだけのフックを、全応答(`abort` やエラーを含む)のヘッダーに訳す。複数あるときは Flask と同じく登録の逆順で実行し、最初に登録したものの値が残る。
- **Bottle `hook`**: `@app.hook('before_request')`(`abort` で止める)と `@app.hook('after_request')`(`response.set_header` / `response.headers[..] =`)に対応。`mount` した子アプリは自分のフックだけを使う。モジュールの `@hook(...)` は既定のアプリのもの。
- **Reaxt**: 分岐があってもヘッダー付きの応答を `action_reply` で出すようにした(`after_request` のヘッダーが全アクションに付く)。
- **実測(WSL Ubuntu-24.04)**: Flask `/`・`/gone` に `x-app: flask-sample`、`POST /api/data` はトークンなしで 401(フックが先)、トークンありで form 本文なら 415、JSON なら `{"got":3}`。Bottle `/` に `x-app: bottle-sample`、`/sub/hi` は `k` なしで 403、`?k=1` で 200(子は親のヘッダーを付けない)。Reaxt の既存の呼び出しも再確認した。pytest 150件成功。
- **差・未了**: 415・500・int 変換子の 404 の応答には `after_request` のヘッダーを付けない(元の Flask は 415 にも付ける)。Reaxt での JSON 本文、Mojolicious の `under` の関所の中身の変換は未了。

**English**
- **`get_json()` 415 check**: now made where the view runs, so it comes after any `before_request` hook (the same order as Flask). The same goes for Bottle's 500.
- **Flask `after_request`**: a hook that only does `resp.headers['K'] = 'v'` / `resp.headers.set('K', 'v')` and then `return resp` is translated into headers on every response (including `abort` and errors). Several hooks run in reverse registration order, as in Flask, so the first-registered value is kept.
- **Bottle `hook`**: `@app.hook('before_request')` (stopping with `abort`) and `@app.hook('after_request')` (`response.set_header` / `response.headers[..] =`) are supported. An app attached with `mount` uses only its own hooks; module-level `@hook(...)` belongs to the default app.
- **Reaxt**: responses with headers are emitted with `action_reply` even inside branches (so `after_request` headers reach every action).
- **Measured (WSL Ubuntu-24.04)**: Flask `/` and `/gone` carry `x-app: flask-sample`; `POST /api/data` gives 401 without a token (the hook runs first), 415 with a token and a form body, and `{"got":3}` with JSON. Bottle `/` carries `x-app: bottle-sample`; `/sub/hi` gives 403 without `k` and 200 with `?k=1` (the child does not get the parent's header). The existing Reaxt calls were rechecked. 150 pytest tests pass.
- **Differences / open**: the 415, 500 and int-converter 404 responses do not get `after_request` headers (Flask does add them to the 415). JSON bodies in Reaxt and translating the body of a Mojolicious `under` gate are still open.

## 2026-12-10 エラー応答にも after_request のヘッダー / after_request headers on error responses

**日本語**
- 415(`get_json()`)・500(Bottle の JSON)・int 変換子の 404 の応答にも `after_request` のヘッダーを付けるようにした(Flask と同じ)。
- 実測(WSL): `/items/abc` 404・`/items/7` 200・トークンありの form 本文の `POST /api/data` 415 のすべてに `x-app: flask-sample`。既存の見本も再確認した。pytest 151件成功。
- 未了: Reaxt での JSON 本文、Mojolicious の `under` の関所(sub)の中身の変換。

**English**
- The 415 (`get_json()`), 500 (Bottle JSON) and int-converter 404 responses now carry `after_request` headers too (as in Flask).
- Measured (WSL): `/items/abc` 404, `/items/7` 200 and a form-body `POST /api/data` with a token (415) all carry `x-app: flask-sample`. The existing samples were rechecked. 151 pytest tests pass.
- Open: JSON bodies in Reaxt; translating the body of a Mojolicious `under` gate (sub).

## 2026-12-10 Mojolicious の under の関所の中身を変換 / Mojolicious under gate bodies translated

**日本語**
- `under '/p' => sub ($c) { ... }` の中身が次の形なら訳す: `return 1;`、または `return 1 if|unless 条件;`(条件は `$c->param('k')` か `$c->req->headers->header('X')` と文字列の `eq`/`ne`)のあと、任意で `$c->render(...)` を1つ、最後に `return undef;`(`return;`・`return 0;` も可)。条件を満たせば経路へ進み、満たさなければ render の応答、render が無ければ 404。それ以外の関所(`session` など)は従来どおり 501。
- 実測(WSL): `/vip/hello` はトークンなしで 401 `{"error":"denied"}`、`X-Token: t1` で `vip Al`、`/key/x` は `k` なしで 404、`?k=ok` で `key ok`。既存の見本も再確認した。pytest 152件成功。
- 差: 関所の 404 の本文は `Not Found`(Mojolicious は not_found の HTML ページ)。関所で `stash` に値を入れる形、2重の関所は未対応。ヘッダーを読む関所の後ろの経路は Reaxt 側では 501。

**English**
- The body of `under '/p' => sub ($c) { ... }` is translated when it is `return 1;`, or `return 1 if|unless COND;` (COND compares `$c->param('k')` or `$c->req->headers->header('X')` with a string via `eq`/`ne`), optionally one `$c->render(...)`, and a final `return undef;` (`return;` and `return 0;` also work). When the condition holds the route runs; otherwise the rendered response, or 404 without a render. Other gates (such as `session`) stay 501.
- Measured (WSL): `/vip/hello` gives 401 `{"error":"denied"}` without a token and `vip Al` with `X-Token: t1`; `/key/x` gives 404 without `k` and `key ok` with `?k=ok`. The existing samples were rechecked. 152 pytest tests pass.
- Differences: the gate's 404 body is `Not Found` (Mojolicious renders its not_found HTML page). Gates that put values in the `stash`, and two gates in a row, are not handled. Routes behind a header-reading gate are 501 on the Reaxt side.

## 2026-12-10 調査と出典 / Research and sources

**日本語**
- 調べたこと: Mojolicious の `under` が偽を返したときの動き、stash、Flask の `get_json()` の 415 と `after_request`、GitHub で同種の変換器(Flask から Rust へ等)。
- 出典:
  - Mojolicious Routing ガイド https://docs.mojolicious.org/Mojolicious/Guides/Routing / https://metacpan.org/pod/Mojolicious::Guides::Routing
  - `under` は 1 を返すと次へ進む(Google Groups) https://groups.google.com/g/mojolicious/c/dPxnLd8LzA4
  - `under` で render して undef を返すと 404 になる例 https://gist.github.com/eviltik/c55dcaf376867b51bb3d
  - `under` で入れた stash が `to` の値で上書きされる話 https://groups.google.com/g/mojolicious/c/J1xplTMExDE/m/grshwXsRBQAJ
  - Controller.pm(出力が無いと `reply->not_found`)https://sources.debian.org/src/libmojolicious-perl/7.21%2Bdfsg-1/lib/Mojolicious/Controller.pm
  - Flask のエラー処理 https://flask.palletsprojects.com/errorhandling/ 、`get_json` の 415 の解説 https://mojoauth.com/dev-guides/parse-and-generate-json-with-flask
- 取り入れた点: 関所が render せず偽を返すと 404(実装済みの動きと一致)。`get_json()` は Content-Type が JSON でないと 415(Werkzeug 2.3 以降、実装済み)。
- 取り入れなかった点と理由: (a) 関所の 404 を Mojolicious の not_found の HTML ページにすること。ページは Mojolicious 本体のテンプレート(Artistic License 2.0)で、丸写しはしない方針。版や開発/本番モードでも中身が変わるため、本文は `Not Found` のまま。(b) 関所の stash。上の出典のとおり、stash は経路の `to` で上書きされることがあり、静的に正しく決められない形がある。誤訳を避けて未対応(501)のまま。(c) `after_request` が `abort` などのエラー応答にも付くかは、公式文書では今回確かめられなかった。Flask の処理の流れ(エラー応答も最後の処理を通る)に基づいて付けている。(d) GitHub 検索(gh)では Flask→Rust の同種の変換器は見つからなかった。
- 未了: Reaxt での JSON 本文(値の型の決め方が未決)。

**English**
- Researched: what Mojolicious does when an `under` callback returns false, the stash, Flask `get_json()` 415 and `after_request`, and similar converters on GitHub (such as Flask to Rust).
- Sources: the URLs listed in the Japanese section above (Mojolicious Routing guide, Google Groups threads, a gist, Controller.pm, the Flask error-handling docs, and a `get_json` 415 explainer).
- Adopted: a gate that returns false without rendering gives 404 (matches what is already implemented); `get_json()` gives 415 for a non-JSON Content-Type (Werkzeug 2.3 and later; already implemented).
- Not adopted, and why: (a) Mojolicious's not_found HTML page for the gate 404. It is a template in Mojolicious itself (Artistic License 2.0), we do not copy external code, and its content changes with the version and with development/production mode, so the body stays `Not Found`. (b) The gate stash. As the sources show, stash values can be overwritten by the route's `to`, so some forms cannot be decided statically; to avoid a wrong translation it stays unsupported (501). (c) Whether `after_request` also applies to error responses such as `abort` could not be confirmed in the official docs this time; we add the headers based on Flask's dispatch flow (error responses also pass through the final step). (d) A GitHub search with gh found no similar Flask-to-Rust converter.
- Open: JSON bodies in Reaxt (how to type the values is undecided).

## 2026-12-10 Reaxt での JSON 本文 / JSON bodies in Reaxt

**日本語**
- Flask・Bottle の JSON 本文の値(`request.get_json().get(k)` など)を、Reaxt アクションの入力のフィールドとして受けるようにした。型は使い方で決める: 整数と比べる値は `Option<i64>`、文字列と比べる値や文字列に埋め込む値は `Option<String>`。比べず返すだけ・真偽を見るだけの値は、元はどの型でも受けるため型が決まらず、安全のため 501 のまま。両方の使い方をする値も 501。
- RPoem 側も、JSON の値と整数の比較(`data.get('n') == 3`)を訳すようにした(Python と同じく 3 と 3.0 は等しく、文字列 "3" とは等しくない)。
- Connect の入力は常に JSON なので、Reaxt 側では 415/500 の判定は出ない。
- 実測(WSL): RPoem の `POST /score` は `{"level":3}`→`max for Al`、`3.0`→同じ、`"3"`→`level for Al`、なし→`level for Al`。Reaxt の `Score` は `{"level":3,"user":"Al"}`→`"max for Al"`、`{"level":1}`→`"level for Al"`、`{}`→`"level for None"`、`{"level":"3"}`→400 invalid_argument。既存の見本も再確認した。pytest 153件成功。
- 差: Reaxt では型の違う値(例: 整数の所に文字列)は 400 になる(元の Flask は比較が偽になるだけ)。

**English**
- JSON body values in Flask and Bottle (such as `request.get_json().get(k)`) are now received as input fields of the Reaxt action. The type comes from how the value is used: compared with an int -> `Option<i64>`; compared with a string or put into text -> `Option<String>`. A value that is only echoed or tested for truth accepts any JSON type in the original, so its type cannot be fixed and the action stays 501 for safety; a value used both ways is also 501.
- The RPoem side now also translates comparing a JSON value with an int (`data.get('n') == 3`); as in Python, 3 and 3.0 are equal and the string "3" is not.
- A Connect input is always JSON, so the 415/500 checks never fire on the Reaxt side.
- Measured (WSL): RPoem `POST /score` gives `max for Al` for `{"level":3}` and for `3.0`, and `level for Al` for `"3"` and when absent. Reaxt `Score` gives `"max for Al"` for `{"level":3,"user":"Al"}`, `"level for Al"` for `{"level":1}`, `"level for None"` for `{}`, and 400 invalid_argument for `{"level":"3"}`. The existing samples were rechecked. 153 pytest tests pass.
- Difference: in Reaxt a value of the wrong type (such as a string where an int is expected) gives 400; in Flask the comparison is simply false.

## 2026-12-10 Mojolicious の JSON 本文を Reaxt でも / Mojolicious JSON bodies in Reaxt too

**日本語**
- Mojolicious の `$c->req->json->{k}` を文字列に埋め込む経路は、Reaxt でも `Option<String>` の入力として受ける(Flask・Bottle と同じ「使い方で型を決める」方法)。返すだけの値は型が決まらないので 501 のまま。
- 実測(WSL): RPoem の `POST /hi` は JSON `{"who":"Al"}`→`hi Al`、form 本文→`hi `。Reaxt の `Hi` は `{"who":"Al"}`→`"hi Al"`、`{}`→`"hi "`、`{"who":5}`→400。既存の見本も再確認した。pytest 154件成功。
- 調査(出典): Mojolicious の `req->json` は本文が正しい JSON でないとき undef を返す。Content-Type を見るかは資料によって書き方が違う(https://mojoauth.com/dev-guides/parse-and-generate-json-with-mojolicious 、https://groups.google.com/g/mojolicious/c/_r-tzqKKtGI 、https://metacpan.org/release/SRI/Mojolicious-9.31/view/lib/Mojo/Message/Request.pm)。
- 取り入れなかった点: こちらは Content-Type が JSON のときだけ値を読む。元が Content-Type を見ないなら、JSON 以外の Content-Type で送られた JSON 本文で違いが出る。本文を読む順の作り直しが要るので、この差は記録だけにした。Perl の数値(JSON の 5)は Reaxt では文字列の欄に入らず 400 になる(元は "5" と表示)。Dancer2 の `body_parameters` については資料が見つからなかった。

**English**
- Routes that put Mojolicious `$c->req->json->{k}` into text now receive it in Reaxt too, as an `Option<String>` input (the same typed-by-use approach as Flask and Bottle). Values that are only echoed have no fixed type and stay 501.
- Measured (WSL): RPoem `POST /hi` gives `hi Al` for JSON `{"who":"Al"}` and `hi ` for a form body. Reaxt `Hi` gives `"hi Al"` for `{"who":"Al"}`, `"hi "` for `{}`, and 400 for `{"who":5}`. The existing samples were rechecked. 154 pytest tests pass.
- Research (sources): Mojolicious `req->json` returns undef when the body is not valid JSON. Sources disagree on whether it checks the Content-Type (the URLs listed in the Japanese section above).
- Not adopted: we read the value only when the Content-Type is JSON. If the original ignores the Content-Type, a JSON body sent with another Content-Type behaves differently. Fixing that means reworking the order in which the body is read, so the difference is recorded only. A Perl number (JSON 5) does not fit the string field in Reaxt and gives 400 (the original prints "5"). No sources were found on Dancer2 `body_parameters`.

## 2026-12-10 Bottle の merge / Bottle merge

**日本語**
- `parent.merge(child)` に対応した。子の経路は前置きなしでそのまま親に入る。要求を受けるのは親なので、`before_request`・`after_request` のフックは親のものを使う(`mount` の子は自分のフックだけ、とは逆)。
- 実測(WSL): Bottle の `/extra` は `extra` と `x-app: bottle-sample`(親の after_request)、`mount` の子 `/sub/hi?k=1` には付かない。既存の見本も再確認した。pytest 155件成功。
- 調査(出典): Bottle API の `merge` は「経路は持ち主を保つ(Route.app は変えない)」https://bottlepy.org/docs/dev/api.html 、`mount` では親のプラグインは子の経路に掛からない https://bottle.readthedocs.io/en/latest/api.html 、変更履歴 https://github.com/bottlepy/bottle/blob/master/docs/changelog.rst 。
- 取り入れた点: merge は前置きなし。採否の注意: merge した経路のフックが親になるのは、要求を処理する親のアプリがフックを呼ぶという Bottle のコードの流れに基づく判断で、公式文書には明記が無かった(未確認として記録)。プラグインは変換の対象外。

**English**
- `parent.merge(child)` is supported. The child's routes join the parent with no prefix. The parent handles the request, so the parent's `before_request` and `after_request` hooks apply (the opposite of a `mount`ed child, which keeps only its own hooks).
- Measured (WSL): Bottle `/extra` returns `extra` with `x-app: bottle-sample` (the parent's after_request); the mounted child `/sub/hi?k=1` does not get it. The existing samples were rechecked. 155 pytest tests pass.
- Research (sources): the Bottle API says `merge` keeps each route's owner (Route.app is unchanged), and that a parent's plugins do not apply to a mounted child's routes; see also the changelog (URLs in the Japanese section above).
- Adopted: merge adds no prefix. Caveat: that merged routes run the parent's hooks is a judgement based on Bottle's code flow (the app handling the request calls the hooks); the official docs do not state it, so it is recorded as unconfirmed. Plugins are out of scope for the conversion.

## 2026-12-10 Flask の errorhandler / Flask errorhandler

**日本語**
- `@app.errorhandler(N)`・`@bp.errorhandler(N)`・`@bp.app_errorhandler(N)` に対応した(状態コードの数値のみ)。経路やフックの `abort(N)` は、その関数の応答に置き換える。Blueprint の経路では Blueprint の関数が先、無ければアプリの関数。関数の返す状態をそのまま使う(状態を書かなければ 200、Flask と同じ)。訳せない関数があると、`abort(N)` を持つ経路は 501。
- 実測(WSL): `/greet?name=admin` は 403 `{"error":"no entry"}` + `x-app`、Reaxt の `GetGreet {"name":"admin"}` は 403 `{"code":"permission_denied","message":"no entry"}`。既存の見本も再確認した。pytest 156件成功。
- 調査(出典): Flask のエラー処理 https://flask.palletsprojects.com/errorhandling/ (Blueprint の 404 ハンドラーは、経路が決まる前の 404 には効かない。`app_errorhandler` は全要求に効く)、https://sources.debian.org/src/flask/3.1.3-1/docs/errorhandling.rst 、テスト https://sources.debian.org/src/flask/3.1.3-1/tests/test_user_error_handler.py 。
- 取り入れなかった点・未了: 例外クラスへのハンドラー、引数 `e` を使う関数(`e.description` など)は 501。経路に一致しない URL の 404 と int 変換子の 404 には、アプリの 404 ハンドラーをまだ使わない(生成サーバーの共通の 404 を通るため)。

**English**
- `@app.errorhandler(N)`, `@bp.errorhandler(N)` and `@bp.app_errorhandler(N)` are supported (numeric status codes only). An `abort(N)` in a route or hook is replaced by that function's response. For a Blueprint route the Blueprint's function wins, then the app's. The status the function returns is used as is (200 when none is given, as in Flask). If the function cannot be translated, routes with `abort(N)` are 501.
- Measured (WSL): `/greet?name=admin` gives 403 `{"error":"no entry"}` with `x-app`; Reaxt `GetGreet {"name":"admin"}` gives 403 `{"code":"permission_denied","message":"no entry"}`. The existing samples were rechecked. 156 pytest tests pass.
- Research (sources): Flask error handling (a Blueprint 404 handler does not apply to the 404 raised before routing picks a Blueprint; `app_errorhandler` applies to every request), plus the errorhandling docs source and the Flask test file (URLs in the Japanese section above).
- Not adopted / open: handlers for exception classes and functions that use the `e` argument (such as `e.description`) are 501. The app's 404 handler is not yet used for unmatched URLs or the int-converter 404 (those go through the generated server's shared 404).

## 2026-12-11 Flask の 404 ハンドラーを経路なしの URL と int 変換子にも / Flask 404 handler for unmatched URLs and int converters

**日本語**
- アプリの `@app.errorhandler(404)` を、どの経路にも一致しない URL(RPoem のルーターの `fallback`)と、int 変換子に合わない値(`/items/abc`)にも使うようにした。Flask と同じく、アプリの `before_request` を先に通し、`after_request` のヘッダーを付ける。
- 実測(WSL): `/nope`→404 `{"error":"no such page"}` + `x-app`、`/items/abc`→同じ、`/status`→200。既存の見本も再確認した。pytest 157件成功。
- 制約: RPoem のルーターの `fallback` は GET/HEAD だけなので、`POST /nope` はルーターの 404 `{"error":"not found"}` のまま(元の Flask はハンドラーの応答)。405 も同じくルーターのまま。
- 調査(出典): Flask のエラー処理 https://flask.palletsprojects.com/errorhandling/ (経路の 404 も汎用ハンドラーに入る)。RPoem の `Router::fallback`(`crates/open-runo-router/src/hyper_compat.rs`、GET/HEAD のみ)。`before_request` が経路の 404 の前に動くのは Flask の処理の流れ(preprocess → dispatch で routing_exception を送出)に基づく判断で、公式文書の明記は確認できなかった。

**English**
- The app's `@app.errorhandler(404)` now also answers URLs that match no route (RPoem's router `fallback`) and values that fail an int converter (`/items/abc`). As in Flask, the app's `before_request` hooks run first and `after_request` headers are added.
- Measured (WSL): `/nope` -> 404 `{"error":"no such page"}` with `x-app`, `/items/abc` -> the same, `/status` -> 200. The existing samples were rechecked. 157 pytest tests pass.
- Limit: RPoem's router `fallback` covers GET/HEAD only, so `POST /nope` still gets the router's 404 `{"error":"not found"}` (Flask would use the handler). 405 also stays the router's.
- Research (sources): Flask error handling (routing 404s also reach generic handlers); RPoem `Router::fallback` (`crates/open-runo-router/src/hyper_compat.rs`, GET/HEAD only). That `before_request` runs before the routing 404 is a judgement based on Flask's flow (preprocess, then dispatch raises routing_exception); the official docs do not state it explicitly.

## 2026-12-11 例外クラスごとのハンドラーと teardown_request / Exception-class handlers and teardown_request

**日本語**
- **例外クラス**: `@app.errorhandler(クラス)` に対応した。経路の `raise X(...)` は、プロジェクト内の `class X(基底)` をたどって一番近いハンドラーを使う(Flask と同じく最も具体的なもの)。無ければ `Exception` のハンドラー、それも無ければ 500 `Internal Server Error`。Werkzeug の `NotFound`・`Forbidden` などは `abort(N)` と同じに扱い、状態コード → そのクラス → `HTTPException` → `Exception` の順で探す。組み込み例外(`ValueError` など)を投げ、組み込みの基底クラス(`LookupError` など)のハンドラーがあるときは、継承を再現していないため 501。
- **teardown_request / teardown_appcontext**: 応答の後に動き、応答を変えないので訳さない。中身が `pass` だけでなければ MIGRATION.md の「Not ported」に関数名と行を出す(手で移す)。
- 実測(WSL): `/buy/0`(`OutOfStock` は `ShopError` の子)→409 `{"error":"shop"}`、`/buy/13`(`ValueError`)→500、`/buy/5`→200。Reaxt は 409・500・200。MIGRATION.md に `close_db` が出る。既存の見本も再確認した。pytest 159件成功。
- 調査(出典): Flask のエラー処理 https://flask.palletsprojects.com/errorhandling/ と https://sources.debian.org/src/flask/3.1.3-1/docs/errorhandling.rst (まず状態コード、次にクラス階層で最も具体的なもの。HTTPException と Exception の両方があれば HTTPException が優先。ハンドラーが無い例外は 500)、テスト https://sources.debian.org/src/flask/3.1.3-1/tests/test_user_error_handler.py 、MRO の探し方の報告 https://gist.github.com/danielknell/2e1021656f92e77bd748a1013d6942c1 。
- 取り入れた点: 探す順(状態コード → クラス → 汎用)。取り入れなかった点: 多重継承と組み込み例外の継承は再現せず、迷う場合は 501。Reaxt では 409 が `internal` の code になる(Reaxt 側の対応表による)。teardown の戻り値が無視される点は資料で確認できず、Flask の処理の流れに基づく判断。

**English**
- **Exception classes**: `@app.errorhandler(Class)` is supported. For a `raise X(...)` in a route, the project's `class X(Base)` chain is walked and the nearest handler is used (the most specific, as in Flask). Without one, the `Exception` handler is used, and without that the answer is 500 `Internal Server Error`. Werkzeug's `NotFound`, `Forbidden` and the like are treated like `abort(N)`, looked up by status code, then that class, then `HTTPException`, then `Exception`. Raising a builtin (such as `ValueError`) when a handler for a builtin base (such as `LookupError`) exists gives 501, since builtin inheritance is not modelled.
- **teardown_request / teardown_appcontext**: they run after the response and cannot change it, so they are not translated. Unless the body is just `pass`, the function name and line are listed under "Not ported" in MIGRATION.md (to port by hand).
- Measured (WSL): `/buy/0` (`OutOfStock` subclasses `ShopError`) -> 409 `{"error":"shop"}`, `/buy/13` (`ValueError`) -> 500, `/buy/5` -> 200; Reaxt gives 409, 500 and 200; MIGRATION.md lists `close_db`. The existing samples were rechecked. 159 pytest tests pass.
- Research (sources): Flask error handling and its docs source (status code first, then the most specific class in the hierarchy; with both HTTPException and Exception handlers, HTTPException wins; unhandled exceptions give 500), the Flask test file, and a report on the MRO lookup (URLs in the Japanese section above).
- Adopted: the lookup order (status code, class, generic). Not adopted: multiple inheritance and builtin exception inheritance are not modelled; unclear cases are 501. In Reaxt a 409 carries the code `internal` (Reaxt's own mapping). That a teardown's return value is ignored was not confirmed in the sources; it is a judgement based on Flask's flow.

## 2026-12-11 全メソッドの 404 ハンドラー・Mojolicious の req->json / 404 handler for every method, Mojolicious req->json

**日本語**
- **RPoem に `Router::not_found` を追加**(RPoem 67c1ba6): どの経路の形にも一致しない要求を、メソッドに関係なく受ける。経路の形はあってメソッドが違う要求は、これまでどおりルーターの 405。ルーターの試験 17件成功。
- 2RPoRea は Flask の `@app.errorhandler(404)` を、`fallback`(GET/HEAD のみ)ではなく `not_found` に渡すようにした。**この出力には 67c1ba6 以降の RPoem が要る。**
- **Mojolicious の `$c->req->json->{k}`**: Content-Type に関係なく本文を JSON として読む(multipart は undef、JSON のオブジェクトでなければ undef)。`$c->param` などの入力は、これまでどおり Content-Type で読む。本文は一度だけ読む。
- 実測(WSL、RPoem 67c1ba6 でビルド): `POST /nope`→404 `{"error":"no such page"}`(以前はルーターの `{"error":"not found"}`)。`/nope`・`/items/abc` も同じ。Mojolicious の `/hi` は、JSON 本文なら Content-Type が `application/json` でも `text/plain` でも `hi Al`、form 本文は `hi `。既存の見本も再確認した。pytest 159件成功。
- 調査(出典): Mojo::Message::Request https://metacpan.org/release/SRI/Mojolicious-9.31/view/lib/Mojo/Message/Request.pm 、解説 https://mojoauth.com/dev-guides/parse-and-generate-json-with-mojolicious (正しくない JSON は undef)。採否: Content-Type を見ない動きは Mojo::Message の `json` が本文をそのまま解析する作りに基づく判断で、資料によって説明が違う点は記録だけにした。

**English**
- **`Router::not_found` added to RPoem** (RPoem 67c1ba6): handles requests of any method whose path matches no route; a path that exists under another method still gets the router's 405. 17 router tests pass.
- 2RPoRea now passes Flask's `@app.errorhandler(404)` to `not_found` instead of `fallback` (GET/HEAD only). **This output needs RPoem 67c1ba6 or later.**
- **Mojolicious `$c->req->json->{k}`**: the body is read as JSON whatever the Content-Type (multipart gives undef, and so does a body that is not a JSON object). Inputs such as `$c->param` are still read by Content-Type. The body is read once.
- Measured (WSL, built with RPoem 67c1ba6): `POST /nope` -> 404 `{"error":"no such page"}` (previously the router's `{"error":"not found"}`); `/nope` and `/items/abc` give the same. Mojolicious `/hi` gives `hi Al` for a JSON body with either `application/json` or `text/plain`, and `hi ` for a form body. The existing samples were rechecked. 159 pytest tests pass.
- Research (sources): Mojo::Message::Request and a JSON explainer (invalid JSON gives undef), URLs in the Japanese section above. Decision: ignoring the Content-Type is a judgement based on Mojo::Message's `json` parsing the body as is; the sources disagree, which is recorded only.

## 2026-12-11 返すだけの JSON 値を Reaxt で受ける / Echo-only JSON values in Reaxt

**日本語**
- **Reaxt に `impl Wire for LightValue` を追加**(Reaxt ba2ab20): どんな JSON 値もそのまま受けて返す(GraphQL では `JSON` スカラー)。試験成功。
- 2RPoRea は、型が決まらない JSON 本文の値(返すだけ・真偽を見るだけ)を、これまでの 501 ではなく `Option<reaxt_actions::LightValue>` の入力として受ける。真偽は Python と同じ(null・false・0・""・[]・{} が偽)。整数と文字列の両方として使う値は、これまでどおり 501。**この出力には ba2ab20 以降の Reaxt が要る。**
- 実測(WSL、Reaxt ba2ab20 でビルド): Flask の `ApiEcho` は `{"n":5,"msg":"hi"}`→`{"msg":"hi","n":5}`、`{"n":[1,{"a":true}]}`→そのまま返し `msg` は null、`{"n":0}`・`{"n":""}`・`{}`→422。既存の Reaxt の呼び出しも再確認した(30件 200)。pytest 159件成功。
- 調査: Reaxt の Wire 型の一覧(`reaxt-actions/src/lib.rs`)に汎用の JSON 値が無いことを確かめ、RJSON の `LightValue`(既に `pub use` 済み)を使った。採否: `serde_json::Value` は Reaxt が依存しないため使わない。Mojolicious の返すだけの値(`jqopt`)は、まだ 501。

**English**
- **`impl Wire for LightValue` added to Reaxt** (Reaxt ba2ab20): any JSON value is received and returned as is (a `JSON` scalar in GraphQL). Test passes.
- 2RPoRea now receives JSON body values of unknown type (only echoed or tested for truth) as `Option<reaxt_actions::LightValue>` inputs instead of answering 501. Truthiness follows Python (null, false, 0, "", [] and {} are false). A value used as both an int and a string is still 501. **This output needs Reaxt ba2ab20 or later.**
- Measured (WSL, built with Reaxt ba2ab20): Flask `ApiEcho` gives `{"msg":"hi","n":5}` for `{"n":5,"msg":"hi"}`, echoes `{"n":[1,{"a":true}]}` with `msg` null, and gives 422 for `{"n":0}`, `{"n":""}` and `{}`. The existing Reaxt calls were rechecked (30 x 200). 159 pytest tests pass.
- Research: confirmed that Reaxt's Wire types (`reaxt-actions/src/lib.rs`) had no generic JSON value, and used RJSON's `LightValue` (already re-exported). Decision: `serde_json::Value` is not used because Reaxt does not depend on it. Mojolicious echo-only values (`jqopt`) are still 501.

## 2026-12-11 Mojolicious の返すだけの値・Dancer の JSON 本文・e 引数の errorhandler / Mojolicious echo-only values, Dancer JSON bodies, errorhandlers using e

**日本語**
- **Mojolicious の返すだけの `$c->req->json->{k}`**: Reaxt でも `Option<LightValue>` の入力として受ける(以前は 501)。実測: `ApiEcho` は `{"n":5}`→`{"n":5}`、`{"n":{"a":[1]}}`→そのまま、`{}`→`{"n":null}`。
- **Dancer の JSON 本文**: `set serializer => 'JSON'` のとき、`body_parameters->get(k)` と `request->data->{k}` は本文を JSON として読む(Content-Type に関係なく、multipart は除く)。POST・PUT・PATCH・DELETE で、空でない本文が正しい JSON でなければ 500。JSON の配列は値なし(null)。実測(RPoem): `/data` は JSON 本文で `{"n":5,"who":"Al"}`、`text/plain` の JSON でも `who` が読める、form 本文は 500、本文なしは null、`[1]` は null。Reaxt の `Data` は 200。
- **e 引数を使う errorhandler**: 関数の引数の `e.code`・`e.name`・`e.description`・`str(e)` を、変換時に分かる値に置き換える。`abort(N, 'msg')` では `e.description` が msg、`str(e)` は `N 理由: msg`。`raise X('m')` では `str(e)` が m。メッセージの無い `abort(N)` の `e.description` は Werkzeug の既定の文で、外部の文を写さないため 501。ほかの使い方も 501。実測: `/tea` は 418 `{"error":"short and stout"}`、`/gone` は 410 `{"code":410,"name":"Gone"}`、Reaxt は 418・410。
- 既存の見本も再確認した(RPoem 31件・Reaxt 30件の 200)。pytest 160件成功。
- 調査(出典): Dancer2 の Request.pm の `deserialize`(serializer があれば multipart 以外の本文を解析し、失敗は 500、結果で body_parameters を置き換える)https://fastapi.metacpan.org/source/CROMEDOME/Dancer2-1.1.0/lib/Dancer2/Core/Request.pm 、https://sources.debian.org/data/main/libd/libdancer2-perl/2.0.1-1/lib/Dancer2/Core/Request.pm 、Dancer2::Serializer::JSON https://www.metacpan.org/pod/Dancer2::Serializer::JSON 、解説 https://mojoauth.com/dev-guides/parse-and-generate-json-with-dancer2 。採否: `content_type 'application/json'` が要るとする解説は、ソースと食い違うので採らない。Dancer1 の書き方は対象外。`ANY` の経路は GET でも本文を検査する(Dancer2 は GET を検査しない)差が残る。

**English**
- **Mojolicious echo-only `$c->req->json->{k}`**: received in Reaxt too, as an `Option<LightValue>` input (previously 501). Measured: `ApiEcho` gives `{"n":5}` for `{"n":5}`, echoes `{"n":{"a":[1]}}`, and gives `{"n":null}` for `{}`.
- **Dancer JSON bodies**: with `set serializer => 'JSON'`, `body_parameters->get(k)` and `request->data->{k}` read the body as JSON whatever the Content-Type (multipart aside). For POST, PUT, PATCH and DELETE, a non-empty body that is not valid JSON gives 500. A JSON array has no values (null). Measured (RPoem): `/data` gives `{"n":5,"who":"Al"}` for a JSON body; `who` is also read from JSON sent as `text/plain`; a form body gives 500; no body gives nulls; `[1]` gives nulls. Reaxt `Data` gives 200.
- **errorhandlers using `e`**: `e.code`, `e.name`, `e.description` and `str(e)` on the handler's argument are replaced by values known at convert time. With `abort(N, 'msg')`, `e.description` is msg and `str(e)` is `N Reason: msg`. With `raise X('m')`, `str(e)` is m. For `abort(N)` without a message, `e.description` is Werkzeug's own default text, which we do not copy, so it is 501; other uses are 501 too. Measured: `/tea` gives 418 `{"error":"short and stout"}`, `/gone` gives 410 `{"code":410,"name":"Gone"}`; Reaxt gives 418 and 410.
- The existing samples were rechecked (31 RPoem and 30 Reaxt 200s). 160 pytest tests pass.
- Research (sources): Dancer2 Request.pm `deserialize` (with a serializer it parses any non-multipart body, a failure is a 500, and the result replaces body_parameters), Dancer2::Serializer::JSON, and an explainer (URLs in the Japanese section above). Decisions: an explainer saying `content_type 'application/json'` is needed contradicts the source, so it is not followed; Dancer1 idioms are out of scope. Remaining difference: an `ANY` route checks the body even for GET (Dancer2 does not).

## 2026-12-11 ANY の GET・Mojolicious の関所2段・Bottle のプラグイン / ANY on GET, two Mojolicious gates, Bottle plugins

**日本語**
- **Dancer の `any`**: メソッドごとに別に訳すようにした。POST・PUT・PATCH・DELETE だけ本文の JSON を検査し(正しくなければ 500)、GET は本文を読まない(`request->data`・本文の値は undef = `null`)。Dancer2 が本文を解析するのは本文のあるメソッドだけ、という前回の調査に合わせた。
- **Mojolicious の関所の入れ子**: `group` の中で `under '/a' => sub {...}` の内側にさらに `under '/b' => sub {...}` がある形を訳す。外側の関所が先に動き、通れば内側、通れば経路。同じ階層で後に書いた `under` は前の関所ごと置き換える。中身の形の条件は1段のときと同じ。
- **Bottle のプラグイン**: 関数のプラグイン `def p(callback): def wrapper(*a, **ka): 前処理; return callback(*a, **ka)`(または `rv = callback(...)`; 後処理; `return rv`、`@wraps(callback)` 可)を訳す。前処理は before_request のフックと同じ形(`if`+`abort` など)、後処理は `response.set_header` など。`app.install(p)`・モジュールの `install(p)`・経路の `apply=[p]` に対応し、`skip=[p]`・`skip=True` で外す。先に入れたものが外側(先に動き、後処理は最後)。後処理のヘッダーは、コールバックが正常に返ったときだけ付く(`abort` では付かない)。クラスのプラグインやプロジェクトの外のプラグイン(`bottle_sqlite` など)が掛かる経路は 501(MIGRATION.md に理由)。
- **実測(WSL Ubuntu-24.04)**: Bottle `/guarded` はキーなしで 401(`x-plugin` なし)、`?key=k1` で `inside` + `x-plugin: need_key` + `x-app`、`/skipped` は `open`(`x-plugin` なし)。Mojolicious `/two/in/z` はトークンなしで 401 `{"error":"outer"}`、トークンのみで 404、両方で `two gates`。Dancer `/anyd` は GET で JSON 本文があっても `{"who":null}`、POST の JSON で `{"who":"Al"}`、POST の form 本文で 500。既存の見本も再確認した(RPoem 31件・Reaxt 30件の 200)。pytest 163件成功。
- 調査(出典): Bottle のプラグイン開発 https://bottlepy.org/docs/dev/plugindev.html (プラグインはコールバックを包む。`apply`/`skip` の指定、インストール順に外側から)、Mojolicious Routing ガイド https://docs.mojolicious.org/Mojolicious/Guides/Routing (`under` の入れ子は外から順に動く)。今回は新しい出典の取得をしておらず、以前に読んだ記述に基づく判断。採否: クラスのプラグイン(`apply(self, callback, route)`・`setup`)は経路ごとに振る舞いが変わりうるので訳さない。後処理が例外を捕まえる形(`try`)も訳さない。
- 生成コードの Cargo.toml の RPoem の場所が `F:/_work_fresh/RPoem` になっていたため、実測では手元の RPoem-fw に置き換えてビルドした(以前と同じ手順)。

**English**
- **Dancer `any`**: each method is now translated separately. Only POST, PUT, PATCH and DELETE check the JSON body (500 if invalid); GET does not read the body (`request->data` and body values are undef = `null`), matching the earlier finding that Dancer2 parses bodies only for methods that carry one.
- **Nested Mojolicious gates**: an `under '/b' => sub {...}` inside a `group` behind `under '/a' => sub {...}` is translated. The outer gate runs first, then the inner one, then the route. A later `under` at the same level replaces the earlier one, gate included. Each gate body must have the same shape as before.
- **Bottle plugins**: function plugins `def p(callback): def wrapper(*a, **ka): PRE; return callback(*a, **ka)` (or `rv = callback(...)`; POST; `return rv`, with optional `@wraps(callback)`) are translated. PRE has the shape of a before_request hook (`if` plus `abort` and so on); POST is `response.set_header` and the like. `app.install(p)`, module-level `install(p)` and per-route `apply=[p]` are supported, and `skip=[p]` / `skip=True` remove them. The first installed is the outermost (its PRE runs first, its POST last). POST headers are added only when the callback returns normally (not on `abort`). Routes wrapped by class plugins or plugins from outside the project (such as `bottle_sqlite`) answer 501, with the reason in MIGRATION.md.
- **Measured (WSL Ubuntu-24.04)**: Bottle `/guarded` gives 401 without a key (no `x-plugin`), and `inside` with `x-plugin: need_key` and `x-app` for `?key=k1`; `/skipped` gives `open` (no `x-plugin`). Mojolicious `/two/in/z` gives 401 `{"error":"outer"}` without a token, 404 with only the token, and `two gates` with both. Dancer `/anyd` gives `{"who":null}` for GET even with a JSON body, `{"who":"Al"}` for a JSON POST, and 500 for a form POST. The existing samples were rechecked (31 RPoem and 30 Reaxt 200s). 163 pytest tests pass.
- Research (sources): Bottle plugin development (plugins wrap the callback; `apply`/`skip`; installation order from the outside in) and the Mojolicious Routing guide (nested `under` runs outer to inner); URLs in the Japanese section above. No new sources were fetched this time; the decisions rest on what was read earlier. Not adopted: class plugins (`apply(self, callback, route)`, `setup`) can behave differently per route, so they are not translated; POST code that catches exceptions (`try`) is not translated either.
- The generated Cargo.toml pointed RPoem at `F:/_work_fresh/RPoem`, so for the measurement it was replaced with the local RPoem-fw before building (the same procedure as before).

## 2026-12-11 関所の stash・Bottle のクラスプラグイン・Reaxt のエラー code / Gate stash, Bottle class plugins, Reaxt error codes

**日本語**
- **Mojolicious の関所の stash**: 関所の先頭の `$c->stash(k => 値, ...);`(値は文字列・数値のリテラルか `$c->param('q')`)を読み、後ろの経路の `$c->stash('k')` をその値に置き換える。内側の関所が外側を上書きする。キーが経路の差し込み(`:id` など)と同じとき(どちらが勝つかを静的に決めない)と、ほかの形の stash は 501。
- **Bottle のクラスプラグイン**: `name`・`api = 2`・`apply(self, callback, route)` を持ち、`apply` が関数プラグインと同じ形の wrapper を返し、`self`・`route` を使わないものを訳す。`setup`・`close`・引数なしの `__init__` は中身が空のときだけ許す。`install(P())`・`apply=[P()]` に対応し、`skip` はクラス名か `name` の文字列で外せる。それ以外は 501。
- **Reaxt のエラー code**(Reaxt 257209f): Connect の code と HTTP の対応表に合わせ、409→`aborted`、408→`deadline_exceeded`、499→`canceled`、501→`unimplemented`、502・503→`unavailable` にした。ほかの 4xx は `internal`(サーバーの不具合を意味する)ではなく `unknown`。5xx は従来どおり `internal`。既存の対応(400・401・403・404・405・413・429・504)は変えない。Reaxt の試験はすべて成功。
- **実測(WSL Ubuntu-24.04)**: Bottle `/stamped` は `x-stamp: yes`、`/unstamped`(`skip=["stamp"]`)は付かない。Mojolicious `/me/info` は `key` なしで 401 `login first`、`?u=Al&key=k1` で `{"role":"member","user":"Al"}`、`?key=k1` で `user` が null。Reaxt は `/buy/0` が 409 `aborted`、`/tea` が 418 `unknown`、`/gone` が 410 `unknown`、`GetDb` が 501 `unimplemented`。既存の見本も再確認した(RPoem 31件・Reaxt 30件の 200)。pytest 166件成功。**生成した Reaxt 出力の code が変わるには Reaxt 257209f 以降が要る。**
- 調査(出典): Connect の仕様の Error Codes と HTTP 対応 https://connectrpc.com/docs/protocol/#error-codes (code ごとの HTTP 状態)、Bottle のプラグイン開発 https://bottlepy.org/docs/dev/plugindev.html (クラスプラグインの `name`・`api`・`setup`・`apply`・`close`、`skip` に名前を渡せる)、Mojolicious Routing ガイド https://docs.mojolicious.org/Mojolicious/Guides/Routing (stash と `under`)。今回は出典を新しく取得しておらず、以前に読んだ記述に基づく判断。採否: 409 は Connect で `aborted` と `already_exists` の両方に当たるが、意味を決めつけない `aborted` を採った。418・410・422 などに専用の code は無いので `unknown`。Mojolicious の関所で差し込みと同名の stash は、以前の調査(stash が `to` の値で上書きされる)のとおり静的に決めにくいので訳さない。
- 残る差: 関所の条件 `$c->param('k') ne ''` は、値が無いとき Perl では偽(undef は "" として比べる)だが、こちらは真になる(以前からの差。今回の見本では使わない)。経路の中で関所が設定していない `$c->stash('k')` は、差し込みでなければクエリの値を読む(Mojolicious では undef)。

**English**
- **Mojolicious gate stash**: the leading `$c->stash(k => V, ...);` statements of a gate (V a string or number literal, or `$c->param('q')`) are read, and `$c->stash('k')` in the routes behind it is replaced by that value. Inner gates override outer ones. A key that is also a route placeholder (such as `:id`), where we do not decide statically which wins, and stash in any other shape stay 501.
- **Bottle class plugins**: a class with `name`, `api = 2` and `apply(self, callback, route)`, whose `apply` returns a wrapper of the function-plugin shape and uses neither `self` nor `route`, is translated. `setup`, `close` and an argument-less `__init__` are allowed only when empty. `install(P())` and `apply=[P()]` are supported, and `skip` takes the class name or the `name` string. Anything else is 501.
- **Reaxt error codes** (Reaxt 257209f): following Connect's code-to-HTTP table, 409 is now `aborted`, 408 `deadline_exceeded`, 499 `canceled`, 501 `unimplemented`, and 502/503 `unavailable`. Other 4xx statuses give `unknown` instead of `internal` (which means a server bug); 5xx stays `internal`. The existing mappings (400, 401, 403, 404, 405, 413, 429, 504) are unchanged. All Reaxt tests pass.
- **Measured (WSL Ubuntu-24.04)**: Bottle `/stamped` carries `x-stamp: yes`; `/unstamped` (`skip=["stamp"]`) does not. Mojolicious `/me/info` gives 401 `login first` without `key`, `{"role":"member","user":"Al"}` for `?u=Al&key=k1`, and `user` null for `?key=k1`. Reaxt: `/buy/0` gives 409 `aborted`, `/tea` 418 `unknown`, `/gone` 410 `unknown`, `GetDb` 501 `unimplemented`. The existing samples were rechecked (31 RPoem and 30 Reaxt 200s). 166 pytest tests pass. **The new codes in generated Reaxt output need Reaxt 257209f or later.**
- Research (sources): Connect protocol error codes and their HTTP statuses, Bottle plugin development (class plugins' `name`, `api`, `setup`, `apply`, `close`; `skip` accepts names), and the Mojolicious Routing guide (stash and `under`); URLs in the Japanese section above. No new sources were fetched this time; the decisions rest on what was read earlier. Decisions: 409 maps to both `aborted` and `already_exists` in Connect; `aborted` was chosen because it does not assume a meaning. 418, 410, 422 and the like have no dedicated code, so they give `unknown`. A gate stash key equal to a placeholder is not translated because, as found earlier, stash values can be overwritten by the route's `to` values, which is hard to decide statically.
- Remaining differences: a gate condition `$c->param('k') ne ''` is false in Perl when the value is missing (undef compares as ""), but true here (an older difference, not used in the samples). Inside a route, `$c->stash('k')` that no gate sets and that is not a placeholder reads the query value (undef in Mojolicious).

## 2026-12-11 Perl の undef の比較・未設定の stash・Flask の入れ子の Blueprint など / Perl undef compares, unset stash, nested Flask Blueprints and more

**日本語**
- **関所の `eq`/`ne` と undef**: Perl と同じく、値の無いパラメーター・ヘッダーは空文字として比べる(`$c->param('m') eq ''` は値が無くても真)。Reaxt 側も同じ。
- **関所が設定しない stash**: 経路の差し込みでも関所の stash でもない `$c->stash('k')` は undef(JSON では null、文字列では "")。以前はクエリを読んでいた。
- **Flask の入れ子の Blueprint**(Flask 2.0 以降): `parent.register_blueprint(child[, url_prefix=])` で、子の経路の前に親の前置きを付け、親の `before_request`・`after_request`・errorhandler も子の経路に掛ける(子のものが優先)。
- **Flask の `add_url_rule` と普通の関数**: `bp.add_url_rule('/p', 'endpoint', view, methods=[...])`(`view_func=` も可、既定は GET)。
- **Flask の `make_response(本文[, 状態][, ヘッダー])`**: 返り値の組 `(本文, 状態, ヘッダー)` と同じに訳す。
- **実測(WSL Ubuntu-24.04)**: `/admin/reports/daily` は `X-Role` なしで 403(アプリの 403 ハンドラー `{"error":"no entry"}`)、`X-Role: admin` で `{"report":"daily"}` + `x-report: 1` + `x-app`。`/admin/health` は admin で `ok`、なしで 403。Mojolicious の `/me/info` は `"plan":null`、`/me/who?nick=zz` は `who `(クエリを読まない)、`/blank/x` は `m` なしと `m=` で `blank ok`、`m=a` で 404。既存の見本も再確認した(RPoem 31件・Reaxt 30件の 200、Reaxt の 4つともビルド成功)。pytest 168件成功。
- 調査(出典): Flask の Blueprint の入れ子(親の前置きが付き、`url_prefix` で上書きできる)https://www.mintlify.com/pallets/flask/api/blueprints 、https://nickjanetakis.com/blog/flask-nested-blueprints-example 、Flask の blueprints.py(前置きと規則の結合)https://arcovid19.readthedocs.io/en/latest/_modules/flask/blueprints.html 、入れ子の機能の要望 https://github.com/mitsuhiko/flask/issues/593 。採否: 親の Blueprint のフックとハンドラーが子にも掛かる点は Flask 2.0 の作りに基づく判断で、今回の出典では直接は確かめられなかった(未確認として記録)。`make_response` と `add_url_rule` の資料は今回の検索では見つからず、Flask の既知の API に基づく。
- まだ対応していない書き方(候補): Flask の `redirect(url_for(...))`、`Response(..., mimetype=)`、`strict_slashes`・`defaults=`、Bottle の `request.params`・`app.route(callback=)`、Dancer の正規表現の経路。

**English**
- **`eq`/`ne` with undef in gates**: as in Perl, a missing parameter or header compares as the empty string (`$c->param('m') eq ''` is true when absent). The Reaxt side matches.
- **Stash not set by a gate**: `$c->stash('k')` that is neither a route placeholder nor set by a gate is undef (null in JSON, "" in text). It used to read the query.
- **Nested Flask Blueprints** (Flask 2.0+): with `parent.register_blueprint(child[, url_prefix=])` the child's routes get the parent's prefix, and the parent's `before_request`, `after_request` and error handlers also apply to them (the child's own win).
- **Flask `add_url_rule` with a plain function**: `bp.add_url_rule('/p', 'endpoint', view, methods=[...])` (`view_func=` too; GET by default).
- **Flask `make_response(body[, status][, headers])`**: translated like the `(body, status, headers)` tuple.
- **Measured (WSL Ubuntu-24.04)**: `/admin/reports/daily` gives 403 without `X-Role` (the app's 403 handler, `{"error":"no entry"}`) and `{"report":"daily"}` with `x-report: 1` and `x-app` for `X-Role: admin`; `/admin/health` gives `ok` for admin and 403 otherwise. Mojolicious `/me/info` includes `"plan":null`, `/me/who?nick=zz` gives `who ` (no query read), and `/blank/x` gives `blank ok` without `m` and with `m=`, 404 for `m=a`. The existing samples were rechecked (31 RPoem and 30 Reaxt 200s; all four Reaxt outputs build). 168 pytest tests pass.
- Research (sources): nested Flask Blueprints (the parent prefix is added and `url_prefix` overrides), Flask's blueprints.py (how prefix and rule are joined), and the original feature request; URLs in the Japanese section above. Decisions: that a parent blueprint's hooks and handlers also apply to the child is a judgement based on how Flask 2.0 works and was not confirmed directly in these sources (recorded as unconfirmed). No sources on `make_response` or `add_url_rule` turned up in this search; those follow Flask's known API.
- Still unsupported (candidates): Flask `redirect(url_for(...))`, `Response(..., mimetype=)`, `strict_slashes` and `defaults=`; Bottle `request.params` and `app.route(callback=)`; Dancer regex routes.

## 2026-12-11 Flask の redirect・Response、Bottle の request.params・callback、Dancer の経路の形 / Flask redirect and Response, Bottle request.params and callback, Dancer route forms

**日本語**
- **Flask `redirect`**: `redirect('/path'[, 301|302|303|307|308])` と `redirect(url_for('endpoint'))` を訳す。`url_for` は差し込みの無い経路の関数名(Blueprint は `名前.関数`、入れ子は `外.内.関数`)だけ。本文は空(Werkzeug の HTML は写さない)、既定は 302。外部の URL・`//` 始まり・差し込みのある `url_for`・`.関数` は 501。
- **Flask `Response(本文[, 状態], mimetype=|content_type=)`**: 文字列の本文を、その Content-Type で返す。`text/*` の mimetype には Flask と同じく `; charset=utf-8` を付ける。
- **`strict_slashes`**: Flask は `/p/` の規則に `/p` で来ると 308 で `/p/` に送るが、RPoem のルーターは `/p` と `/p/` を同じ経路として扱うため、どちらも 200 で応答する(差として記録)。`strict_slashes=False` は Flask と同じ結果になる。`defaults=` は未対応。
- **Bottle `request.params.get(k[, 既定])`**: クエリと form をまとめた値。Bottle の `params` はクエリの後に form を足し、`get` は最後の値を返すので、form が優先。Reaxt では1つの入力の欄。
- **Bottle の飾りなしの経路**: `app.route('/p', 'GET', view)`、`app.get('/p', callback=view)` など。
- **Dancer / Mojolicious の `any ['get', 'post'] => '/p'`**: 書かれたメソッドだけで応答する(他は 405)。
- **Dancer の正規表現の経路**(`get qr{...}`): ルーターに決まった経路が無いので訳さない。以前は何も出さずに落ちていたが、MIGRATION.md の「Routes not served」に行番号つきで出すようにした。
- **実測(WSL Ubuntu-24.04)**: `/home` は 302 `location: /status`、`/legacy` は 301 `location: /home`、`/to-report` は 302 `location: /admin/reports/daily`、`/plain` は `text/plain; charset=utf-8`、`/csv` は 201 `text/csv; charset=utf-8`。`/slash`・`/slash/`・`/dir`・`/dir/` は 200。Bottle `/param?p=q` は `p=q`、form `p=f` を足すと `p=f`、なしで `p=none`、`/ping2`・`POST /ping3` は `pong`。Dancer `/both` は GET・POST で `both`、PUT で 405、`/re/5` は 404(訳していない)。既存の見本も再確認した(RPoem 31件・Reaxt 30件の 200、Reaxt の 4つともビルド成功)。pytest 171件成功。
- 調査(出典): Bottle の `BaseRequest.params`(クエリと form をまとめる)https://bottlepy.org/docs/dev/api.html 、Flask の `redirect`・`url_for`・`Response` は https://flask.palletsprojects.com/api/ 、Werkzeug の末尾スラッシュの 308 は https://werkzeug.palletsprojects.com/routing/ 、Dancer2 の正規表現の経路と `splat` は https://metacpan.org/pod/Dancer2::Manual 。今回は新しく出典を取得しておらず、以前に読んだ記述と既知の API に基づく判断。採否: Bottle の `params` で form が勝つのは `FormsDict` の `get` が最後の値を返すことに基づく判断(未確認として記録)。正規表現の経路は、元の正規表現の意味(アンカーの有無など)をルーターで正しく再現できないので訳さない。
- 残る差: 末尾スラッシュの 308、Flask の `defaults=`、Dancer の正規表現の経路。

**English**
- **Flask `redirect`**: `redirect('/path'[, 301|302|303|307|308])` and `redirect(url_for('endpoint'))` are translated. `url_for` resolves only view names of routes without placeholders (`name.view` for a Blueprint, `outer.inner.view` when nested). The body is empty (Werkzeug's HTML is not copied); the default is 302. External URLs, `//` targets, `url_for` with placeholders and `.view` stay 501.
- **Flask `Response(body[, status], mimetype=|content_type=)`**: a string body is returned with that Content-Type; `text/*` mimetypes get `; charset=utf-8`, as in Flask.
- **`strict_slashes`**: Flask redirects `/p` to `/p/` with 308 when the rule is `/p/`, but RPoem's router treats `/p` and `/p/` as the same route, so both answer 200 (recorded as a difference). `strict_slashes=False` gives the same result as Flask. `defaults=` is not supported.
- **Bottle `request.params.get(k[, default])`**: query and form combined. Bottle's `params` adds the query, then the form, and `get` returns the last value, so the form wins. In Reaxt it is one input field.
- **Undecorated Bottle routes**: `app.route('/p', 'GET', view)`, `app.get('/p', callback=view)` and similar.
- **Dancer / Mojolicious `any ['get', 'post'] => '/p'`**: answers only the listed methods (others get 405).
- **Dancer regex routes** (`get qr{...}`): there is no fixed path for the router, so they are not translated. They used to be dropped silently; they are now listed with their line under "Routes not served" in MIGRATION.md.
- **Measured (WSL Ubuntu-24.04)**: `/home` gives 302 `location: /status`, `/legacy` 301 `location: /home`, `/to-report` 302 `location: /admin/reports/daily`, `/plain` `text/plain; charset=utf-8`, `/csv` 201 `text/csv; charset=utf-8`; `/slash`, `/slash/`, `/dir` and `/dir/` give 200. Bottle `/param?p=q` gives `p=q`, `p=f` with a form `p=f`, `p=none` without; `/ping2` and `POST /ping3` give `pong`. Dancer `/both` gives `both` for GET and POST and 405 for PUT; `/re/5` gives 404 (not translated). The existing samples were rechecked (31 RPoem and 30 Reaxt 200s; all four Reaxt outputs build). 171 pytest tests pass.
- Research (sources): Bottle `BaseRequest.params` (query and form combined), Flask `redirect`, `url_for` and `Response`, Werkzeug's trailing-slash 308, and Dancer2 regex routes with `splat`; URLs in the Japanese section above. No new sources were fetched this time; the decisions rest on what was read earlier and on the known APIs. Decisions: that the form wins in Bottle `params` is a judgement based on `FormsDict.get` returning the last value (recorded as unconfirmed). Regex routes are not translated because the router cannot reproduce the original regex semantics (anchoring and so on) faithfully.
- Remaining differences: the trailing-slash 308, Flask `defaults=`, Dancer regex routes.

## 2026-12-11 末尾スラッシュの 308・Flask の defaults=・Dancer の正規表現の経路 / Trailing-slash 308, Flask defaults=, Dancer regex routes

**日本語**
- **RPoem に `Router::strict_slashes(bool)` を追加**(RPoem 348f077、既定は無効で従来どおり `/p` と `/p/` を同じに扱う)。有効にすると末尾の `/` を区別する。ルーターの試験 18件成功。
- **末尾スラッシュの 308**: Flask の出力は `strict_slashes(true)` で動かし、`/p/` の規則には裸の `/p` を 308 で `/p/` へ送る経路を足す(クエリは保つ)。`strict_slashes=False` の規則は両方の形で同じ応答。`/p` の規則に `/p/` で来ると 404(Werkzeug と同じ)。**この出力には RPoem 348f077 以降が要る。**
- **Flask の `defaults=`**: `@app.route('/users/', defaults={'page': 1})` は、その規則で関数の引数をリテラルに置き換えて訳す。リテラルでない defaults と、関数の中で代入される引数は 501。
- **Dancer の正規表現の経路**: `^` と `$` で囲み、区切りごとにリテラルか `(\d+)`・`(\w+)`・`([^/]+)` 1つだけの `qr{...}` を、決まった経路(`/re/:_s1`)として訳す。`my (...) = splat;` の変数は捕まえた値になる。型に合わない値は 404。それ以外(アンカーなし・複雑な正規表現)は従来どおり MIGRATION.md の「Routes not served」。Reaxt アクションには出さない(入力で型の検査ができないため)。
- 実測(WSL Ubuntu-24.04): `/dir`→308 `location: /dir/`、`/dir?a=1&b=2`→308 `/dir/?a=1&b=2`、`/dir/`→200、`/users`→308、`/users/`→`{"next":2,"page":1}`、`/users/page/4`→`{"next":5,"page":4}`、`/slash`・`/slash/`→200、`/status/`→404、`/status`→200。Dancer `/re/5`→`{"n":"5"}`、`/re/abc`→404、`/loose/x`→404(訳していない)、`/both`→200。pytest 172件成功。既存見本の全経路の再確認(RPoem 31件・Reaxt 30件)は今回は行っていない(未確認)。
- 調査(出典): Werkzeug Routing https://werkzeug.palletsprojects.com/routing/ (末尾 `/` の規則は裸の URL を 308 で送る、`strict_slashes`、`defaults`)、Dancer2::Manual https://metacpan.org/pod/Dancer2::Manual (正規表現の経路と `splat`)。今回は新しく取得しておらず、以前に読んだ記述に基づく。採否: Flask の「defaults と同じ値の URL を defaults 側の規則へ 308 で送る」動きは取り入れていない(差として記録)。Perl の `\d` は Unicode の数字も含むが、こちらは ASCII の数字だけ。

**English**
- **`Router::strict_slashes(bool)` added to RPoem** (RPoem 348f077; off by default, where `/p` and `/p/` are still the same). When on, the trailing slash is significant. 18 router tests pass.
- **Trailing-slash 308**: Flask output runs with `strict_slashes(true)`; for a `/p/` rule a route on the bare `/p` answers 308 to `/p/` (query kept). `strict_slashes=False` rules answer the same on both forms. A `/p` rule requested as `/p/` gives 404 (as in Werkzeug). **This output needs RPoem 348f077 or later.**
- **Flask `defaults=`**: for `@app.route('/users/', defaults={'page': 1})` the view's argument is replaced by the literal for that rule. Non-literal defaults and arguments reassigned in the view are 501.
- **Dancer regex routes**: a `qr{...}` anchored with `^` and `$` whose segments are each a literal or a single `(\d+)`, `(\w+)` or `([^/]+)` is served as a fixed path (`/re/:_s1`); variables from `my (...) = splat;` take the captured values; a value of the wrong class gives 404. Anything else (unanchored or complex) stays under "Routes not served" in MIGRATION.md. Not emitted as Reaxt actions (inputs cannot carry the class check).
- Measured (WSL Ubuntu-24.04): `/dir` -> 308 `location: /dir/`, `/dir?a=1&b=2` -> 308 `/dir/?a=1&b=2`, `/dir/` -> 200, `/users` -> 308, `/users/` -> `{"next":2,"page":1}`, `/users/page/4` -> `{"next":5,"page":4}`, `/slash` and `/slash/` -> 200, `/status/` -> 404, `/status` -> 200; Dancer `/re/5` -> `{"n":"5"}`, `/re/abc` -> 404, `/loose/x` -> 404 (not translated), `/both` -> 200. 172 pytest tests pass. The full recheck of the existing samples (31 RPoem, 30 Reaxt) was not run this time (unverified).
- Research (sources): Werkzeug Routing (308 for the bare form of a slash rule, `strict_slashes`, `defaults`) and Dancer2::Manual (regex routes and `splat`); URLs in the Japanese section above. No new sources were fetched; the decisions rest on what was read earlier. Not adopted: Flask's 308 from a URL equal to the defaults to the defaults rule (recorded as a difference). Perl `\d` also matches Unicode digits; here only ASCII digits.

## 2026-12-11 全経路の再確認・defaults と同値の URL の 308・正規表現の経路の Reaxt 化 / Full recheck, 308 for URLs equal to defaults, regex routes in Reaxt

**日本語**
- **全経路の再確認**: 4つの見本(Flask・Bottle・Mojolicious・Dancer)の RPoem 出力の全経路(91本)を、引数を `7`・本文なしで1本ずつ呼んだ。訳した経路は 200:52・201:7・301:1・302:2・400:2・401:10・403:3・404:1・410:4・415:2・418:1・500:1、訳していない経路は 501:5。200 以外はどれも見本の意図どおり(本文なしで 415/500、関所で 401/404、abort など)で、0 件の想定外。Reaxt は4つともビルドし、既存の呼び出しの 200 は 39 件で前回と同じ。Flask の `GetApiNotesByNoteId` などが 400 になるのは、ヘッダーを読む経路が Reaxt 側で 501 の TODO(入力が `()`)のためで、以前からの記録どおり。
- **defaults と同値の URL の 308**(Werkzeug と同じ): 同じ関数に `defaults={'page': 1}` の規則と `<int:page>` の規則があるとき、`/users/page/1` は 308 で `/users/` へ送る(クエリは保つ)。int 変換子は整数として比べる(`/users/page/01` も送る)。文字列の値はそのままの区間で比べる(URL デコードはしない)。Reaxt のアクションには出さない(Connect に移動の概念が無い)。
- **正規表現の経路の Reaxt 化**: Dancer の `qr{^...$}` の経路を Reaxt のアクションにも出す。捕まえた値は `String` の入力で、型(`\d`・`\w`)に合わなければ 404。入力の名前は `my ($n) = splat;` の変数名(使えないときは `_s1` など)。
- 実測(WSL Ubuntu-24.04): `/users/page/1`→308 `location: /users/`、`/users/page/01?z=1`→308 `/users/?z=1`、`/users/page/2`→200、`/dir`→308、`/re/5`→200、`/re/x`→404。Reaxt `GetReByN {"n":"5"}`→`{"n":"5"}`、`{"n":"x5"}`・`{"n":""}`→404 not_found。pytest 173件成功。
- 調査(出典): Werkzeug Routing https://werkzeug.palletsprojects.com/routing/ (defaults を持つ規則への 308、`Rule.provides_defaults_for` は同じ endpoint で引数の集合が同じときに成り立つ)。今回は新しく取得しておらず、以前に読んだ記述と Werkzeug の既知の作りに基づく判断。採否: 文字列の defaults を URL デコードして比べる点は採らず(まれで、誤りやすい)、差として記録。

**English**
- **Full recheck**: every RPoem route of the four samples (Flask, Bottle, Mojolicious, Dancer; 91 routes) was called once with `7` for placeholders and no body. Translated routes gave 200 x52, 201 x7, 301, 302 x2, 400 x2, 401 x10, 403 x3, 404, 410 x4, 415 x2, 418 and 500; untranslated ones gave 501 x5. Every non-200 is what the sample intends (415/500 without a body, 401/404 at gates, aborts), so nothing unexpected. All four Reaxt outputs built and the existing calls gave 39 x 200, the same as before. Flask `GetApiNotesByNoteId` and similar answer 400 because header-reading routes are 501 TODOs on the Reaxt side (input `()`), as recorded earlier.
- **308 for URLs equal to the defaults** (as in Werkzeug): when one view has a `defaults={'page': 1}` rule and a `<int:page>` rule, `/users/page/1` answers 308 to `/users/` (query kept). Int converters compare as integers (`/users/page/01` redirects too); string values compare as the raw segment (no URL decoding). Not emitted for Reaxt actions (Connect has no redirect).
- **Regex routes in Reaxt**: Dancer `qr{^...$}` routes now also become Reaxt actions. Captures are `String` inputs; a value outside the class (`\d`, `\w`) gives 404. The input is named after the `my ($n) = splat;` variable (otherwise `_s1` and so on).
- Measured (WSL Ubuntu-24.04): `/users/page/1` -> 308 `location: /users/`, `/users/page/01?z=1` -> 308 `/users/?z=1`, `/users/page/2` -> 200, `/dir` -> 308, `/re/5` -> 200, `/re/x` -> 404; Reaxt `GetReByN {"n":"5"}` -> `{"n":"5"}`, `{"n":"x5"}` and `{"n":""}` -> 404 not_found. 173 pytest tests pass.
- Research (sources): Werkzeug Routing (308 to the rule holding the defaults; `Rule.provides_defaults_for` holds for the same endpoint with the same argument set). No new sources were fetched; the decisions rest on what was read earlier and Werkzeug's known design. Not adopted: URL-decoding string defaults before comparing (rare and error-prone), recorded as a difference.

### 2026-12-11 文字列 defaults の復号・`(.+)`・1区間に複数の捕捉・Reaxt でヘッダーを読む / Decoded string defaults, `(.+)`, split segments, headers in Reaxt
- 日本語: Flask の文字列 defaults は、区間を % 復号してから比べる(Werkzeug と同じ。`+` はそのまま)。`/lang/ja%20jp` は 308 で `/lang/` へ、`/lang/ja+jp` は 200。Dancer の `qr{^/files/(.+)$}` は RPoem の新しい捕捉 `*p` で受ける(RPoem dbc2584。最後の区間で1区間以上に一致し、`/` で連結)。`/files/a/b%20c.txt` は 200 `file a/b c.txt`、`/files` は 404。`qr{^/span/(\d+)-(\w+)\.txt$}` のように1区間に複数の捕捉を持つ経路は、ハンドラーの中で区間を先頭から読み取って `params` に入れ、合わなければ 404(`12-ab.txt` は 200、`12-ab.txtx`・`x-ab.txt`・`12ab.txt` は 404)。捕捉が連続する形や `[^/]+` が末尾以外にある形は曖昧なので訳さない。分けた区間は Reaxt の入力にならないので Reaxt アクションは作らない(`(.+)` は `GetFilesByP` になる)。Reaxt はリクエストのヘッダーを `Ctx::header` で読めるので、ヘッダーを読む Flask の before_request と Mojolicious の under は 501 をやめた(Flask の `DeleteApiNotesByNoteId` は `x-token` なしで 401、`t1` 付きで 204。Mojolicious の `GetVipHello` は 401 と 200)。採用しなかった案: Connect の入力にヘッダーを複写する案。Connect では呼び出し側がヘッダーをそのまま送れるので不要。pytest 175件。
- English: Flask string defaults are compared after percent-decoding the segment, as Werkzeug does (`+` is kept): `/lang/ja%20jp` → 308 `/lang/`, `/lang/ja+jp` → 200. Dancer `qr{^/files/(.+)$}` uses RPoem's new catch-all `*p` (RPoem dbc2584: the last segment matches one or more segments, joined by `/`): `/files/a/b%20c.txt` → 200 `file a/b c.txt`, `/files` → 404. Several captures in one segment, such as `qr{^/span/(\d+)-(\w+)\.txt$}`, are parsed left to right in the handler into `params`, with 404 on mismatch (`12-ab.txt` → 200; `12-ab.txtx`, `x-ab.txt`, `12ab.txt` → 404). Adjacent captures and a non-final `[^/]+` are ambiguous and stay untranslated. A split segment has no Reaxt input, so it gets no Reaxt action; `(.+)` becomes `GetFilesByP`. Reaxt reads request headers through `Ctx::header`, so a Flask before_request or Mojolicious under that reads a header no longer answers 501: Flask `DeleteApiNotesByNoteId` → 401 without `x-token`, 204 with `t1`; Mojolicious `GetVipHello` → 401, then 200. Rejected: copying headers into the Connect input, because a Connect caller already sends headers. 175 pytest pass.

### 2026-12-11 分割した区間の Reaxt 化・Mojolicious のプレースホルダー制約・Unicode の `\d` / Split segments in Reaxt, Mojolicious placeholder restrictions, Unicode `\d`
- 日本語:
  - 調べたこと: Dancer2 の `Route::match` は `$request->path` に正規表現を当てる。`Request::path` は PATH_INFO(PSGI で % 復号済み)を UTF-8 として文字に復号する。出典は Dancer2 main の lib/Dancer2/Core/Route.pm と Request.pm(GitHub PerlDancer/Dancer2)。Mojolicious も復号した経路で照合する。
  - これにより、捕捉は「% 復号した値を1文字ずつ」確かめるように変えた。`\d` は Perl と同じ `\p{Nd}`。Rust の標準ライブラリには Nd だけを判定する関数がないため、Python の unicodedata(Unicode 16.0)から71区間の表を作り、`_nd` として出力に入れる。`\w` は `_`・`is_alphanumeric`・Nd の組み合わせで近似する(Perl の `\w` は結合文字も含むので、完全には一致しない)。`[^/]+` は復号後の `/` を拒む。
  - 実測(Dancer、RPoem 側): `/re/%D9%A5`(٥)は 200、`/re/%C2%BD`(½)は 404。`/span/١٢-é.txt` は 200、`/span/12-a%25b.txt` は 404。
  - 1区間を分けた経路は、捕捉ごとの String 入力として Reaxt 化した(`GetSpanByG2` の入力 `{a, b}`、各入力は文字の種類で検査)。`{"a":"١٢","b":"é"}` は 200、`{"a":"x"}` は 404。
  - Mojolicious のプレースホルダー制約 `get '/num/:id' => [id => qr/\d+/]` と `[kind => ['csv','json']]` を訳した。合わなければ 404(Mojolicious ではその経路が一致しないため)。
  - 実測(Mojolicious): RPoem 側は `/num/7` と `/num/۷` が 200、`/num/x` と `/fmt/xml` が 404。Reaxt 側は `GetNumById` と `GetFmtByKind` が 200 または 404。
  - 訳さないもの(MIGRATION.md に載せる): 上記以外の qr、または修飾子付きの qr。
  - 採用しなかった案: `char::is_numeric` を使う案。No/Nl(½ など)まで受け入れてしまうため。
  - pytest は176件。
- English:
  - Finding: Dancer2 `Route::match` runs the regex on `$request->path`, and `Request::path` decodes PATH_INFO (already percent-decoded under PSGI) from UTF-8 to characters. Sources: lib/Dancer2/Core/Route.pm and Request.pm on Dancer2 main (GitHub PerlDancer/Dancer2). Mojolicious also matches on the decoded path.
  - So a capture is now checked per character on the percent-decoded value. `\d` is `\p{Nd}`, as in Perl. Rust std has no Nd-only test, so a 71-range table built from Python's unicodedata (Unicode 16.0) is emitted as `_nd`. `\w` is approximated by `_`, `is_alphanumeric` and Nd (Perl's `\w` also covers marks, so the match is not exact). `[^/]+` rejects a decoded `/`.
  - Measured on the Dancer RPoem output: `/re/%D9%A5` (٥) → 200, `/re/%C2%BD` (½) → 404; `/span/١٢-é.txt` → 200, `/span/12-a%25b.txt` → 404.
  - Split segments are now Reaxt actions with one String input per capture (`GetSpanByG2` takes `{a, b}`, each input checked for its class): `{"a":"١٢","b":"é"}` → 200, `{"a":"x"}` → 404.
  - Translated Mojolicious placeholder restrictions `get '/num/:id' => [id => qr/\d+/]` and `[kind => ['csv','json']]`. A mismatch answers 404, because in Mojolicious the route then does not match.
  - Measured on Mojolicious: RPoem `/num/7` and `/num/۷` → 200, `/num/x` and `/fmt/xml` → 404; Reaxt `GetNumById` and `GetFmtByKind` → 200 or 404.
  - Not translated (listed in MIGRATION.md): any other qr, or a qr with modifiers.
  - Rejected: `char::is_numeric`, because it also accepts No/Nl characters such as ½.
  - 176 pytest pass.

### 2026-12-11 Perl の `\w`・不正な UTF-8 の経路・修飾子付きの qr / Perl `\w`, invalid UTF-8 in paths, qr modifiers
- 日本語:
  - **`\w`**: Perl の `\p{Word}`(英字・結合文字・Nd・Nl・連結句読点・ZWNJ/ZWJ、Other_Alphabetic の丸囲み英字など)の表を unicodedata から作り、`_w` として出力に入れる(796区間、二分探索)。結合文字を含む `/word/e%CC%81t%C3%A9` と `a_b‿c` は 200、`½` は 404。
  - **不正な UTF-8**: Dancer2 の `Request::path` は、正しい UTF-8 なら文字に戻し、そうでなければ警告を出してバイトのまま残す(`strict_utf8` が無いとき。出典: Dancer2 main の Request.pm の `_decode_bytes` と `_invalid_utf8`)。そこで経路を復号する補助 `_pdec` を作り、不正なら1バイトを1文字として扱う。Dancer2 は `unicode_strings` を有効にしないので、バイトのままの文字列では `\d`・`\w` が ASCII だけに一致する。Mojolicious は Mojo::Base -strict で有効になるので、Latin-1 の é にも `\w` が一致する。
    - 実測: Dancer の `/word/%E9t%E9` と `/re/%FF` は 404、`/files/a%FFb` は 200 で `file aÿb`。Mojolicious の `/w/%E9t%E9` は 200 で `w été`。
  - **修飾子**: `/a`(ASCII の `\d`・`\w`)、`/u`、`/i`(英字の区間は大文字小文字を区別しない。`_istarts` で1文字ずつ比べ、ルーターが最初に一致した経路を使うため、この経路は最後に登録する)、`/x`(空白やコメントの無い形)を訳す。`/s`・`/m` などは訳さず、MIGRATION.md に載せる。
    - 実測: `/ascii/12` は 200、`/ascii/٥` は 404。`/docs/x`・`/DOCS/x` は 200、`/Doc/x` は 404。`/multi/1`(`/s`)は 404(訳していない)。Mojolicious の `qr/\d+/a` で `/anum/۷` は 404、`/num/۷` は 200。Reaxt の `GetWordByW`・`GetAsciiByD`・`GetAnumById` も同じ。
  - 採用しなかった案: `strict_utf8` の 500 は、アプリ全体の設定でどの経路にも効くため対象外にした。`/i` の完全な case folding(ß と ss など、複数の文字になる変換)は採らず、1文字の小文字・大文字での比較で近似する。
  - pytest は177件。
- English:
  - **`\w`**: a `\p{Word}` table (letters, marks, Nd, Nl, connector punctuation, ZWNJ/ZWJ, plus Other_Alphabetic circled letters), built from unicodedata, is emitted as `_w` (796 ranges, binary search). `/word/e%CC%81t%C3%A9` and `a_b‿c` → 200, `½` → 404.
  - **Invalid UTF-8**: Dancer2 `Request::path` decodes valid UTF-8 to characters and otherwise warns and keeps the bytes, when `strict_utf8` is off (source: `_decode_bytes` and `_invalid_utf8` in Request.pm on Dancer2 main). A helper `_pdec` now decodes the path and, for invalid UTF-8, treats each byte as one character. Dancer2 does not enable `unicode_strings`, so `\d` and `\w` match ASCII only on such byte strings. Mojolicious enables it via Mojo::Base -strict, so `\w` also matches a Latin-1 é there.
    - Measured: Dancer `/word/%E9t%E9` and `/re/%FF` → 404, `/files/a%FFb` → 200 `file aÿb`. Mojolicious `/w/%E9t%E9` → 200 `w été`.
  - **Modifiers**: `/a` (ASCII `\d`/`\w`), `/u`, `/i` and `/x` (only when the pattern has no whitespace or comments) are translated. With `/i`, letter segments are compared case-insensitively character by character with `_istarts`; because the router uses the first match, these routes are registered last. `/s`, `/m` and the rest stay untranslated and are listed in MIGRATION.md.
    - Measured: `/ascii/12` → 200, `/ascii/٥` → 404. `/docs/x` and `/DOCS/x` → 200, `/Doc/x` → 404. `/multi/1` (`/s`) → 404 (not translated). Mojolicious `qr/\d+/a`: `/anum/۷` → 404 while `/num/۷` → 200. The Reaxt actions `GetWordByW`, `GetAsciiByD` and `GetAnumById` give the same results.
  - Rejected: the `strict_utf8` 500, because it is an app-wide setting that applies to every route. Full case folding for `/i` (multi-character folds such as ß and ss) is also not done; single-character lower/upper comparison approximates it.
  - 177 pytest pass.
