import streamlit as st
import pandas as pd
from datetime import datetime, date
from uuid import uuid4

st.set_page_config(page_title="包材在庫管理", layout="wide")

OPERATORS = ["生井", "吉澤"]
DESTINATIONS = ["岩井", "七重"]
MATERIAL_TYPES = ["パッケージ", "ダンボール"]

MATERIAL_COLUMNS = ["包材CD", "品名", "種類", "単位", "発注点"]
STOCK_COLUMNS = ["包材CD", "棚番", "在庫数量", "最終更新"]

# 履歴の「種類」は、入出庫時点の値を残すために保持する
HISTORY_COLUMNS = [
    "日時", "出庫ID", "包材CD", "種類", "棚番", "区分",
    "出庫先", "数量", "変更前在庫", "変更後在庫", "操作者", "備考",
]

st.markdown("""
<style>
    .stApp { background: #fff; color: #30343b; }
    .block-container {
        max-width: 1500px;
        padding: 2rem 3rem 3rem;
    }
    [data-testid="stHeader"] { background: rgba(255,255,255,.96); }
    div.stButton > button {
        min-height: 3rem;
        border-radius: 6px;
        font-weight: 600;
    }
    div.stButton > button[kind="primary"],
    div.stFormSubmitButton > button[kind="primary"] {
        background: #c93645;
        border-color: #c93645;
        color: white;
    }
    .section {
        border-left: 4px solid #c93645;
        padding-left: .7rem;
        font-weight: 700;
        margin: 1.3rem 0 1rem;
    }
    @media(max-width: 768px) {
        .block-container { padding: 1.5rem 1rem; }
    }
</style>
""", unsafe_allow_html=True)


def now_text():
    return datetime.now().strftime("%Y/%m/%d %H:%M:%S")


def default_materials():
    # 品名・発注点は仮の値
    return pd.DataFrame([
        ["PF-12345-67", "パッケージA（仮）", "パッケージ", "枚", 1000],
        ["CF-123-45", "ダンボールA（仮）", "ダンボール", "枚", 200],
        ["PF-223344-55", "パッケージB（仮）", "パッケージ", "枚", 300],
        ["CF-246-80", "ダンボールB（仮）", "ダンボール", "枚", 400],
    ], columns=MATERIAL_COLUMNS)


def initialize():
    # ------------------------------------------------------
    # 包材マスタ（独立テーブル）
    # 旧版のセッションに「種類」付きの在庫があれば、そこから移行
    # ------------------------------------------------------
    if "materials" not in st.session_state:
        defaults = default_materials()
        legacy = st.session_state.get("stocks")

        if legacy is not None and "種類" in legacy.columns:
            base = legacy[["包材CD", "種類"]].drop_duplicates("包材CD")
            merged = base.merge(
                defaults[["包材CD", "品名", "単位", "発注点"]],
                on="包材CD",
                how="left",
            )
            merged["品名"] = merged["品名"].fillna("")
            merged["単位"] = merged["単位"].fillna("枚")
            merged["発注点"] = merged["発注点"].fillna(0).astype(int)
            st.session_state.materials = merged[MATERIAL_COLUMNS]
        else:
            st.session_state.materials = defaults

    # ------------------------------------------------------
    # 在庫（包材CD × 棚番）。種類は持たない
    # ------------------------------------------------------
    if "stocks" not in st.session_state:
        st.session_state.stocks = pd.DataFrame([
            ["PF-12345-67", "1-2-3", 2050, "2026/01/02 16:10:00"],
            ["PF-12345-67", "1-2-4", 10000, "2026/05/06 09:30:00"],
            ["CF-123-45", "2-3-4", 500, "2026/01/02 15:30:00"],
            ["PF-223344-55", "2-1-3", 800, "2026/01/02 11:00:00"],
            ["CF-246-80", "3-2-1", 1200, "2026/01/02 12:00:00"],
        ], columns=STOCK_COLUMNS)
    elif "種類" in st.session_state.stocks.columns:
        st.session_state.stocks = st.session_state.stocks[
            STOCK_COLUMNS
        ].copy()

    # ------------------------------------------------------
    # 入出庫履歴
    # ------------------------------------------------------
    if "history" not in st.session_state:
        st.session_state.history = pd.DataFrame([
            {
                "日時": "2026/01/02 16:10:00",
                "出庫ID": "OUT-SAMPLE-001",
                "包材CD": "PF-12345-67",
                "種類": "パッケージ",
                "棚番": "1-2-3",
                "区分": "出庫",
                "出庫先": "岩井",
                "数量": 100,
                "変更前在庫": 2150,
                "変更後在庫": 2050,
                "操作者": "吉澤",
                "備考": "初期サンプル履歴",
            },
            {
                "日時": "2026/01/02 15:30:00",
                "出庫ID": "",
                "包材CD": "CF-123-45",
                "種類": "ダンボール",
                "棚番": "2-3-4",
                "区分": "入庫",
                "出庫先": "",
                "数量": 500,
                "変更前在庫": 0,
                "変更後在庫": 500,
                "操作者": "生井",
                "備考": "初期サンプル履歴",
            },
        ], columns=HISTORY_COLUMNS)

    history = st.session_state.history.copy()
    for column in HISTORY_COLUMNS:
        if column not in history.columns:
            history[column] = ""

    for old, new in {"岩井": "吉澤", "七重": "生井"}.items():
        mask = history["操作者"] == old
        history.loc[mask, "出庫先"] = old
        history.loc[mask, "操作者"] = new

    history.loc[history["区分"] != "出庫", "出庫先"] = ""

    for idx in history.index[history["区分"] == "出庫"]:
        value = history.at[idx, "出庫ID"]
        if pd.isna(value) or not str(value).strip():
            history.at[idx, "出庫ID"] = "OUT-" + uuid4().hex[:12].upper()

    st.session_state.history = history[HISTORY_COLUMNS]

    # ------------------------------------------------------
    # 生産管理から受け取る伝票グループ（仮データ）
    # ------------------------------------------------------
    if "slip_groups" not in st.session_state:
        st.session_state.slip_groups = pd.DataFrame([
            ["G-20260102-1610", "2026/01/02 16:10", "岩井"],
            ["G-20260102-1530", "2026/01/02 15:30", "七重"],
        ], columns=["伝票グループID", "出力日時", "出庫先"])

    # 生産管理の伝票発行履歴（仮データ）
    if "issued_slips" not in st.session_state:
        st.session_state.issued_slips = pd.DataFrame([
            ["G-20260102-1610", "10001-01", "10001", "岩井", "PF-12345-67", 60],
            ["G-20260102-1610", "10002-01", "10002", "岩井", "PF-12345-67", 150],
            ["G-20260102-1610", "10002-02", "10002", "岩井", "CF-123-45", 50],
            ["G-20260102-1610", "10003-01", "10003", "岩井", "PF-223344-55", 200],
            ["G-20260102-1610", "10004-01", "10004", "岩井", "CF-246-80", 100],
            ["G-20260102-1530", "10005-01", "10005", "七重", "CF-123-45", 30],
            ["G-20260102-1530", "10006-01", "10006", "七重", "PF-12345-67", 80],
        ], columns=[
            "伝票グループID", "伝票明細ID", "伝票№",
            "出庫先", "包材CD", "必要数量",
        ])

    # 生産管理の伝票入力処理履歴（仮データ）
    if "slip_processing" not in st.session_state:
        st.session_state.slip_processing = pd.DataFrame([
            ["10001", "2026/01/03 10:00:00", "完了"],
        ], columns=["伝票№", "処理日時", "処理結果"])

    # 出庫実績と伝票明細の紐付け（多対多）
    if "dispatch_allocations" not in st.session_state:
        st.session_state.dispatch_allocations = pd.DataFrame([
            ["OUT-SAMPLE-001", "10001-01", 60],
            ["OUT-SAMPLE-001", "10002-01", 40],
        ], columns=["出庫ID", "伝票明細ID", "割当数量"])

    st.session_state.setdefault("page", "menu")
    st.session_state.setdefault("selected_cd", "PF-12345-67")
    st.session_state.setdefault("last_operator", "生井")


initialize()


# ==========================================================
# 共通部品
# ==========================================================
def go_to(page):
    st.session_state.page = page
    st.session_state.pop("active_stock", None)
    st.rerun()


def header(title):
    left, right = st.columns([5, 1])
    left.subheader(title)

    if st.session_state.page != "menu":
        if right.button("⌂ ホーム", use_container_width=True):
            go_to("menu")

    st.divider()

    message = st.session_state.pop("flash_message", None)
    if message:
        st.success(message)


def section(title):
    st.markdown(
        f'<div class="section">{title}</div>',
        unsafe_allow_html=True,
    )


def operator_select(key):
    saved = st.session_state.last_operator
    selected = st.selectbox(
        "操作者",
        OPERATORS,
        index=OPERATORS.index(saved) if saved in OPERATORS else 0,
        key=key,
    )
    st.session_state.last_operator = selected
    return selected


def contains(series, text):
    return series.astype(str).str.contains(
        text, case=False, regex=False, na=False
    )


def download(df, label, filename):
    st.download_button(
        label,
        data=df.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"{filename}_{date.today():%Y%m%d}.csv",
        mime="text/csv",
    )


# ==========================================================
# 包材マスタ参照
# ==========================================================
def get_material(cd):
    materials = st.session_state.materials
    rows = materials[materials["包材CD"] == cd]
    if rows.empty:
        return None
    return rows.iloc[0]


def unit_of(cd):
    material = get_material(cd)
    if material is None:
        return "枚"
    return str(material["単位"]).strip() or "枚"


def material_label(cd):
    material = get_material(cd)
    if material is None:
        return cd
    name = str(material["品名"]).strip()
    return f"{cd}　{name}" if name else cd


def stock_total(cd):
    stocks = st.session_state.stocks
    return int(stocks.loc[stocks["包材CD"] == cd, "在庫数量"].sum())


def stocks_view():
    """在庫と包材マスタを結合した表示用データ。"""
    view = st.session_state.stocks.merge(
        st.session_state.materials,
        on="包材CD",
        how="left",
    )
    view["品名"] = view["品名"].fillna("")
    view["種類"] = view["種類"].fillna("未登録")
    view["単位"] = view["単位"].fillna("枚")
    return view[
        ["包材CD", "品名", "種類", "棚番", "在庫数量", "単位", "最終更新"]
    ]


# ==========================================================
# 伝票・出庫の集計
# ==========================================================
def completed_slips():
    history = st.session_state.slip_processing
    return set(
        history.loc[history["処理結果"] == "完了", "伝票№"].astype(str)
    )


def slip_balances():
    """伝票明細ごとの出庫済・未出庫数量を計算する。"""
    df = st.session_state.issued_slips.copy()
    allocations = st.session_state.dispatch_allocations

    if allocations.empty:
        df["出庫済数量"] = 0
    else:
        totals = allocations.groupby("伝票明細ID")["割当数量"].sum()
        df["出庫済数量"] = (
            df["伝票明細ID"].map(totals).fillna(0).astype(int)
        )

    df["未出庫数量"] = (
        df["必要数量"] - df["出庫済数量"]
    ).clip(lower=0).astype(int)

    done = completed_slips()
    df["伝票処理状況"] = df["伝票№"].apply(
        lambda number: "完了" if str(number) in done else "未完了"
    )
    return df


def pending_group_balances(group_id):
    balances = slip_balances()
    return balances[
        (balances["伝票グループID"] == group_id)
        & (balances["伝票処理状況"] == "未完了")
        & (balances["未出庫数量"] > 0)
    ].copy()


def group_summary(group_id):
    """伝票№を出さず、包材ごとに合算する。"""
    detail = pending_group_balances(group_id)

    if detail.empty:
        return pd.DataFrame(
            columns=["包材CD", "必要数量", "出庫済数量", "未出庫数量"]
        )

    return detail.groupby("包材CD", as_index=False).agg(
        必要数量=("必要数量", "sum"),
        出庫済数量=("出庫済数量", "sum"),
        未出庫数量=("未出庫数量", "sum"),
    )


def allocate_to_slips(group_id, cd, qty):
    """出庫数量を古い伝票明細から順に自動割当する（画面には出さない）。"""
    detail = pending_group_balances(group_id)
    detail = detail[detail["包材CD"] == cd].sort_values(
        ["伝票№", "伝票明細ID"]
    )

    remaining = int(qty)
    allocations = []

    for _, row in detail.iterrows():
        if remaining <= 0:
            break

        amount = min(remaining, int(row["未出庫数量"]))
        allocations.append((row["伝票明細ID"], amount))
        remaining -= amount

    return allocations, remaining


def record_transaction(
    cd, shelf, kind, qty, operator,
    note="", destination="", allocations=None,
):
    qty = int(qty)
    allocations = allocations or []

    if qty <= 0:
        return False, "数量は1以上で入力してください。"

    if operator not in OPERATORS:
        return False, "操作者を選択してください。"

    if kind not in ["出庫", "入庫", "初期登録"]:
        return False, "区分が正しくありません。"

    material = get_material(cd)
    if material is None:
        return False, "包材マスタに未登録の包材です。"

    stocks = st.session_state.stocks.copy()
    mask = (stocks["包材CD"] == cd) & (stocks["棚番"] == shelf)

    if not mask.any():
        return False, "対象の棚別在庫が見つかりません。"

    idx = stocks.index[mask][0]
    before = int(stocks.at[idx, "在庫数量"])
    dispatch_id = ""

    if kind == "出庫":
        if destination not in DESTINATIONS:
            return False, "出庫先を選択してください。"

        if qty > before:
            return False, "在庫数が不足しています。"

        if sum(int(amount) for _, amount in allocations) != qty:
            return False, "伝票への割当数量が出庫数量と一致しません。"

        balances = slip_balances().set_index("伝票明細ID")
        for detail_id, amount in allocations:
            if detail_id not in balances.index:
                return False, "伝票明細が見つかりません。"

            detail = balances.loc[detail_id]

            if detail["伝票処理状況"] == "完了":
                return False, "処理済みの伝票には出庫できません。"
            if detail["包材CD"] != cd or detail["出庫先"] != destination:
                return False, "伝票の包材または出庫先が一致しません。"
            if int(amount) > int(detail["未出庫数量"]):
                return False, "伝票の未出庫数量を超えています。"

        after = before - qty
        dispatch_id = "OUT-" + uuid4().hex[:12].upper()
    else:
        after = before + qty
        destination = ""

    timestamp = now_text()
    stocks.at[idx, "在庫数量"] = after
    stocks.at[idx, "最終更新"] = timestamp

    row = {
        "日時": timestamp,
        "出庫ID": dispatch_id,
        "包材CD": cd,
        "種類": material["種類"],  # 履歴には当時の種類を残す
        "棚番": shelf,
        "区分": kind,
        "出庫先": destination,
        "数量": qty,
        "変更前在庫": before,
        "変更後在庫": after,
        "操作者": operator,
        "備考": note,
    }

    new_history = pd.concat(
        [pd.DataFrame([row]), st.session_state.history],
        ignore_index=True,
    )

    new_allocations = st.session_state.dispatch_allocations.copy()
    if kind == "出庫":
        added = pd.DataFrame([
            {
                "出庫ID": dispatch_id,
                "伝票明細ID": detail_id,
                "割当数量": int(amount),
            }
            for detail_id, amount in allocations
        ])
        new_allocations = pd.concat(
            [new_allocations, added], ignore_index=True
        )

    st.session_state.stocks = stocks
    st.session_state.history = new_history[HISTORY_COLUMNS]
    st.session_state.dispatch_allocations = new_allocations
    return True, ""


# ==========================================================
# 画面部品：通常の入出庫入力
# ==========================================================
def transaction_input(cd, shelf, prefix):
    stocks = st.session_state.stocks
    row = stocks[
        (stocks["包材CD"] == cd) & (stocks["棚番"] == shelf)
    ].iloc[0]
    current = int(row["在庫数量"])
    unit = unit_of(cd)

    st.write(f"**対象棚：{shelf}　現在庫：{current:,} {unit}**")

    kind = st.radio(
        "操作",
        ["出庫", "入庫"],
        horizontal=True,
        key=f"{prefix}_kind",
    )

    c1, c2 = st.columns(2)
    with c1:
        qty = st.number_input(
            f"数量（{unit}）",
            min_value=1,
            value=100,
            step=1,
            key=f"{prefix}_qty",
        )
    with c2:
        operator = operator_select(f"{prefix}_operator")

    destination = ""
    allocations = []

    if kind == "出庫":
        destination = st.selectbox(
            "出庫先",
            DESTINATIONS,
            key=f"{prefix}_destination",
        )

        # 通常出庫でも、未処理伝票へ裏側で自動割当
        balances = slip_balances()
        candidates = balances[
            (balances["包材CD"] == cd)
            & (balances["出庫先"] == destination)
            & (balances["伝票処理状況"] == "未完了")
            & (balances["未出庫数量"] > 0)
        ].sort_values(["伝票グループID", "伝票№", "伝票明細ID"])

        remaining = int(qty)
        for _, detail in candidates.iterrows():
            if remaining <= 0:
                break

            amount = min(remaining, int(detail["未出庫数量"]))
            allocations.append((detail["伝票明細ID"], amount))
            remaining -= amount

        if remaining > 0:
            st.warning(
                "未処理・未出庫の伝票数量を超えるため、出庫できません。"
            )

    note = st.text_input("備考（任意）", key=f"{prefix}_note")

    after = current - qty if kind == "出庫" else current + qty
    st.caption(
        f"登録後在庫：{after:,} {unit}"
        if after >= 0 else "在庫数が不足しています。"
    )

    if st.button(
        f"{kind}を登録",
        type="primary",
        use_container_width=True,
        key=f"{prefix}_submit",
    ):
        ok, error = record_transaction(
            cd, shelf, kind, qty, operator,
            note=note,
            destination=destination,
            allocations=allocations,
        )

        if ok:
            st.session_state.flash_message = (
                f"{qty:,} {unit}の{kind}を登録しました。"
            )
            st.rerun()
        else:
            st.error(error)


# ==========================================================
# 画面制御
# ==========================================================
page = st.session_state.page


# ==========================================================
# ホーム
# ==========================================================
if page == "menu":
    header("メインメニュー")

    left, right = st.columns(2, gap="large")
    menus = [
        (left, "包材検索・在庫照会", "search"),
        (left, "内職出庫リスト呼び出し", "list_select"),
        (left, "棚マップ", "shelf_map"),
        (left, "包材マスタ", "materials"),
        (right, "出庫流動中一覧", "in_transit"),
        (right, "データテーブル（在庫一覧）", "data_table"),
        (right, "入出庫履歴", "history"),
    ]

    for column, label, target in menus:
        if column.button(
            label,
            use_container_width=True,
            type="primary" if target == "search" else "secondary",
        ):
            go_to(target)


# ==========================================================
# 包材検索
# ==========================================================
elif page == "search":
    header("包材検索・在庫照会")

    keyword = st.text_input("包材CD・品名・棚番で検索")
    selected_type = st.selectbox(
        "種類", ["すべて"] + MATERIAL_TYPES
    )

    view = stocks_view()

    if keyword:
        view = view[
            contains(view["包材CD"], keyword)
            | contains(view["品名"], keyword)
            | contains(view["棚番"], keyword)
        ]

    if selected_type != "すべて":
        view = view[view["種類"] == selected_type]

    if view.empty:
        st.info("該当する包材はありません。")

    for cd in view["包材CD"].drop_duplicates():
        total = stock_total(cd)
        unit = unit_of(cd)
        material = get_material(cd)
        reorder = int(material["発注点"]) if material is not None else 0

        label = f"{material_label(cd)}　｜　合計在庫 {total:,} {unit}"
        if reorder > 0 and total <= reorder:
            label = label + "　【発注点以下】"

        if st.button(
            label,
            key=f"search_{cd}",
            use_container_width=True,
        ):
            st.session_state.selected_cd = cd
            go_to("detail")


# ==========================================================
# 包材詳細
# ==========================================================
elif page == "detail":
    cd = st.session_state.selected_cd
    header(f"包材検索・在庫照会 / {cd}")

    rows = st.session_state.stocks[
        st.session_state.stocks["包材CD"] == cd
    ]

    if rows.empty:
        st.error("対象の包材がありません。")
    else:
        material = get_material(cd)
        unit = unit_of(cd)
        total = stock_total(cd)
        reorder = 0

        if material is not None:
            reorder = int(material["発注点"])
            st.write(
                f"**{material['品名']}**　｜　{material['種類']}"
                f"　｜　発注点 {reorder:,} {unit}"
            )

        st.metric("包材全体の在庫合計", f"{total:,} {unit}")

        if reorder > 0 and total <= reorder:
            st.warning(
                f"在庫が発注点（{reorder:,} {unit}）以下です。"
            )

        section("棚別在庫")
        st.caption("数量を押すと入出庫入力欄が開きます。")

        h1, h2, h3 = st.columns([1, 1.2, 2])
        h1.caption("棚番")
        h2.caption("在庫数量")
        h3.caption("最終更新")

        for _, row in rows.iterrows():
            shelf = str(row["棚番"])
            quantity = int(row["在庫数量"])

            c1, c2, c3 = st.columns([1, 1.2, 2])
            c1.write(shelf)

            if c2.button(
                f"{quantity:,} {unit}",
                key=f"shelf_{cd}_{shelf}",
                use_container_width=True,
            ):
                st.session_state.active_stock = (cd, shelf)
                st.rerun()

            c3.write(row["最終更新"])

        active = st.session_state.get("active_stock")

        if active and active[0] == cd:
            section("入出庫入力")

            with st.container(border=True):
                if st.button("入力欄を閉じる"):
                    st.session_state.pop("active_stock", None)
                    st.rerun()

                transaction_input(
                    cd,
                    active[1],
                    f"detail_{cd}_{active[1]}",
                )

        if st.button("棚新規作成"):
            go_to("new_shelf")


# ==========================================================
# 棚新規作成（未登録の包材はマスタにも同時登録）
# ==========================================================
elif page == "new_shelf":
    header("棚新規作成")

    cd = st.text_input(
        "包材CD", value=st.session_state.selected_cd
    ).strip()
    material = get_material(cd) if cd else None

    new_name = ""
    new_type = MATERIAL_TYPES[0]
    new_unit = "枚"
    new_reorder = 0

    if material is not None:
        st.info(
            f"登録済みの包材：{material['品名']}"
            f"　／　{material['種類']}"
            f"　／　単位 {material['単位']}"
            f"　／　発注点 {int(material['発注点']):,}"
        )
    elif cd:
        st.info(
            "この包材CDは包材マスタに未登録です。"
            "下の項目を入力すると、包材マスタにも登録します。"
        )
        new_name = st.text_input("品名", key="new_material_name")
        new_type = st.selectbox(
            "種類", MATERIAL_TYPES, key="new_material_type"
        )
        new_unit = st.text_input(
            "単位", value="枚", key="new_material_unit"
        )
        new_reorder = st.number_input(
            "発注点",
            min_value=0,
            value=0,
            step=1,
            key="new_material_reorder",
        )

    shelf = st.text_input("新しい棚番").strip()
    qty = st.number_input(
        "初期在庫数",
        min_value=0,
        value=0,
        step=1,
    )
    operator = operator_select("new_shelf_operator")

    if st.button(
        "登録する",
        type="primary",
        use_container_width=True,
    ):
        stocks = st.session_state.stocks

        duplicate = (
            (stocks["包材CD"] == cd) & (stocks["棚番"] == shelf)
        ).any()

        if not cd or not shelf:
            st.error("包材CDと棚番を入力してください。")
        elif duplicate:
            st.error("この包材CD・棚番は登録済みです。")
        elif material is None and not new_name.strip():
            st.error("新しい包材は品名を入力してください。")
        elif material is None and not new_unit.strip():
            st.error("新しい包材は単位を入力してください。")
        else:
            if material is None:
                new_material = pd.DataFrame([{
                    "包材CD": cd,
                    "品名": new_name.strip(),
                    "種類": new_type,
                    "単位": new_unit.strip(),
                    "発注点": int(new_reorder),
                }])
                st.session_state.materials = pd.concat(
                    [st.session_state.materials, new_material],
                    ignore_index=True,
                )

            added = pd.DataFrame([{
                "包材CD": cd,
                "棚番": shelf,
                "在庫数量": 0,
                "最終更新": now_text(),
            }])
            st.session_state.stocks = pd.concat(
                [stocks, added],
                ignore_index=True,
            )

            if qty > 0:
                record_transaction(
                    cd,
                    shelf,
                    "初期登録",
                    qty,
                    operator,
                    note="棚新規作成",
                )

            st.session_state.selected_cd = cd
            st.session_state.flash_message = "棚を登録しました。"
            go_to("detail")


# ==========================================================
# 内職出庫リスト呼び出し
# ==========================================================
elif page == "list_select":
    header("内職出庫リスト呼び出し")

    groups = st.session_state.slip_groups.copy()
    groups = groups.sort_values("出力日時", ascending=False)

    options = []
    labels = {}

    for _, group in groups.iterrows():
        summary = group_summary(group["伝票グループID"])

        if summary.empty:
            continue

        group_id = group["伝票グループID"]
        options.append(group_id)
        labels[group_id] = (
            f"{group['出力日時']}　"
            f"{group['出庫先']}内職センター　"
            f"未出庫包材 {len(summary)} 種類"
        )

    st.caption(
        "生産管理から受け取った伝票グループのうち、"
        "未処理・未出庫分があるものを表示しています。"
    )

    if not options:
        st.info("出庫対象の伝票グループはありません。")
    else:
        def format_group(value):
            return labels.get(value, value)

        selected_group = st.radio(
            "出庫対象の伝票グループを選択",
            options,
            format_func=format_group,
            key="selected_slip_group",
        )

        if st.button(
            "リストを開く",
            type="primary",
            use_container_width=True,
        ):
            st.session_state.current_slip_group = selected_group
            st.session_state.pop("list_picked_cd", None)
            go_to("list_exec")


# ==========================================================
# 内職出庫リスト実行（伝票№は表示せず包材ごとに合算）
# ==========================================================
elif page == "list_exec":
    group_id = st.session_state.get("current_slip_group")
    groups = st.session_state.slip_groups

    if group_id not in set(groups["伝票グループID"]):
        go_to("list_select")

    group = groups[groups["伝票グループID"] == group_id].iloc[0]
    destination = group["出庫先"]

    header("内職出庫リスト")

    st.write(
        f"**{group['出力日時']}　{destination}内職センター**"
    )

    summary = group_summary(group_id)

    if summary.empty:
        st.info("このグループの未出庫分はありません。")

        if st.button("リスト選択へ戻る"):
            go_to("list_select")
    else:
        stock_totals = st.session_state.stocks.groupby("包材CD")[
            "在庫数量"
        ].sum()

        summary["現在庫合計"] = (
            summary["包材CD"].map(stock_totals).fillna(0).astype(int)
        )
        summary = summary.merge(
            st.session_state.materials[["包材CD", "品名", "単位"]],
            on="包材CD",
            how="left",
        )
        summary["品名"] = summary["品名"].fillna("")
        summary["単位"] = summary["単位"].fillna("枚")

        st.dataframe(
            summary[
                [
                    "包材CD", "品名", "単位", "必要数量",
                    "出庫済数量", "未出庫数量", "現在庫合計",
                ]
            ],
            hide_index=True,
            use_container_width=True,
        )

        st.divider()
        section("棚を呼び出して出庫")

        selected_cd = st.radio(
            "出庫する包材",
            summary["包材CD"].tolist(),
            format_func=material_label,
            key="list_picked_cd",
        )

        unit = unit_of(selected_cd)
        required = int(
            summary.loc[
                summary["包材CD"] == selected_cd,
                "未出庫数量",
            ].iloc[0]
        )

        shelves = st.session_state.stocks[
            (st.session_state.stocks["包材CD"] == selected_cd)
            & (st.session_state.stocks["在庫数量"] > 0)
        ].copy()

        if shelves.empty:
            st.warning("在庫のある棚がありません。")
        else:
            shelf_ids = shelves["棚番"].astype(str).tolist()
            stock_by_shelf = {
                str(row["棚番"]): int(row["在庫数量"])
                for _, row in shelves.iterrows()
            }

            def format_shelf(value):
                quantity = stock_by_shelf.get(value, 0)
                return f"{value}（在庫 {quantity:,} {unit}）"

            selected_shelf = st.radio(
                "呼び出す棚",
                shelf_ids,
                format_func=format_shelf,
                key=f"list_shelf_{group_id}_{selected_cd}",
            )

            shelf_stock = stock_by_shelf.get(selected_shelf, 0)
            max_qty = min(required, shelf_stock)

            c1, c2 = st.columns(2)

            with c1:
                qty = st.number_input(
                    f"今回の出庫数量（{unit}）",
                    min_value=1,
                    max_value=max_qty,
                    value=max_qty,
                    step=1,
                    key=(
                        f"list_qty_{group_id}_"
                        f"{selected_cd}_{selected_shelf}"
                    ),
                )

            with c2:
                operator = operator_select(
                    f"list_operator_{group_id}_{selected_cd}"
                )

            note = st.text_input(
                "備考（任意）",
                key=f"list_note_{group_id}_{selected_cd}",
            )

            if shelf_stock < required:
                st.caption(
                    "この棚だけでは不足します。"
                    "残りは別の棚から続けて出庫してください。"
                )

            if st.button(
                "この棚から出庫登録",
                type="primary",
                use_container_width=True,
            ):
                allocations, remaining = allocate_to_slips(
                    group_id,
                    selected_cd,
                    int(qty),
                )

                if remaining > 0:
                    st.error("伝票の未出庫数量を超えています。")
                else:
                    ok, error = record_transaction(
                        selected_cd,
                        selected_shelf,
                        "出庫",
                        int(qty),
                        operator,
                        note=(
                            note or
                            f"内職出庫リスト：{group_id}"
                        ),
                        destination=destination,
                        allocations=allocations,
                    )

                    if ok:
                        st.session_state.flash_message = (
                            f"{selected_cd} を "
                            f"{int(qty):,} {unit}出庫しました。"
                        )
                        st.rerun()
                    else:
                        st.error(error)


# ==========================================================
# 在庫一覧
# ==========================================================
elif page == "data_table":
    header("データテーブル（在庫一覧）")

    c1, c2, c3 = st.columns([2, 1, 1])
    keyword = c1.text_input("包材CD・品名・棚番")
    kind = c2.selectbox("種類", ["すべて"] + MATERIAL_TYPES)
    order = c3.selectbox(
        "並び順",
        ["包材CD順", "在庫数量が多い順", "在庫数量が少ない順"],
    )

    df = stocks_view()

    if keyword:
        df = df[
            contains(df["包材CD"], keyword)
            | contains(df["品名"], keyword)
            | contains(df["棚番"], keyword)
        ]

    if kind != "すべて":
        df = df[df["種類"] == kind]

    if order == "包材CD順":
        df = df.sort_values(["包材CD", "棚番"])
    else:
        df = df.sort_values(
            "在庫数量",
            ascending=order == "在庫数量が少ない順",
        )

    st.caption(f"表示件数：{len(df)} 件")
    st.dataframe(df, hide_index=True, use_container_width=True)
    download(df, "在庫データをCSV出力", "包材在庫一覧")


# ==========================================================
# 入出庫履歴（伝票№は画面に出さない）
# ==========================================================
elif page == "history":
    header("入出庫履歴")
    section("履歴検索")

    c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
    keyword = c1.text_input("包材CD・棚番・操作者・出庫先")
    kind = c2.selectbox(
        "区分",
        ["すべて", "入庫", "出庫", "初期登録"],
    )
    operator = c3.selectbox("操作者", ["すべて"] + OPERATORS)
    destination = c4.selectbox("出庫先", ["すべて"] + DESTINATIONS)

    d1, d2 = st.columns(2)
    start = d1.date_input("開始日", value=None)
    end = d2.date_input("終了日", value=None)

    df = st.session_state.history.copy()

    if keyword:
        mask = pd.Series(False, index=df.index)
        for column in ["包材CD", "棚番", "操作者", "出庫先"]:
            mask |= contains(df[column], keyword)
        df = df[mask]

    if kind != "すべて":
        df = df[df["区分"] == kind]

    if operator != "すべて":
        df = df[df["操作者"] == operator]

    if destination != "すべて":
        df = df[df["出庫先"] == destination]

    if start and end and start > end:
        st.warning("開始日は終了日以前にしてください。")
        df = df.iloc[0:0]
    else:
        if start:
            timestamps = pd.to_datetime(df["日時"], errors="coerce")
            df = df[timestamps >= pd.Timestamp(start)]

        if end:
            timestamps = pd.to_datetime(df["日時"], errors="coerce")
            df = df[
                timestamps
                < pd.Timestamp(end) + pd.Timedelta(days=1)
            ]

    df = df.sort_values("日時", ascending=False)

    display_columns = [
        "日時", "包材CD", "種類", "棚番", "区分", "出庫先",
        "数量", "変更前在庫", "変更後在庫", "操作者", "備考",
    ]
    df = df[display_columns]

    st.dataframe(df, hide_index=True, use_container_width=True)
    download(df, "入出庫履歴をCSV出力", "入出庫履歴")


# ==========================================================
# 出庫流動中一覧
# ==========================================================
elif page == "in_transit":
    header("出庫流動中一覧")

    st.caption(
        "生産管理の伝票発行履歴・入力処理履歴を照合し、"
        "処理未完了の伝票に関わる内職出庫中の包材を表示します。"
    )

    pending = slip_balances()
    pending = pending[pending["伝票処理状況"] == "未完了"]

    dispatches = st.session_state.history[
        st.session_state.history["区分"] == "出庫"
    ]

    flow = st.session_state.dispatch_allocations.merge(
        pending[["伝票明細ID"]],
        on="伝票明細ID",
        how="inner",
    ).merge(
        dispatches[
            ["出庫ID", "日時", "包材CD", "種類", "出庫先", "操作者"]
        ],
        on="出庫ID",
        how="inner",
    )

    c1, c2, c3 = st.columns([2, 1, 1])
    keyword = c1.text_input("包材CD")
    destination = c2.selectbox("出庫先", ["すべて"] + DESTINATIONS)
    operator = c3.selectbox("操作者", ["すべて"] + OPERATORS)

    if keyword:
        flow = flow[contains(flow["包材CD"], keyword)]

    if destination != "すべて":
        flow = flow[flow["出庫先"] == destination]

    if operator != "すべて":
        flow = flow[flow["操作者"] == operator]

    if flow.empty:
        summary = pd.DataFrame(
            columns=[
                "包材CD", "品名", "種類", "出庫先",
                "流動数量", "単位", "最終出庫日時",
            ]
        )
    else:
        summary = flow.groupby(
            ["包材CD", "種類", "出庫先"],
            as_index=False,
        ).agg(
            流動数量=("割当数量", "sum"),
            最終出庫日時=("日時", "max"),
        )
        summary = summary.merge(
            st.session_state.materials[["包材CD", "品名", "単位"]],
            on="包材CD",
            how="left",
        )
        summary["品名"] = summary["品名"].fillna("")
        summary["単位"] = summary["単位"].fillna("枚")
        summary = summary[
            [
                "包材CD", "品名", "種類", "出庫先",
                "流動数量", "単位", "最終出庫日時",
            ]
        ].sort_values("最終出庫日時", ascending=False)

    if summary.empty:
        st.info("対象の出庫流動中包材はありません。")
    else:
        st.dataframe(
            summary,
            hide_index=True,
            use_container_width=True,
        )

    download(summary, "出庫流動中一覧をCSV出力", "出庫流動中一覧")

    allocated_ids = set(
        st.session_state.dispatch_allocations["出庫ID"]
    )
    unlinked = dispatches[~dispatches["出庫ID"].isin(allocated_ids)]

    if not unlinked.empty:
        st.warning(
            "伝票未紐付けの出庫があります。"
            "処理状況を判定できないため、一覧には含めていません。"
        )

    with st.expander("生産管理連携の仮データを確認"):
        st.caption(
            "サンプルでは伝票10001が処理完了、"
            "それ以外は未完了です。"
        )

        st.write("伝票グループ")
        st.dataframe(
            st.session_state.slip_groups,
            hide_index=True,
            use_container_width=True,
        )

        st.write("伝票発行履歴")
        st.dataframe(
            st.session_state.issued_slips,
            hide_index=True,
            use_container_width=True,
        )

        st.write("伝票入力処理履歴")
        st.dataframe(
            st.session_state.slip_processing,
            hide_index=True,
            use_container_width=True,
        )


# ==========================================================
# 包材マスタ
# ==========================================================
elif page == "materials":
    header("包材マスタ")

    st.caption(
        "品名・単位・発注点を編集できます。"
        "包材CDと種類は変更できません。"
        "新しい包材は「棚新規作成」で登録します。"
    )

    edited = st.data_editor(
        st.session_state.materials,
        hide_index=True,
        use_container_width=True,
        disabled=["包材CD", "種類"],
        num_rows="fixed",
        column_config={
            "発注点": st.column_config.NumberColumn(
                "発注点", min_value=0, step=1
            ),
        },
    )

    if st.button("変更を保存", type="primary"):
        saved = edited.copy()
        saved["品名"] = saved["品名"].fillna("").astype(str).str.strip()
        saved["単位"] = saved["単位"].fillna("").astype(str).str.strip()

        if (saved["品名"] == "").any():
            st.error("品名が空欄の行があります。")
        elif (saved["単位"] == "").any():
            st.error("単位が空欄の行があります。")
        else:
            saved["発注点"] = (
                pd.to_numeric(saved["発注点"], errors="coerce")
                .fillna(0)
                .clip(lower=0)
                .astype(int)
            )
            st.session_state.materials = saved[MATERIAL_COLUMNS]
            st.session_state.flash_message = "包材マスタを保存しました。"
            st.rerun()

    download(
        st.session_state.materials,
        "包材マスタをCSV出力",
        "包材マスタ",
    )


# ==========================================================
# 棚マップ
# ==========================================================
elif page == "shelf_map":
    header("棚マップ")
    st.info("実際の棚配置への対応は未実装です。")

    for _, row in stocks_view().iterrows():
        with st.container(border=True):
            c1, c2, c3 = st.columns([1, 2, 2])
            c1.write("棚番：" + str(row["棚番"]))
            c2.write(str(row["包材CD"]) + "　" + str(row["品名"]))

            quantity = int(row["在庫数量"])
            c3.write(f"在庫：{quantity:,} {row['単位']}")

else:
    go_to("menu")