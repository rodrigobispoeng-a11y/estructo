## 07/12/2026 — VI.10b9a: nervuras de travamento da treliçada (achado C12)

Frente «Validação por obras reais» (thread «Igualar a torção das vigas ao TQS»).

O que mudou:
- `lajes/trelicada.travamentos_dos_enchimentos` (novo, puro): as faixas sem bloco ao longo da vigota, por coluna de
  blocos, juntando colunas vizinhas; faixa inteira (de viga a viga) ou parcial (de vigota a vigota).
- `analitico/grelha`: linha transversal no meio de cada faixa, retângulo b × (h − `grelha_trelicada_reducao_transversal_borda`),
  torção da vigota (÷ 100), ponta sobre a viga com o divisor da vigota (÷ 200), carga q × b; limites de linha agora
  aceitam vários trechos. Critérios `grelha_trelicada_travamentos` e `grelha_trelicada_travamento_folga_min` (D-1280).
- Teste: `tests/test_grelha_trelicada_travamento_vi10b9.py`.

Levantamento no notebook (só leitura): `entrega-c12\C12.md` e `C12-TRAVAMENTO.md`.

Pendências: VI.10b9b (leitura do TSd por trecho de estribo); peso próprio da faixa sem bloco; 10ª rodada das obras.
