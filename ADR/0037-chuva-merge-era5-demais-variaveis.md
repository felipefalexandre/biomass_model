# ADR-0037 — Chuva do MERGE/CPTEC; ERA5 para as demais variáveis climáticas

- **Data:** 2026-12-11
- **Status:** aceito (decisão do usuário)
- **Relaciona-se a:** ADR-0027 (referência), ADR-0033 (champion/challenger), ADR-0034
  (evolução incremental), docs/89 (chuva MERGE), docs/116 (temperatura/ERA5)

## Contexto

O challenger de clima (docs/116) mostrou que o conjunto completo do ERA5 melhora o Cerrado
(CV R² 0,122 → 0,142), mas **piora a transferência para Maracá** na Amazônia. A ablação indicou
que a chuva anual/climatologia do ERA5 é a principal responsável: é uma variável regional,
grosseira para o alvo de 30 m e redundante com um produto dedicado.

O projeto já tem o **MERGE/CPTEC** (diário, 0,1°, 2000–2025), com features de chuva
(`clim_*`: precipitação anual, estação seca, anomalias e janelas de 3/5 anos). É a fonte mais
adequada para chuva.

## Decisão

1. **Chuva operacional = MERGE/CPTEC.** As features `clim_*` são a única fonte de precipitação
   no treino e na inferência.
2. **ERA5 não fornece chuva.** `era5_tp_mm_day` e `era5_precip_annual_mm` deixam de ser features;
   `era5_features(..., include_precip=False)` é o default e o layer `era5` é reconstruído sem
   essas colunas.
3. **ERA5 permanece para:** temperatura (`era5_t2m_*`), radiação (`era5_ssrd_*`),
   evapotranspiração potencial (`era5_pev_mm_day`) e umidade do solo (`era5_swvl*`).
4. **Alinhamento temporal:** os layers `era5` e `climate` usam o `feature_year` do S2
   (fallback `reference_date`/`year`) e se realinham quando o `feature_year` muda.
5. **Sem vazamento:** a anomalia de chuva do MERGE usa baseline causal (`causal_years=10`,
   anos anteriores), não a janela fixa 2000–2020.
6. **Paridade:** o mapa usa `annual-map --era5-climatology causal` e as mesmas features
   `clim_*` do treino; `--era5-include-precip` fica só para modelos legados.

## Consequências

- O layer `era5` precisa ser reconstruído (ou ter as colunas de chuva removidas) antes do próximo
  treino; o layer `climate` do MERGE precisa ser construído/atualizado para as amostras.
- Modelos antigos que usavam chuva do ERA5 não são promovidos nem reproduzidos por default;
  exigem `include_precip=True`/`--era5-include-precip`.
- O challenger passa a ser avaliado como **MERGE-chuva + ERA5-temperatura/radiação/umidade**,
  com ablação por família e validação espacial; promoção continua exigindo ADR-0033.
