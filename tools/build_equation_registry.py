"""Monta o registro completo de equacoes alometricas do projeto.

Fontes:
- `data/raw/inventarios/sfb/equacoes_oficial.csv` (222 equacoes do painel SFB,
  as mesmas que alimentam o intervalo min-mediana-max do target);
- equacoes padrao citadas em docs/59 e docs/62 (Chave 2014/2005, palmeiras,
  altura e densidade da madeira), marcadas como `pendente_coeficientes` quando
  os coeficientes ainda nao estao no repositorio.

Saida:
- `data/reference/equacoes_alometricas.csv` (registro unico);
- `data/reference/variaveis_faltantes.csv` (o que falta por fonte para executar
  as equacoes).

Uso:
  python tools/build_equation_registry.py
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

SFB_EQUATIONS = Path("data/raw/inventarios/sfb/equacoes_oficial.csv")
PANEL = Path("data/raw/inventarios/sfb/dadosbiomassa_painel.csv")
OUT_EQUATIONS = Path("data/reference/equacoes_alometricas.csv")
OUT_MISSING = Path("data/reference/variaveis_faltantes.csv")

VERSION = "2026-11-30"


def _variables(equation: str) -> list[str]:
    text = str(equation).upper()
    variables: list[str] = []
    if "DAP" in text:
        variables.append("DAP")
    if "HT" in text or re.search(r"\bH\b", text):
        variables.append("H")
    if "WD" in text or "RHO" in text or "DENS" in text:
        variables.append("WD")
    if re.search(r"\bV\b", text):
        variables.append("V")
    return variables


def _panel_codes() -> set[str]:
    codes: set[str] = set()
    frame = pd.read_csv(PANEL, sep=";", encoding="utf-8-sig", usecols=["equacoes"])
    for value in frame["equacoes"].dropna().astype(str):
        for code in re.split(r"[|,;]", value):
            code = code.strip()
            if code:
                codes.add(code)
    return codes


def _sfb_registry() -> pd.DataFrame:
    equations = pd.read_csv(SFB_EQUATIONS, sep=";", encoding="utf-8-sig")
    in_panel = _panel_codes()
    rows = []
    for _, row in equations.iterrows():
        variables = _variables(row["equacao"])
        code = str(row["id"])
        rows.append({
            "equation_id": code,
            "tipo": "SFB_painel",
            "autor": str(row["autor"]),
            "fonte": str(row["fonte"]),
            "equacao": str(row["equacao"]),
            "variaveis": ";".join(variables),
            "requer_dap": "DAP" in variables,
            "requer_h": "H" in variables,
            "requer_wd": "WD" in variables,
            "requer_volume": "V" in variables,
            "bioma": str(row["bioma"]),
            "tipologia": str(row["tipologia"]),
            "d_min_cm": pd.to_numeric(row["d.min"], errors="coerce"),
            "d_max_cm": pd.to_numeric(row["d.max"], errors="coerce"),
            "r2": str(row["r2/r2aj"]),
            "syx": str(row["syx"]),
            "compartimento": str(row["compartimento"]),
            "peso": str(row["peso"]),
            "presente_no_painel": code in in_panel,
            "uso": "componente_da_mediana_do_target",
            "status": "catalogo",
            "unidade_agb": "conferir_na_fonte",
            "versao": VERSION,
            "observacao": str(row["observacao"]) if pd.notna(row["observacao"]) else "",
        })
    return pd.DataFrame(rows)


def _standard_registry() -> pd.DataFrame:
    # Apenas equacoes com coeficientes conhecidos no repositorio/documentacao.
    # As demais ficam como pendencia explicita, sem inventar coeficientes.
    standards = [
        {
            "equation_id": "AGB_Chave_2014",
            "tipo": "padrao_pantropical",
            "autor": "Chave et al. (2014)",
            "fonte": "https://doi.org/10.1111/gcb.12629",
            "equacao": "0.0673*(WD*DAP^2*HT)^0.976",
            "variaveis": "DAP;H;WD",
            "requer_dap": True, "requer_h": True, "requer_wd": True,
            "requer_volume": False,
            "bioma": "Pantropical", "tipologia": "floresta",
            "d_min_cm": 5.0, "d_max_cm": float("nan"),
            "r2": "", "syx": "", "compartimento": "AGB",
            "peso": "Seco", "presente_no_painel": False,
            "uso": "checagem_de_consistencia",
            "status": "padrao", "versao": VERSION,
            "observacao": "Equacao pantropical de referencia; exige WD e H.",
        },
        {
            "equation_id": "AGB_Chave_2005_moist",
            "tipo": "padrao_pantropical",
            "autor": "Chave et al. (2005)",
            "fonte": "https://doi.org/10.1007/s00442-005-0100-x",
            "equacao": (
                "exp(-1.499+2.148*ln(DAP)+0.207*ln(DAP)^2-0.0281*ln(DAP)^3)"
            ),
            "variaveis": "DAP",
            "requer_dap": True, "requer_h": False, "requer_wd": False,
            "requer_volume": False,
            "bioma": "Pantropical", "tipologia": "floresta umida",
            "d_min_cm": 5.0, "d_max_cm": float("nan"),
            "r2": "", "syx": "", "compartimento": "AGB",
            "peso": "Seco", "presente_no_painel": False,
            "uso": "checagem_de_consistencia",
            "status": "padrao", "versao": VERSION,
            "observacao": "Sem H/WD; util quando esses dados faltam.",
        },
        {
            "equation_id": "AGB_Goodman_2013_palmeiras",
            "tipo": "equacao_palmeira",
            "autor": "Goodman et al. (2013)",
            "fonte": "https://doi.org/10.1111/btp.12017",
            "equacao": "",
            "variaveis": "DAP;H",
            "requer_dap": True, "requer_h": True, "requer_wd": False,
            "requer_volume": False,
            "bioma": "Amazonia", "tipologia": "palmeiras",
            "d_min_cm": 0.0, "d_max_cm": float("nan"),
            "r2": "", "syx": "", "compartimento": "AGB",
            "peso": "Seco", "presente_no_painel": False,
            "uso": "imputacao_de_variavel",
            "status": "pendente_coeficientes", "versao": VERSION,
            "observacao": "Coeficientes por tipo de palmeira ainda nao transcritos.",
        },
        {
            "equation_id": "H_Feldpausch_2012",
            "tipo": "modelo_altura",
            "autor": "Feldpausch et al. (2012)",
            "fonte": "https://doi.org/10.5194/bg-9-5407-2012",
            "equacao": "",
            "variaveis": "DAP",
            "requer_dap": True, "requer_h": False, "requer_wd": False,
            "requer_volume": False,
            "bioma": "Amazonia", "tipologia": "floresta",
            "d_min_cm": 5.0, "d_max_cm": float("nan"),
            "r2": "", "syx": "", "compartimento": "altura",
            "peso": "", "presente_no_painel": False,
            "uso": "imputacao_de_variavel",
            "status": "pendente_coeficientes", "versao": VERSION,
            "observacao": "Modelo H-DAP por regiao; coeficientes a transcrever.",
        },
        {
            "equation_id": "AGB_Chave_2005_3var",
            "tipo": "padrao_pantropical",
            "autor": "Chave et al. (2005)",
            "fonte": "https://doi.org/10.1007/s00442-005-0100-x",
            "equacao": "0.0509*WD*DAP^2*H/1000",
            "variaveis": "DAP;H;WD",
            "requer_dap": True, "requer_h": True, "requer_wd": True,
            "requer_volume": False,
            "bioma": "Pantropical", "tipologia": "floresta",
            "d_min_cm": 5.0, "d_max_cm": float("nan"),
            "r2": "", "syx": "", "compartimento": "AGB",
            "peso": "Seco", "presente_no_painel": False,
            "uso": "checagem_de_consistencia",
            "status": "padrao", "versao": VERSION,
            "observacao": "Equacao ja implementada em allometry.chave2005 (Mg/arvore).",
        },
        {
            "equation_id": "AGB_palmeira_ORNL",
            "tipo": "equacao_palmeira",
            "autor": "Adaptador ORNL (docs/38)",
            "fonte": "src/biomass_model/allometry/__init__.py",
            "equacao": "exp(0.9285*ln((DAP/100)^2)+5.7236)*1.05001/1000",
            "variaveis": "DAP",
            "requer_dap": True, "requer_h": False, "requer_wd": False,
            "requer_volume": False,
            "bioma": "Amazonia", "tipologia": "palmeiras",
            "d_min_cm": 0.0, "d_max_cm": float("nan"),
            "r2": "", "syx": "", "compartimento": "AGB",
            "peso": "Seco", "presente_no_painel": False,
            "uso": "calculo_agb",
            "status": "padrao", "versao": VERSION,
            "observacao": "Coeficientes do adaptador ORNL; DAP em metros (convertido de cm); nao e a equacao de Goodman.",
        },
        {
            "equation_id": "AGB_liana_ORNL",
            "tipo": "equacao_liana",
            "autor": "Adaptador ORNL (docs/38)",
            "fonte": "src/biomass_model/allometry/__init__.py",
            "equacao": "exp(-1.484+2.657*ln(DAP))/1000",
            "variaveis": "DAP",
            "requer_dap": True, "requer_h": False, "requer_wd": False,
            "requer_volume": False,
            "bioma": "Amazonia", "tipologia": "lianas",
            "d_min_cm": 0.0, "d_max_cm": float("nan"),
            "r2": "", "syx": "", "compartimento": "AGB",
            "peso": "Seco", "presente_no_painel": False,
            "uso": "calculo_agb",
            "status": "padrao", "versao": VERSION,
            "observacao": "Coeficientes do adaptador ORNL.",
        },
        {
            "equation_id": "WD_GWDD_genero",
            "tipo": "prior_densidade",
            "autor": "Zanne et al. (2009); Chave et al. (2009)",
            "fonte": "https://doi.org/10.5061/dryad.234",
            "equacao": "",
            "variaveis": "especie_genero",
            "requer_dap": False, "requer_h": False, "requer_wd": False,
            "requer_volume": False,
            "bioma": "Global", "tipologia": "todas",
            "d_min_cm": float("nan"), "d_max_cm": float("nan"),
            "r2": "", "syx": "", "compartimento": "WD",
            "peso": "", "presente_no_painel": False,
            "uso": "imputacao_de_variavel",
            "status": "prior_externo", "versao": VERSION,
            "observacao": "Prior por genero/especie; documentar fonte e incerteza.",
        },
    ]
    frame = pd.DataFrame(standards)
    frame["unidade_agb"] = frame["compartimento"].map(
        lambda value: "Mg/arvore" if value == "AGB" else ""
    )
    return frame


def _missing_table() -> pd.DataFrame:
    rows = [
        ("IFN_painel_publico", "sim (interno)", "sim (interno)",
         "nao", "por tipologia", "parcial", "sim",
         "DAP/H por arvore nao publicados; WD ausente",
         "interno SFB ou acordo de acesso", "medio"),
        ("RAINFOR", "sim", "nao", "nao", "nao (0,25 ou 1 ha)",
         "nao", "nao", "H, WD, area por parcela",
         "ForestPlots.net/autores; H-DAP e WD por genero", "alto"),
        ("PLOS_2018", "sim", "parcial", "nao", "nao informado",
         "parcial", "nao", "H, WD, area por sitio",
         "contato com autores; H-DAP; WD por genero", "alto"),
        ("CEDAR_Manaus", "sim", "parcial", "nao", "sim (100x60 m)",
         "parcial", "nao", "H, WD", "H-DAP; WD por genero", "medio"),
        ("ORNL_SLB", "sim", "parcial", "nao", "sim",
         "parcial", "nao", "H, WD", "H-DAP; WD por genero", "medio"),
        ("Maraca_biomassa", "parcial", "nao", "nao", "sim (500 m2)",
         "sim (floristico)", "sim", "DAP/H por arvore, WD",
         "censo 4 + floristico; WD por genero", "medio"),
        ("Vourlitis", "sim", "sim", "nao", "pendente",
         "parcial", "nao", "area, WD",
         "metadados/contato; WD por genero", "medio"),
        ("IFN_botanico", "nao", "nao", "nao", "nao", "sim", "nao",
         "DAP/H/AGB", "nao e inventario dendrometrico", "alto"),
        ("JCarbon", "nao", "nao", "nao", "nao (30/1984)",
         "texto", "nao", "area, data, DAP/H",
         "recuperar formularios originais", "alto"),
    ]
    columns = [
        "dataset", "dap", "altura", "densidade_madeira", "area_parcela",
        "especie_genero", "palmeiras", "o_que_falta", "como_obter", "impacto",
    ]
    return pd.DataFrame(rows, columns=columns)


def main() -> int:
    sfb = _sfb_registry()
    standards = _standard_registry()
    registry = pd.concat([sfb, standards], ignore_index=True)
    registry = registry.sort_values(["tipo", "equation_id"], kind="stable")
    OUT_EQUATIONS.parent.mkdir(parents=True, exist_ok=True)
    registry.to_csv(OUT_EQUATIONS, index=False, encoding="utf-8")
    missing = _missing_table()
    missing.to_csv(OUT_MISSING, index=False, encoding="utf-8")
    print(f"equacoes: {len(registry)} -> {OUT_EQUATIONS}")
    print(f"  SFB: {len(sfb)}; padroes: {len(standards)}")
    print(f"  com DAP: {int(registry['requer_dap'].sum())}; "
          f"com H: {int(registry['requer_h'].sum())}; "
          f"com WD: {int(registry['requer_wd'].sum())}")
    print(f"variaveis faltantes: {len(missing)} fontes -> {OUT_MISSING}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
