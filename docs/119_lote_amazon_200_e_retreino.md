# 119 — Lote +200 Amazônia e retreino da base ampliada

**Status:** execução e diagnóstico (2026-12-11). O lote fechou 145/145 após retry; a base com
features passou a **611** amostras (233 IFN Amazônia + 369 IFN Cerrado + 9 Maracá). O retreino
mostra que a Amazônia ampliada é **muito mais heterogênea** que a base anterior: 104 dos 233
sítios IFN estão em MapBiomas classe 15 (pastagem), com AGB baixa. A CV cai de ~0,47 (46 sítios)
para ~0,18 (233 sítios), e a filtração por domínio recupera parte do desempenho. **Nada foi
promovido.**

## 1. Fechamento do lote

- Retomada pós-crash com `--limit 145` (jobs 4). Resultado: **136 ok + 9 falhas** de conexão
  (`CURL error: Recv failure: Connection was reset`).
- Retry direcionado com `--ids` nas 9: **9/9 ok**. `static` = **611** linhas.
- Nenhum dado perdido; o pipeline é idempotente. Logs:
  `data/processed/batch_features_amazon_run2.log`,
  `data/processed/batch_features_amazon_retry.log`.

Composição com features:

| Bioma/fonte | n |
|---|---:|
| IFN Amazônia | 233 |
| IFN Cerrado | 369 |
| Maracá | 9 |
| **Total** | **611** |

## 2. O que o +200 trouxe

Distribuição da AGB nas 233 IFN Amazônia:

| Estatística | Mg/ha |
|---|---:|
| média | 76,5 |
| mediana | 37,2 |
| p25 | 8,8 |
| p75 | 114,6 |
| mínimo | 0,1 |
| máximo | 456,2 |

Por UF (média/mediana): MA 21,4/8,8; PA 57,9/34,6; RO 72,9/38,0; AP 74,5/28,0; RR 95,9/46,6;
AC 101,7/104,4; MT 103,1/84,6; AM 157,2/137,5; TO 40,9/35,3.

Por classe MapBiomas: **classe 15 = 104**; classe 3 = 78; classe 6 = 17; classe 11 = 16;
classe 12 = 6; demais = 12 (inclui 1 NaN). Ou seja, a maior parte dos novos sítios não é
floresta/savana do domínio 3/4: é pastagem ou vegetação não-florestal. As fitofisionomias
incluem Savana gramíneo-lenhosa e Contato (Ecótono/Encrave), além de Floresta Ombrófila.

Anos: 2017 = 85, 2018 = 102, 2015 = 1, 2019 = 3, 2021 = 15, 2022 = 11, 2023 = 16.

## 3. Retreino (mesmos folds espaciais com buffer)

Protocolo: `tools/train_biome_models.py`, 400 árvores, bloco 200 km/buffer 25 km, split de
Maracá por trilha (L5/L6 = holdout). Holdout de Maracá = 3 células/20 parcelas.

| Cenário | n Amazônia | CV R² | CV RMSD | Maracá viés | Maracá RMSD | Maracá R² |
|---|---:|---:|---:|---:|---:|---:|
| `amazon_baseline` (todas as 233) | 228 | 0,181 | 86,4 | −92,0 | 96,8 | −1,94 |
| `amazon_maraca` (233 + 6 células) | 234 | 0,186 | 89,7 | +13,3 | 51,7 | 0,16 |
| `amazon_baseline` sem classe 15 | 124 | 0,247 | 92,5 | −84,9 | 89,1 | −1,49 |
| `amazon_maraca` sem classe 15 | 130 | 0,249 | 96,1 | +9,2 | 51,2 | 0,18 |
| `amazon_baseline` só 3/4/6 | 95 | 0,265 | 93,1 | −95,1 | 97,4 | −1,98 |
| `amazon_maraca` só 3/4/6 | 101 | 0,242 | 98,2 | +15,6 | 48,3 | **0,27** |
| `cerrado` (referência) | 367 | 0,157 | 41,3 | — | — | — |

Artefatos: `data/processed/features/train_611/models/`,
`.../diag_no_pasture/`, `.../diag_domain_346/`.

## 4. Leitura

- A queda de CV em relação a `docs/116`/§11.49 (Amazônia ~0,47 com 46 sítios) **não é
  comparável**: a base anterior era menor e dominada por floresta; a nova inclui pastagem e
  vegetação aberta. O CV mais baixo é mais honesto, não necessariamente pior.
- A filtração de domínio (sem classe 15 ou só 3/4/6) melhora a CV (0,18 → 0,25/0,27), mas
  **não resolve** a transferência para Maracá: o baseline continua com R² negativo; o
  `amazon_maraca` melhora por incluir 6 células de Maracá no treino, e o holdout é interno e
  intercalado (docs/118).
- **No mesmo conjunto 3/4/6 (n=95), a diferença é pequena e inconclusiva:** modelo com todas
  as IFN R² 0,206/RMSE 96,8 vs modelo só 3/4/6 R² 0,265/RMSE 93,1. Bootstrap pareado (5.000
  reamostragens): ΔR² = +0,060 (IC95 −0,029 a +0,139); ΔRMSE = −3,6 (IC95 −8,8 a +1,6). O IC
  cruza zero; o ganho não está estabelecido com n=95. A decisão é mais de **coerência de
  escopo** do que de ganho comprovado.
- O modelo ainda regride à média e subestima/superestima conforme o domínio. O gargalo segue
  sendo **representatividade e alta biomassa**, não a escolha de uma feature isolada.
- **Decisão pendente:** usar todas as IFN (inclui pastagem) ou restringir o treino ao domínio
  mapeado (3/4, eventualmente 6). Não alterar o filtro sem aprovação e sem comparar com o
  desenho de validação. A classe 15 não é mapeada como AGB no produto atual.

## 5. Próximos passos

1. Decidir explicitamente a regra de domínio do treino (todas as IFN × 3/4/6) e registrá-la em
   ADR; se filtrar, revalidar Cerrado e a curva de aprendizado.
2. Repetir a ablação de clima com os folds congelados e a base de 611, separando por domínio.
3. Buscar sítios independentes de alta biomassa (RAINFOR, inventários amazônicos) — Maracá
   continua stress test, não árbitro principal.
4. Manter `amazon_maraca`, `amazon_sem_pastagem` e `amazon_346` como challengers; nenhum
   champion.
