## 28/11/2026 — PS.1 e PS.2: motor de análise e dimensionamento da piscina

Pedido do Eng. Rodrigo (28/11/2026 14h09–14h12 Cuiabá): piscina como elemento completo, lançada como paredes e lajes,
paredes dimensionadas vazia (empuxo do solo) e cheia, com as tensões na base sobre o solo.

O que mudou:
- `estructo/piscinas/analise.py`: malha estruturada de cascas MITC4 (ADR-0012) das paredes e lajes, base sobre
  Winkler (matriz consistente). Casos PP, AGUA, SOLO, SOLO_NA, AGUA_EXT, Q com uma montagem e uma fatoração só
  (`resolver_casos`, 2,1× mais rápido que caso a caso pelo `nucleo`, mesmo resultado); combinações ELU, ELS-CAR e
  ELS-FREQ; tensões no solo por nó; flutuação.
- `estructo/piscinas/dimensionamento.py`: reaproveita o motor do muro (flexão, VRd1, estádio II, wk, ρmín); flexo-
  tração (Fusco), Wood e Armer, armadura de 17.3.5.2.2 e escolha da barra que atende ELU, mínimos e wk.
- `analitico/solver/casca.py`: `_Local.forcas` separado do construtor (mesmo vetor, bit a bit).
- Critérios `piscinas_*` (8) na categoria nova Piscinas.
- Dúvidas D-810 a D-818.

Testes: `tests/test_piscina_ps1_analise.py` (10: pressões à mão, equilíbrio, simetria, parede longa = balanço
γw·H³/6 e K0·γ·H³/6 a 1,8 %, viga de Hetényi sobre base elástica, flutuação à mão, caminho rápido = núcleo) e
`tests/test_piscina_ps2_dimensionamento.py` (6: flexão, flexo-tração, retração e wk à mão; piscina 6 × 3 × 1,5 m).

Pendências: PS.3 (lançamento no modelador), PS.4 (tela de tensões e esforços), PS.5 (detalhamento e emissão).
