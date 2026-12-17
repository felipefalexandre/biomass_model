# 143 — Passo 17: fechamentos, R-06 (lacuna D-T25, I20 AFEX, PSM coords), R-12 pareado e D-T7

**Data:** 2026-12-17 · **Base:** commit `aa908c8` · **Natureza:** execução/implementação/testes; nenhum retreino, nenhuma promoção, nenhum champion; `data/` histórico somente leitura; novos artefatos em `data/reference/` versionados/commitados.

**Baseline de testes:** **342 passed, 0 failed, 0 errors, 0 skipped** (`junit_p17_final.xml`, 29,9 s; `sha256=eb6031a8e4238f3adf6b5e2eb1e93ce3da755a576e62111c1f8a93483d7cb9fc`). Era **337** ao fim do Passo 16; **+5** testes nesta rodada (`tests/test_fitofisionomia_paired.py` 3 + `tests/test_afex.py` 2). Baseline única atualizada em `docs/130`.

**Decisões registradas antes do código:** `docs/135 §11` (D-T28 teste pareado R-12 pré-registrado; D-T29 bloqueio formal reaberto I22/PSM coords; D-T30 R-13/R-09 parciais; D-T7-passo17). Resultados atualizados em D-T26 e D-T24 (`docs/135 §10`).

---

## 1. Passo 17.0 — fechamentos de baixo risco

### 1.1 Evidências pequenas novas/versionadas (com hash conferindo)

Novos artefatos desta rodada em `data/reference/validation/` (commitados; nenhum novo manifesto em `data/manifests/` necessário):

| Arquivo novo | bytes | SHA-256 |
|---|---:|---|
| `fitofisionomia_paired_v1.json` | 117.680 | `c613670cc9351245aaf4d4a1f9e5ee4020707cc9992b0e5888f947e3ac9417fc` |
| `afex_2021_source_checklist_v1.json` | 4.861 | `28a87f9db89e7807601ade3f1e41d096f4bc69f498126a9cc0e344e7b556af53` |
| `afex_2021_observations_v1.csv` | 28.463 | `f67ba9003f113f514621efb259041600719fdbbd92eb531b44db5e280f941e85` |
| `afex_2021_ingest_v1.json` | 15.511 | `643f69296968fb9839a95ca484c8b1202d1091d1e273bfc17797df8866d8fc9e` |
| `g2_pass17_report_v1.json` | 17.000 | `41d4744668b3628d3e0043a5b02916ddfc048c6488d7706be7ecd7b91d0e2fd6` |

Já versionados em rodadas anteriores e usados como referência (inalterados): `g2_draft_coverage_v1.json` (`222b5eef…`), `g2_draft_v1.json` (`fc1065c1…`), `g2_loso_v1.json` (`5e4d68ff…`), `g2_source_checklist_v1.json` (`3c81c075…`), `beltran_aleman_2021_{source_checklist_v1.json,observations_v1.csv,ingest_v1.json}` (`13bf45ae…`, `c90751e2…`, `63cf4c57…`), `r24_ibge_fitofisionomia_v1.json` (`4ae02ab3…`), `produto_c_paragominas_2018_v2_ibge_fitofisionomia.json` (`2afde345…`).

### 1.2 Lacuna D-T25 por bioma/estrato (critério do projeto, não CEOS)

Base: `g2_draft_coverage_v1.json` (`222b5eef…`) + `g2_pass17_report_v1.json` (`41d47446…`). D-T25 exige **≥30 parcelas independentes pós-2017** por bioma/estrato, CEOS sem falha crítica, coords ≤30 m/≥4 casas, área ≥0,25 ha, H/WD documentados ou `tree_source_v1` reproduzível, sítios nunca usados em ajuste/hiperparâmetro/calibração, nunca o holdout Maracá I08.

| Bioma/estrato | Exigido | Elegíveis pós-2017 | **Faltam** | Referência condicional pré-2017 (NÃO conta) |
|---|---:|---:|---:|---:|
| Amazônia | 30 | **0** | **30** | 54 (CEDA_MANAUS 23 + ORNL_MODERN_FN2015 31) |
| Cerrado | 30 | **0** | **30** | 27 (PLOS2018 27; 50 totais, 23 excluídas ≤25 km) |

**Por que as pré-2017 condicionais (81 primary kept; 54/27) não contam:** D-T25 restringe o cômputo a parcelas **independentes pós-2017**; a linha congelada é pré-2017 (CEDA 2014, FN 2015, PLOS 2007–2014) e condicional (PLOS sem área/suporte — `criterion_area` falha em 50/50, 27 primary; CEDA com equação não detalhada no shapefile; FN ponto sem polígono e subparcela 0,025 ha). Os 104=54 full/50 conditional do `ceos-check` são triagem automática sem `criterion_temporal` e não equivalem a validação CEOS plena; as 23 PLOS excluídas por ≤25 km reforçam o buffer. Nenhuma delas preenche vaga G2.

**Quais fontes podem fechar cada vaga (capacidade declarada; nenhuma conta hoje):**

| Bioma | Fonte | Status | Capacidade / papel para fechar vagas |
|---|---|---|---|
| Amazônia | **I19 ForestPlots** | bloqueado_acesso_por_registro | rede Amazônia (inclui PSM-01/02/03 e outras parcelas); nº elegível pós-2017 a confirmar após registro; **fonte principal** |
| Amazônia | **I20 AFEX** (Cunha 2021) | ingerido_parcial_sem_coordenadas | **32 parcelas de 0,25 ha** (4 blocos × 8 tratamentos; controle n=4); sem coords hoje; mesmo com coords exige decisão sobre desenho de fertilização/pseudorreplicação em um sítio → **não contabilizado** |
| Amazônia | **I22 Beltrán-Alemán** | bloqueio_formal_reaberto (sem coords) | 3 parcelas; se coords liberadas, apenas **PSM-01 (0,530 ha) e PSM-02 (0,334 ha)** passam área ≥0,25 ha; **PSM-03 (0,192 ha) falha `criterion_area`** → capacidade máxima **2** |
| Amazônia | I23 ForestGEO Manaus | bloqueado_acesso_registro | 1 parcela grande/1 sítio; ≥30 parcelas independentes não confirmado |
| Amazônia | I07 RAINFOR / I21 GEO-TREES | bloqueados (metadados/login) | capacidade pós-2017 elegível desconhecida |
| Amazônia | I10 Maracá censo | bloqueado_ingerível_para_G2 | mesmo sítio do holdout I08; **D-T25 proíbe Maracá I08 como validação externa** → não pode fechar vagas |
| Cerrado | **I16 Zimbres2021** | bloqueado_dados_plot_level_nao_publicados | compilação com **1.373 parcelas de campo (1995–2020)** + 485 amostras LiDAR (1.858 total); Figshare só tem o PDF; potencial >30 após filtro pós-2017/coords/área/H/WD/CEOS, a confirmar após obter dados |
| Cerrado | **I17 Costa2021** | bloqueado_dados_nao_baixados | dados plot-level não baixados; capacidade a confirmar |
| Cerrado | **I18 Sano2020** | bloqueado_dados_nao_baixados | n≈15 parcelas; cobre no máximo 15/30 (insuficiente sozinho) |
| Cerrado | **I19 ForestPlots** | bloqueado_acesso_por_registro | parcelas Cerrado na rede; nº elegível a confirmar |
| Cerrado | — | — | nenhuma fonte adquirida hoje cobre Cerrado pós-2017 |

### 1.3 I22 — limitações confirmadas como bloqueio formal reaberto (não é fonte validada)

`g2_pass17_report_v1.json.acquisition.i22_block_reopened` + `beltran_aleman_2021_ingest_v1.json` (`63cf4c57…`):

- **Sem coordenadas de parcela** no depósito Mendeley (só `forest_type`/`altitude`); **3 parcelas** (PSM-01/02/03); **PSM-03 0,192 ha <0,25 ha**; **altura medida em 341/676** indivíduos com DAP (341/722 total; 0 palmeiras), não usada na AGB primária (Chave 2005 moist DAP apenas); árvores/palmeiras 722 indivíduos, censo 3 2018.
- **Não tratar como fonte validada**: não elegível D-T25/G2; `tree_reproducible=true` (R-16) apenas evidência de equação/estrutura. DONO ciência/dados; **prazo 2027-01-31**; pedido formal de coordenadas oficiais PSM-01/02/03 via ForestPlots.net (registro) e/ou autores (licença atual do depósito CC BY 4.0; registrar termos da resposta).

### 1.4 Nova fonte pós-2017 adquirida/ingerida nesta janela — I20 AFEX (Cunha et al. 2021)

- **Fonte/licença:** NERC EIDC, DOI **10.5285/c2587e20-ba4a-4444-8ce9-ccdec15b0aa3**, **OGL v3 (OGL-UK-3.0)**; pacote `afex_tree_census.zip` `sha256=7f9c9a65…`, `tree_census.csv` `sha256=2284c51f…` (674.708 B; latin-1, sep `;`), tabela auxiliar de tratamentos `AFEX2.0_Treatments.csv` `sha256=c0a47a1a…` (GitHub do artigo, só metadados de tratamento). Brutos em `data/raw/inventarios/afex_2021/` (ignorados).
- **Comando:** `python tools/ingest_afex.py` → `afex_2021_source_checklist_v1.json` (`28a87f9d…`), `afex_2021_observations_v1.csv` (`f67ba900…`, 32 linhas), `afex_2021_ingest_v1.json` (`643f6929…`).
- **Conteúdo auditado:** 32 parcelas de 50×50 m (**0,25 ha**), 4 blocos (B1–B4) × 8 tratamentos de fertilização (4 parcelas cada; controle n=4); **4.915 registros**, **4.809 válidos / 106 inválidos**; censo 3 em **2019-05-07..14**; DBH_1/2/3 2017/2018/2019; **sem coordenadas lat/lon por parcela** (só Block/Plot/PlotID; PDF de suporte cita centro do sítio ~02°24'S 59°52'W), **sem altura total** (colunas MH = altura de medição/POM). WD lookup GWDD: species 2.665, genus 1.877, global 373 (auditoria; não usada na AGB primária).
- **AGB por parcela (Chave 2005 moist, DAP apenas; vivos DBH≥10 cm; mortos/perdidos excluídos):** faixa **342,49–804,46 Mg ha⁻¹**, p50 **564,26**. **Ressalva:** o PDF de suporte cita 322±54 Mg ha⁻¹ no sítio (outra equação/altura/WD) → a diferença é esperada; esta fonte é evidência de equação/estrutura, não verdade de campo nem validação.
- **R-16:** `tree_reproducible=true` (hash do CSV de árvores; equação vetada Chave 2005 moist; WD fonte/rank; altura sem imputação; regra de agregação por parcela). Observações canônicas: 32 linhas, `spatial_use=no_location`, `support_type=plot`, `geometry_wkt=""`, `lon/lat=NaN`, `evidence_tier=T3`, `fit_for_use=equation`, `independent=true`, flags de experimento de fertilização; árvores derivadas em `data/processed/afex_2021/afex_2021_trees_v1.csv` (`sha256=a1bf7b57…`, ignorado).
- **ceos-check (32 parcelas, `map_year=2019`, `temporal_checked=true`):** **32 `conditional`** — `criterion_coords` falha em 32/32; `criterion_area` passa 32/32 (0,25 ha); metadata/allometry/definition/temporal/independent passam 32/32. **Não elegível D-T25** (sem coords; além disso o desenho de fertilização 4 blocos/controle n=4/pseudorreplicação em um sítio exige decisão explícita antes de contar como ≥30 parcelas independentes). Bloqueio formal: dono ciência/dados; prazo **2027-01-31**; solicitar coords oficiais B1P1..B4P8 aos autores/EIDC e decisão sobre parcelas fertilizadas; licença OGL v3.

### 1.5 Verificação de `docs/135 §10` pós-merge (`aa908c8`)

Conferido: seção §10 (Passo 16) contém **D-T24, D-T25, D-T26, D-T27 e D-T7-passo16 uma única vez** (sem duplicidade), com a regra de registro antes do código; `aa908c8` reconciliou a remoção de duplicidade de D-T24/D-T25/D-T26 após merge. §11 (Passo 17) adiciona D-T28–D-T30 e D-T7-passo17; D-T26 e D-T24 receberam notas de resultado (avaliado/mantido bloqueado; generalização validada em 2º template) sem alterar o teor das decisões.

---

## 2. Passo 17 — R-06: status das fontes e decisão G2

`g2_pass17_report_v1.json` (`41d47446…`) consolida aquisição, bloqueios formais (o quê falta, dono, prazo), lacuna D-T25 e decisões.

| Fonte | Status | Bloqueio / falta | Dono | Prazo |
|---|---|---|---|---|
| I22 Beltrán-Alemán | **bloqueio_formal_reaberto** | coords PSM-01/02/03; 3 parcelas; PSM-03 0,192 ha; altura 341/676 | ciência/dados | 2027-01-31 |
| I20 AFEX | **ingerido_parcial_sem_coordenadas** | coords das 32 parcelas; sem altura total; decisão sobre desenho de fertilização | ciência/dados | 2027-01-31 |
| I19 ForestPlots | bloqueado_acesso_por_registro | registro/termos e download; principal fonte Amazônia/Cerrado | ciência/dados | 2027-01-31 |
| I23 ForestGEO Manaus | bloqueado_acesso_registro | acesso; 1 parcela = 1 sítio | ciência/dados | 2027-01-31 |
| I10 Maracá censo | bloqueado_ingerível_para_G2 | sem altura/espécie/WD; mesmo sítio holdout I08 (proibido como validação externa) | ciência/modelagem | 2027-02-10 |
| I07 RAINFOR | bloqueado_metadados | sem área/altura/WD/espécie/data; coords ~556 m; sem AGB/ha | ciência/dados | 2027-02-10 |
| I16 Zimbres | bloqueado_dados_plot_level_nao_publicados | dados plot-level não públicos (só PDF); 1.373 parcelas campo + LiDAR | ciência/dados | 2027-02-10 |
| I17 Costa | bloqueado_dados_nao_baixados | dados plot-level não baixados | ciência/dados | 2027-02-10 |
| I18 Sano | bloqueado_dados_nao_baixados | dados não baixados; n≈15 insuficiente sozinho | ciência/dados | 2027-02-10 |
| I21 GEO-TREES | bloqueado_acesso_login | acesso por login; dados não baixados | ciência/dados | 2027-02-10 |

**Decisão G2:** **manter `draft`** (`g2_closed=false`, `promotion_eligible=false`, `draft_to_final=manter_draft`); D-T25 não satisfeito (Amazônia 0/30, Cerrado 0/30 elegíveis pós-2017; condicionais pré-2017 54/27 não contam; I22/I20 sem coords; nenhuma fonte pós-2017 elegível). **Nenhum arquivo de G2 final gerado; registry intacto; 0 champion.**

**Reavaliação conjunta R-13/R-09 (D-T30/D-T27):** permanecem **parciais/pendentes**; 0 sítios independentes no polígono vs ≥30 do projeto; I20/I22 sem coords não validam estoque/IC/polígono; D-T17 ativo (nenhum IC de produto como calibrado em biomassa alta); dono ciência/modelagem; revisão **2027-01-31**.

---

## 3. Passo 17 — R-12 (diagnóstico pareado) e R-24

### 3.1 Teste pareado `cat_fitofisionomia_group_*` vs baseline (D-T26/D-T28)

Comando: `python tools/run_fitofisionomia_paired.py` → `data/reference/validation/fitofisionomia_paired_v1.json` (`sha256=c613670c…`, 599 linhas de `ready_r04_v3.csv`).

Protocolo (pré-registrado em D-T28; mesmo de R-08/benchmark): candidatos `baseline_rf` vs `baseline_plus_fitofisionomia_group` (one-hot de `fitofisionomia_group` ajustado **somente no treino do fold**, 4 níveis; 63 features base + 4 one-hot = 67 no 1º fold); folds espaciais 5 (bloco 200 km/buffer 25 km) + LOSO 2 fontes; seed 42; RF 60 árvores; conformal interno q90; pré-processamento/seleção de features só no treino; `leakage_checks` true (incl. `test_target_not_used`); `oof_coverage=1.0`.

| Esquema | Modelo | n | R² | RMSE | MAE | Viés | slope | sd_ratio | IC90 cobertura | IC90 largura |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| spatial | baseline_rf | 599 | 0,0897 | 71,165 | 49,476 | 4,047 | 0,159 | 0,475 | 0,860 | 201,677 |
| spatial | + fitofisionomia_group | 599 | **0,1705** | **67,934** | 45,859 | 2,367 | 0,221 | 0,521 | 0,898 | 204,146 |
| spatial | Δ (cand − base) | — | **+0,0808** | **−3,231** | −3,617 | \|viés\| −1,680 | +0,062 | +0,046 | +0,0384 | **+2,469 (pior)** |
| loso | baseline_rf | 599 | −7,594 | 218,661 | 210,493 | 201,934 | −0,089 | 0,295 | 0,105 | 257,266 |
| loso | + fitofisionomia_group | 599 | −7,506 | 217,540 | 209,315 | 201,237 | −0,078 | 0,267 | 0,109 | 257,274 |
| loso | Δ (cand − base) | — | +0,0879 | −1,121 | −1,178 | \|viés\| −0,696 | +0,011 | −0,027 | +0,0033 | +0,0078 |

Por bioma/estrato (spatial, Δ candidato − baseline): Amazônia n=235 ΔR² +0,0574/ΔRMSE −2,950/Δ\|viés\| −0,255/Δcobertura +0,0723/Δlargura +7,853; Cerrado n=364 ΔR² +0,1906/ΔRMSE −3,920/Δ\|viés\| −2,930/Δcobertura +0,0165/Δlargura −1,008. Por `fitofisionomia_group`: forest n=292 ΔR² +0,0181/ΔRMSE −0,854/Δlargura +5,648; savanna n=271 ΔR² +1,9276/ΔRMSE −13,730/Δlargura −1,288; ecotone n=19 ΔR² −0,1779/ΔRMSE +5,336/Δlargura +7,455; unknown n=17 ΔR² −3,3576/ΔRMSE +26,590/Δlargura +2,166. Por faixa (spatial, ΔRMSE/Δlargura): 0–50 n=413 −2,863/+0,413; 50–100 n=81 +1,629/+3,827; 100–150 n=47 −4,491/+6,446; ≥150 n=58 −7,069/+11,983.

**Decisão D-T28/D-T26:** status **`avaliado_mantido_bloqueado`** — critério pré-registrado não atendido por **`width_worse`** (largura IC90 worsens +2,469 Mg/ha; LOSO também +0,008); sem retreino definitivo, sem registry, sem champion (`registry_changed=false`, `retrain_executed=false`, `champion=false`). Apesar do ganho espacial agregado e em ambos os biomas, `cat_fitofisionomia_*` **segue bloqueado para retreino** enquanto F1 (treino IBGE × mapa MapBiomas) não for resolvido; D-T26 atualizado em `docs/135 §10`.

### 3.2 R-24 / R-12 — consolidação

D-T24 permanece: IBGE 1:250k v2026 é fonte oficial per-map para estratificação/reporte; `tools/audit_r24_ibge.py` generalizado e validado em 2º template (`par2018_agb_map_42px`, 42×42, 1 classe/158,76 ha; `r24_ibge_par2018_map42_v1.json`, `fbfc05f7…`), relatório histórico de Paragominas (`4ae02ab3…`) e Produto C v2 (`2afde345…`) preservados; `mapbiomas_groups_temporary_v1` (`is_ibge=false`) mantido para mapas sem IBGE; nenhum preditor adicionado (D-T26).

---

## 4. Passo 17 — D-T7 (retreino) e promoção

| Item D-T7 | Status | Evidência |
|---|---|---|
| 10a.1 alvo misturado resolvido | ✅ fechado | `docs/134 §1.0`; testes de alvo |
| 10b decisões P escritas | ✅ fechado | `docs/135` D-T1–D-T30 + forma de aceite §6 |
| D-T6 / D-T13 exportação versionada | ✅ fechado | `ready_r04_v2/v3` (599 linhas; `29ed02f2…`; manifesto `b4ad7a34…`) |
| R-08 / D-T14 calibração/regressão à média | ✅ fechado (decisão: não adotar) | `docs/139 §2`, `calibration_r08_v1.json` |
| R-20 / R-21 / R-22 / R-14 | ✅ fechados | `docs/138 §3`, `docs/140 §3` |
| R-24 / D-T24 fitofisionomia IBGE | ✅ fechado para fonte/estratificação por mapa | `4ae02ab3…`, `2afde345…`, map42 `fbfc05f7…` — `docs/141 §2`, `docs/142 §3`, `docs/143 §3.2` |
| R-06 / G2 real | ⚠️ parcial/bloqueado | I20 AFEX ingerido (`tree_reproducible=true`, 32 parcelas sem coords) e I22 bloqueio reaberto; `g2_pass17_report_v1.json`: G2 draft, `g2_closed=false`; D-T25 0/30 em Amazônia e Cerrado; blocos com dono/prazo — `docs/143 §1–§2` |
| R-13 validação de campo/estoque | ⚠️ parcial (D-T30/D-T27) | 0 sítios independentes no polígono vs ≥30; I20/I22 sem coords não validam mapa; revisão 2027-01-31 |
| R-09 aceite 85–95% independente | ⚠️ parcial (D-T30/D-T27) | OOF interno ~0,90; aceite independente não avaliável sem G2 final; revisão 2027-01-31 |
| D-T17 bloqueador G3 | ⚠️ ativo | Maracá IC90 cobertura 0,333 em biomassa alta; nenhum IC de produto como calibrado em biomassa alta |
| R-12 fitofisionomia preditor | ⚠️ bloqueado (D-T26 avaliado) | teste pareado `fitofisionomia_paired_v1.json` (`c613670c…`): `avaliado_mantido_bloqueado` por `width_worse`; sem retreino/registry/champion — `docs/143 §3.1` |
| R-11 suporte mínimo | ✅ fechado | `support_min_n_v1`, `reissue_v2` |
| R-10 não lenhoso | ⏸️ adiado | só com fonte externa + decisão |
| R-17 benchmark arquiteturas | ⚠️ diagnóstico sem vencedor | `architecture_benchmark_v1.json`; nenhuma candidata registrada/promovida |
| R-18 / R-19 | ⏸️ backlog P2/P3 | SITS/temporal e embeddings/active learning; dependentes de G2/partições externas |

**Decisão:** retreino **continua adiado**; nenhum aceite `d_t7_acceptance_v1` assinado (escopo restrito, defeito no model card com ticket, `approved_by`+data, prazo de revisão; não cobre mudança de população não diagnosticada). **Promoção impossível sem G2 final** (gate R-02 continua recusando os 11 challengers); nenhuma candidata R-17 registrada/promovida; registry `sha256=99d8ce3c4315a78dc4f9efd26c302b98846209c0d71b6349287637c8e1b7231d` (11 challengers, 0 champion); futuros retreinos, se aprovados, seriam `*_v2`/challengers com antigos preservados.

---

## 5. Backlog mantido e limitações

- **R-10** (não lenhoso): só com fonte externa + decisão; defaults/faixa low/high seguem não calibrados.
- **R-18** (SITS/temporal), **R-19** (embeddings/active learning), **R-17** (re-avaliação de arquiteturas só após G2/partições externas): P2/P3, sem promoção.
- G2 segue draft: nenhuma fonte pós-2017 com coordenadas entrou; AFEX tem 32 parcelas de 0,25 ha mas sem coords e desenho de fertilização exige decisão; I22 continua sem coords (PSM-03 <0,25 ha; altura 341/676).
- O teste R-12 melhora R²/RMSE espacial agregado (+0,081/−3,23) e ambos os biomas, mas piora largura IC90 (+2,47) e não resolve F1 treino IBGE × mapa MapBiomas; nenhum preditor liberado.
- IBGE 1:250k é generalizado/estático; raster por mapa-template; Produto C v2 de Paragominas experimental, sem champion, IC não calibrado em biomassa alta (D-T17).

---

## 6. Verificação, ledger e arquivos

**Comandos e saídas:**

- `python tools/audit_g2_coverage.py` → `g2_draft_coverage_v1.json` (`222b5eef…`; já versionado no Passo 16).
- `python tools/run_fitofisionomia_paired.py` → `fitofisionomia_paired_v1.json` (`c613670c…`, 599 linhas; decisão `avaliado_mantido_bloqueado`, `failed_criteria=["width_worse"]`, sem retreino/registry/champion).
- `python tools/ingest_afex.py` → `afex_2021_source_checklist_v1.json` (`28a87f9d…`), `afex_2021_observations_v1.csv` (`f67ba900…`, 32 linhas), `afex_2021_ingest_v1.json` (`643f6929…`); bruto zip `7f9c9a65…`, `tree_census.csv` `2284c51f…`; `tree_reproducible=true`; ceos 32 conditional (coords); AGB p50 564,26 Mg/ha (Chave 2005 moist; ressalva vs 322±54 do PDF).
- `python tools/build_g2_pass17_report.py` → `g2_pass17_report_v1.json` (`41d47446…`); lacuna D-T25 0/30 em Amazônia e 0/30 no Cerrado; G2 `manter_draft`; 10 blocos.
- `python -m pytest --junitxml=data/processed/junit_p17_final.xml -q --disable-warnings` → **342 passed, 0 failed, 0 errors, 0 skipped** (`sha256=eb6031a8e4238f3adf6b5e2eb1e93ce3da755a576e62111c1f8a93483d7cb9fc`).

**Código/ferramentas novos ou alterados:** `src/biomass_model/inventory/afex.py` (novo), `src/biomass_model/fitofisionomia_paired.py` (novo), `tools/run_fitofisionomia_paired.py`, `tools/ingest_afex.py`, `tools/build_g2_pass17_report.py`; testes `tests/test_afex.py` (2) e `tests/test_fitofisionomia_paired.py` (3). Evidência anterior preservada: `g2_draft_v1.json` `fc1065c1…`, `r24_ibge_fitofisionomia_v1.json` `4ae02ab3…`, `produto_c_paragominas_2018_v2_ibge_fitofisionomia.json` `2afde345…`, registry `99d8ce3c…`, `reissue_v1` `bb1f8b47…`, `reissue_v2` `255f7621…`, `produto_c_paragominas_2018_v1.json` `66bb9d0d…`, `ready_r04_v2/v3`, bundles/mapas históricos.

**Ledger `data/`:** novos versionados em `data/reference/validation/` listados em §1.1 (commitados); `data/raw/inventarios/afex_2021/` e `afex_tree_census.zip` brutos ignorados; `data/processed/` (junit p17, árvores AFEX, logs) ignorado. Após commit: `git status --porcelain -- data/` vazio. Nenhum champion; nenhum retreino/promoção.
