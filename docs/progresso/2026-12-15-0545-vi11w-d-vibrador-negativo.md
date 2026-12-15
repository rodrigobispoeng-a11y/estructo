## 15/12/2026 — VI.11w altura útil do negativo com a abertura do vibrador (D-2317)

- Vigas: no CG do arranjo que dá a altura útil (D-2311), abertura de 40 mm para o vibrador nas barras de cima e última
  camada com uma barra só, como o CAD/Vigas do TQS (284 de 287 CGs do RELGER da obra-padrão iguais, antes 226).
- Critérios novos `vigas_d_vibrador_negativo` e `vigas_d_camada_uma_barra`. Roteiro `tools/bench/cg_arranjo_relger.py`.
- Não muda o arranjo do desenho, só a As calculada.
