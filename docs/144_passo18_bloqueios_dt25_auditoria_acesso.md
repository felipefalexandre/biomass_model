# 144 — Passo 18: fechamentos, auditoria de acesso R-06 (D-T25), R-24/D-T24 e D-T7

**Data:** 2026-12-17 · **Base:** commit `1122784` · **Natureza:** verificação/auditoria read-only e documentação; nenhum retreino, nenhuma promoção, nenhum champion; `data/` histórico somente leitura; novo artefato pequeno em `data/reference/` versionado/commitado.

**Baseline de testes:** **342 passed, 0 failed, 0 errors, 0 skipped** (`junit_p18_final.xml`, 26,6 s; `sha256=8b8bc819769aaa892f196cb171502d899de29768b397cf5038de04476e763c4f`). Sem testes novos nesta rodada (nenhuma lógica de biblioteca alterada; apenas script de relatório/auditoria e documentação). Baseline única atualizada em `docs/130`.

**Decisões confirmadas/registradas antes do código:** `docs/135 §12` — D-T26-confirmado, D-T29-confirmado, D-T30-confirmado, nota D-T25 (`criterion_temporal` avaliado obrigatório), D-T31 (R-24/D-T24 sem novo mapa) e D-T7-passo18.

---

## 1. Passo 18.0 — fechamentos de baixo risco

### 1.1 Evidência pequena nova/versionada

| Arquivo novo | bytes | SHA-256 |
|---|---:|---|
| `data/reference/validation/g2_pass18_report_v1.json` | 15.397 | `16f2522f247c20019c50424bc3db9c75feeb26b48c61396bb07b8eb2f063067a` |

Gerado por `python tools/build_g2_pass18_report.py`; nenhum novo manifesto em `data/manifests/` necessário nesta rodada. Referências usadas (inalteradas): `g2_draft_coverage_v1.json` (`222b5eef…`), `g2_pass17_report_v1.json` (`41d47446…`), `fitofisionomia_paired_v1.json` (`c613670c…`), `afex_2021_ingest_v1.json` (`643f6929…`), `beltran_aleman_2021_ingest_v1.json` (`63cf4c57…`), `g2_draft_v1.json` (`fc1065c1…`).

### 1.2 Verificação de `docs/135 §10/§11` pós-merges

Comando (`python -X utf8 -c` com regex sobre linhas `| D-Txx `):

- IDs únicos: `D-T24` 1, `D-T25` 1, `D-T26` 1, `D-T27` 1, `D-T28` 1, `D-T29` 1, `D-T30` 1, `D-T7-passo16` 1, `D-T7-passo17` 1 → **todos únicos**.
- Seções: `## 10. Decisões P do Passo 16` 1; `## 11. Decisões P do Passo 17` 1; `## 12. Confirmações e decisões P do Passo 18` 1.
- Notas de resultado presentes: **D-T26** (`Resultado Passo 17` — `avaliado_mantido_bloqueado`) e **D-T24** (`Resultado Passo 17` — generalização validada em 2º template). Sem duplicidade; nenhuma correção necessária.

### 1.3 Bloqueios formais I22/PSM e I20/AFEX reafirmados

- **I22 Beltrán-Alemán (PSM-01/02/03):** bloqueio formal reaberto — **sem coordenadas de parcela**, 3 parcelas, **PSM-03 0,192 ha <0,25 ha**, **altura medida em 341/676** indivíduos com DAP; `tree_reproducible=true` (R-16) mas **não é fonte validada nem elegível D-T25/G2**. Licença atual CC BY 4.0; pedido formal de coords PSM-01/02/03 via ForestPlots.net (registro) e/ou autores; dono ciência/dados; **prazo 2027-01-31**.
- **I20 AFEX (B1P1..B4P8):** ingerido parcialmente **sem coordenadas de parcela**, sem altura total, 32 parcelas 0,25 ha em 4 blocos × 8 tratamentos (controle n=4); AGB p50 564,26 Mg/ha (Chave 2005 moist; ressalva vs 322±54 do PDF); `tree_reproducible=true` mas **não é fonte validada nem elegível D-T25/G2**. Licença OGL v3; pedido de coords B1P1..B4P8 aos autores/EIDC **e** decisão registrada sobre desenho de fertilização (tratamentos vs controle n=4; pseudorreplicação em um sítio) antes de qualquer uso como referência; dono ciência/dados; **prazo 2027-01-31**.
- **Lacuna D-T25 reafirmada:** **Amazônia 30 vagas** (0/30 elegíveis pós-2017; referência condicional pré-2017 54 = CEDA 23 + FN 31 não conta) e **Cerrado 30 vagas** (0/30 elegíveis pós-2017; referência condicional pré-2017 27 = PLOS 27, 50 totais com 23 excluídas ≤25 km, não conta). G2 segue `draft`/`g2_closed=false`; nenhuma fonte/coord nova obtida nesta janela.

### 1.4 Nota de resultado da D-T26

Teste pareado executado no Passo 17 e decidido **`avaliado_mantido_bloqueado`** (`fitofisionomia_paired_v1.json`, `c613670c…`; spatial R² 0,090→0,171/RMSE 71,17→67,93/ΔR² +0,081/ΔRMSE −3,23; ambos biomas positivos; IC90 cobertura 0,860→0,898; **largura pior 201,68→204,15** = `width_worse`; LOSO −7,594→−7,506/218,66→217,54). **Não é preditor liberado**; `cat_fitofisionomia_*` segue bloqueado para retreino até F1 (treino IBGE × mapa MapBiomas) ser resolvido e novo teste pareado atender o critério; sem retreino/registry/champion.

---

## 2. Passo 18 — R-06: auditoria de acesso público (2026-12-17) e decisão G2

`g2_pass18_report_v1.json` (`16f2522f…`) registra as checagens públicas desta janela (fontes listadas em `docs/143 §2`):

| Fonte | Checagem pública 2026-12-17 | Resultado | Bloqueio / dono / prazo |
|---|---|---|---|
| I22 PSM-01/02/03 | Mendeley API `x7nrbr98yt` revisitado: arquivo único `.xlsx` sem lat/lon por parcela; `forestplots.net/plot/PSM-01` 404; DOI `10.5521/forestplots.net/2025_3` não resolve anonimamente (404) | sem coordenadas | pedido via ForestPlots/autores; CC BY 4.0; ciência/dados; 2027-01-31 |
| I20 AFEX | EIDC zip `tree_census.csv`: só Block/Plot/PlotID/DBH/datas; PDF de suporte só centro ~02°24'S 59°52'W; `AFEX2.0_Treatments.csv` sem coords | sem coordenadas | pedido B1P1..B4P8 autores/EIDC + decisão de fertilização; OGL v3; ciência/dados; 2027-01-31 |
| I19 ForestPlots | site exige registro/login; pacote/DOI de exemplo não resolve anonimamente | bloqueado_acesso_por_registro | ciência/dados; 2027-01-31 |
| I23 ForestGEO Manaus | acesso/registro; dados não baixados | bloqueado_acesso_registro | ciência/dados; 2027-01-31 |
| I21 GEO-TREES | `data.geo-trees.org` público só tem mapa/GeoWiki; dados de parcelas dependem de login | bloqueado_acesso_login | ciência/dados; 2027-02-10 |
| I16 Zimbres | Figshare API `16616488`: único arquivo é o PDF do artigo (`1-s2.0-S0378112721007052-main.pdf`, 13.626.908 B); sem tabela plot-level pública | bloqueado_dados_plot_level_nao_publicados | solicitar base plot-level aos autores (CC BY 4.0 artigo; dados a confirmar); ciência/dados; 2027-02-10 |
| I17 Costa | busca web 2026-12-17 não localizou depósito público plot-level | bloqueado_dados_nao_baixados | localizar/ solicitar dados; ciência/dados; 2027-02-10 |
| I18 Sano/Bispo 2020 (`10.3390/rs12172685`) | artigo MDPI acessível: 15 parcelas 20×50 m (0,10 ha) de 2014 em cerradão (GO) | bloqueado/nao_elegivel_D_T25 | mesmo se obtidos, pre-2017 e área <0,25 ha não atendem D-T25 (n=15<30); ciência/dados; 2027-02-10 |

Nenhuma coordenada nem fonte pós-2017 elegível foi obtida nesta janela; nenhum novo dado foi ingerido. **Decisão G2:** manter **`draft`** (`g2_closed=false`, `promotion_eligible=false`, `draft_to_final=manter_draft`); D-T25 não satisfeito (Amazônia 0/30, Cerrado 0/30; condicionais pré-2017 54/27 não contam; I22/I20 sem coords). **G2 final exigirá, além do já disposto em D-T25, `criterion_temporal` avaliado (`map_year≠None`)**; nenhum arquivo G2 final gerado; registry intacto; 0 champion.

**R-13/R-09 (D-T30/D-T27 confirmadas):** permanecem **parciais/pendentes**; 0 sítios independentes no polígono vs ≥30 do projeto; I22/I20 sem coords não validam estoque/IC; D-T17 ativo (nenhum IC de produto como calibrado em biomassa alta); dono ciência/modelagem; revisão **2027-01-31**.

---

## 3. Passo 18 — R-24/D-T24 (opcional) e R-12

**D-T31/D-T24:** não há novo mapa-template demandado nesta janela; nenhuma nova rasterização foi feita. Mantidos: IBGE 1:250.000 v2026 como fonte oficial per-map para estratificação/reporte (não preditor — D-T26), `tools/audit_r24_ibge.py` generalizado por template preservando licença/hash/versão/paridade CRS/transform/shape e `fitofisionomia_source="ibge_raster"`, relatórios existentes `r24_ibge_fitofisionomia_v1.json` (`4ae02ab3…`) e `r24_ibge_par2018_map42_v1.json` (`fbfc05f7…`), Produto C v2 (`2afde345…`) e v1 (`66bb9d0d…`) preservados, e `mapbiomas_groups_temporary_v1` (`is_ibge=false`) para mapas sem IBGE. **R-12/D-T26:** pareado executado e mantido bloqueado (`c613670c…`); `cat_fitofisionomia_*` segue bloqueado até F1.

---

## 4. Passo 18 — D-T7 (retreino) e promoção

| Item D-T7 | Status | Evidência |
|---|---|---|
| 10a.1 alvo misturado resolvido | ✅ fechado | `docs/134 §1.0`; testes de alvo |
| 10b decisões P escritas | ✅ fechado | `docs/135` D-T1–D-T30 + §12 + forma de aceite §6 |
| D-T6 / D-T13 exportação versionada | ✅ fechado | `ready_r04_v2/v3` (599 linhas; `29ed02f2…`; manifesto `b4ad7a34…`) |
| R-08 / D-T14 | ✅ fechado (decisão: não adotar transformação/recalibração) | `docs/139 §2`, `calibration_r08_v1.json` |
| R-20 / R-21 / R-22 / R-14 | ✅ fechados | `docs/138 §3`, `docs/140 §3` |
| R-24 / D-T24 | ✅ fechado para fonte/estratificação por mapa | `4ae02ab3…`, `fbfc05f7…`, Produto C v2 `2afde345…`; `docs/144 §3` |
| R-06 / G2 real | ⚠️ parcial/bloqueado | I22 e I20 sem coords; auditoria de acesso `g2_pass18_report_v1.json` (`16f2522f…`); G2 `draft`/`g2_closed=false`; D-T25 0/30 em Amazônia e Cerrado; blocos com dono/prazo (2027-01-31/2027-02-10) — `docs/143 §2`, `docs/144 §1–§2` |
| R-13 validação de campo/estoque | ⚠️ parcial (D-T30) | 0 sítios independentes no polígono vs ≥30; I22/I20 sem coords não validam mapa; revisão 2027-01-31 |
| R-09 aceite 85–95% independente | ⚠️ parcial (D-T30) | OOF interno ~0,90; aceite independente não avaliável sem G2 final; revisão 2027-01-31 |
| D-T17 bloqueador G3 | ⚠️ ativo | Maracá IC90 cobertura 0,333 em biomassa alta; nenhum IC de produto como calibrado em biomassa alta |
| R-12 fitofisionomia preditor | ⚠️ bloqueado (D-T26 avaliado) | `fitofisionomia_paired_v1.json` `c613670c…`: `avaliado_mantido_bloqueado` por `width_worse`; sem retreino/registry/champion |
| R-11 suporte mínimo | ✅ fechado | `support_min_n_v1`, `reissue_v2` |
| R-10 não lenhoso | ⏸️ adiado | só com fonte externa + decisão |
| R-17 benchmark arquiteturas | ⚠️ diagnóstico sem vencedor | `architecture_benchmark_v1.json`; nenhuma candidata registrada/promovida |
| R-18 / R-19 | ⏸️ backlog P2/P3 | SITS/temporal e embeddings/active learning; dependentes de G2/partições externas |

**Decisão:** retreino **continua adiado**; nenhum aceite `d_t7_acceptance_v1` assinado (escopo restrito, defeito no model card com ticket, `approved_by`+data, prazo de revisão; não cobre mudança de população não diagnosticada). **Promoção impossível sem G2 final** (gate R-02 continua recusando os 11 challengers); nenhuma candidata R-17 registrada/promovida; registry `sha256=99d8ce3c4315a78dc4f9efd26c302b98846209c0d71b6349287637c8e1b7231d` (11 challengers, 0 champion); futuros retreinos, se aprovados, seriam `*_v2`/challengers com antigos preservados.

---

## 5. Backlog mantido e limitações

- **R-10** (não lenhoso): só com fonte externa + decisão; defaults/faixa low/high seguem não calibrados.
- **R-18** (SITS/temporal), **R-19** (embeddings/active learning), **R-17** (re-avaliação de arquiteturas só após G2/partições externas): P2/P3, sem promoção.
- G2 segue draft: nenhuma coordenada obtida nesta janela; I22/PSM e I20/AFEX seguem bloqueios formais; lacuna 30 vagas em cada bioma (Amazônia e Cerrado); D-T25 exige `criterion_temporal` avaliado.
- R-12: teste pareado melhorou R²/RMSE espacial, mas piorou largura IC90; mantido bloqueado; F1 não resolvido.
- IBGE 1:250k é generalizado/estático; raster por mapa-template; Produto C v2 experimental, sem champion, IC não calibrado em biomassa alta (D-T17).

---

## 6. Verificação, ledger e arquivos

**Comandos e saídas:**

- `python tools/build_g2_pass18_report.py` → `g2_pass18_report_v1.json` (`16f2522f…`); `docs135_unique=true`; lacuna D-T25 Amazônia 0/30 e Cerrado 0/30; resultados de acesso: I22/I20 sem coordenadas; I19/I23/I21 bloqueados por registro/login; I16 dados plot-level não públicos; I17 não baixado; I18 não elegível D-T25; `draft_to_final=manter_draft`.
- `python -m pytest --junitxml=data/processed/junit_p18_final.xml -q --disable-warnings` → **342 passed, 0 failed, 0 errors, 0 skipped** (`sha256=8b8bc819769aaa892f196cb171502d899de29768b397cf5038de04476e763c4f`).

**Arquivos novos/alterados:** `tools/build_g2_pass18_report.py` (novo), `data/reference/validation/g2_pass18_report_v1.json` (novo), `docs/135_decisions_p_passo10.md` (§12), `docs/144_passo18_bloqueios_dt25_auditoria_acesso.md` (novo), `docs/130_development_unblock_roadmap.md` (baseline), `HANDOFF.md` (retomada). Nenhum código de biblioteca/teste alterado nesta rodada.

**Preservados:** `data/reference/model_registry/registry.json` (`99d8ce3c…`), `reissue_v1.json` (`bb1f8b47…`), `reissue_v2.json` (`255f7621…`), `g2_draft_v1.json` (`fc1065c1…`), `fitofisionomia_paired_v1.json` (`c613670c…`), `afex_2021_ingest_v1.json` (`643f6929…`), `beltran_aleman_2021_ingest_v1.json` (`63cf4c57…`), `r24_ibge_fitofisionomia_v1.json` (`4ae02ab3…`), `produto_c_paragominas_2018_v2_ibge_fitofisionomia.json` (`2afde345…`), `produto_c_paragominas_2018_v1.json` (`66bb9d0d…`), `g2_pass17_report_v1.json` (`41d47446…`), `ready_r04_v2/v3`, bundles/mapas históricos.

**Ledger `data/`:** novo versionado em `data/reference/validation/` listado em §1.1 (commitado); nenhum novo bruto grande em `data/raw/` nesta rodada; `data/processed/` (junit p18, logs) ignorado. Após commit: `git status --porcelain -- data/` vazio. Nenhum champion; nenhum retreino/promoção.
