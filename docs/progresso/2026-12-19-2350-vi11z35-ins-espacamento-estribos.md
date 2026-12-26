## 19/12/2026 — VI.11z35: espaçamento mínimo dos estribos lido do PRJ-0001.INS (D-2321)

- **O que mudou:** `estructo/tqs/criterios_pasta.py` lê o `eepmin` do CAD/Vigas (PRJ-0001.INS da raiz, linha 14,
  2.º campo) para `vigas_d_estribo_s_minimo`; posição inesperada ou valor fora do intervalo fica o padrão, com aviso.
  Padrão do critério 8 → 10 cm (critérios limpos do TQS, obra-padrão).
- **Conferência:** notebook com TQS V25: 23 pastas (obra-padrão 10, obras do escritório 8, a contagem da tabela de
  padronizados acompanha); ESTRIB.LST da obra-padrão e da sonda EST-OP-TRE100C fecham o limite entre 9,9 e 10,1 cm.
  Placar das vigas da obra-padrão igual com 8 e 10 (esforços 587/588, aço 379/379 no pickle da Transição).
- **Testes:** `tests/test_tqs_ins_vigas_estribo_d2321.py` (5), mais os da D-2320 e dos critérios da pasta.
- **Pendência:** o mesmo valor no detalhamento (`vigas_estribo_s_minimo`) muda prancha: só com ok visual.
