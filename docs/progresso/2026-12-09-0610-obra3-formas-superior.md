## 09/12/2026 — OBRA-3 R02 folha 014: fôrmas do pavimento superior como a 012 da entrega

- PDF da planta de fôrmas: os blocos de EPS da treliçada (camada CUBETA-ENCHIMENTO_*) em cinza claro, como a
  BLOCOEPS/208 da entrega; saíam pretos.
- O pavimento encartado (Cob. Hall) entra antes dos detalhes típicos, no alto e junto da planta
  (`gerar_folhas._lugar_na_zona(..., junto_da_planta=True)`); os típicos ocupam o resto junto das notas.
- Assunto «PAV. SUPERIOR / COB. HALL / PLANTA DE FÔRMAS / QUANTITATIVOS/DET. TÍPICO» e título do encarte «COB. HALL»
  (D-1336, hipótese).
- Testes: test_assunto_da_folha_com_pavimento_encartado; test_eo3_formas_entrega com «COB. HALL».
