import pandas as pd
import pytest

from biomass_model.harmonization import audit_sources, load_source_schema

COLUMNS = [
    "source", "tipo_dado", "suporte_nativo", "geometria_nativa", "dap",
    "altura", "densidade_madeira", "area", "data", "coordenada", "agb",
    "evidence_tier", "fit_for_use", "status", "limitacao",
]


def _frame(rows):
    return pd.DataFrame(rows, columns=COLUMNS)


def _row(source, tier, status, **overrides):
    row = {
        "source": source, "tipo_dado": "teste", "suporte_nativo": "plot",
        "geometria_nativa": "point", "dap": "sim", "altura": "sim",
        "densidade_madeira": "nao", "area": "sim", "data": "sim",
        "coordenada": "sim", "agb": "sim", "evidence_tier": tier,
        "fit_for_use": "validation", "status": status, "limitacao": "",
    }
    row.update(overrides)
    return row


def test_load_and_audit(tmp_path):
    path = tmp_path / "schema.csv"
    _frame([
        _row("A", "T1", "ingerido"),
        _row("B", "T3", "baixado", area="nao", data="nao"),
        _row("C", "T5", "nao utilizavel", agb="nao", coordenada="nao"),
    ]).to_csv(path, index=False)

    frame = load_source_schema(path)
    report = audit_sources(frame)
    assert report["n_sources"] == 3
    assert report["by_evidence_tier"] == {"T1": 1, "T3": 1, "T5": 1}
    assert report["sources_without_area"] == ["B"]
    assert report["sources_without_date"] == ["B"]
    assert report["sources_without_coordinates"] == ["C"]


def test_duplicate_and_missing_columns(tmp_path):
    path = tmp_path / "dup.csv"
    _frame([_row("A", "T1", "ingerido"), _row("A", "T1", "ingerido")]).to_csv(
        path, index=False
    )
    with pytest.raises(ValueError, match="duplicadas"):
        load_source_schema(path)

    bad = tmp_path / "bad.csv"
    pd.DataFrame({"source": ["A"]}).to_csv(bad, index=False)
    with pytest.raises(ValueError, match="sem colunas"):
        load_source_schema(bad)
