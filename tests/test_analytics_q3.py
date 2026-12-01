import pandas as pd

from pokelake.analytics import q3_colecoes


def _df(dias_a, dias_b):
    rows = []
    for gid, sg, dias in ((1, "AAA", dias_a), (2, "BBB", dias_b)):
        for i, d in enumerate(dias):
            rows.append({"data": pd.Timestamp(d), "product_id": gid * 10, "group_id": gid, "sigla": sg, "acabamento": "Holofoil",
                         "market_price": 10.0 + i, "market_price_brl": (10.0 + i) * 5, "nome": "c", "tipo_produto": "carta",
                         "raridade": "Ultra Rare", "is_code_card": False, "cotacao_venda": 5.0, "cotacao_compra": 4.9})
    return pd.DataFrame(rows)


def test_q3_janela_termina_no_ultimo_dia_comum():
    df = _df(["2026-11-27", "2026-11-28", "2026-11-29"], ["2026-11-27", "2026-11-28", "2026-11-29", "2026-11-30"])
    col, _ = q3_colecoes(df, "BRL")
    assert col.groupby("sigla")["data"].max().nunique() == 1          # todas terminam no mesmo dia
    assert col["data"].max() == pd.Timestamp("2026-11-29")             # o dia extra de BBB não entra


def test_q3_colecao_iniciada_hoje_nao_derruba_a_comparacao():
    dias = ["2026-11-27", "2026-11-28", "2026-11-29", "2026-11-30"]
    a, b = _df(dias, dias), _df(["2026-12-01"], ["2026-12-01"])
    b = b[b["group_id"] == 1].assign(group_id=3, sigla="CCC", product_id=30)  # só 1 dia, começou depois
    col, _ = q3_colecoes(pd.concat([a, b], ignore_index=True), "BRL")
    assert not col.empty
    assert set(col["sigla"]) == {"AAA", "BBB"}


def test_q3_colecao_que_parou_antes_sai_da_janela():
    longo = ["2026-11-27", "2026-11-28", "2026-11-29", "2026-11-30"]
    a, b = _df(longo, longo), _df(["2026-11-27"], ["2026-11-27"])
    b = b[b["group_id"] == 1].assign(group_id=3, sigla="CCC", product_id=30)
    col, _ = q3_colecoes(pd.concat([a, b], ignore_index=True), "BRL")
    assert set(col["sigla"]) == {"AAA", "BBB"} and col["data"].max() == pd.Timestamp("2026-11-30")
