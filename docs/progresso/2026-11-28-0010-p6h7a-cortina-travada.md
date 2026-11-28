## 28/11/2026 — P.6h7a Cortina travada pelas lajes dos subsolos

### O que mudou
- `fundacoes/cortinas/dimensionamento.py`:
  - `lajes_da_cortina`: pavimentos entre o topo do terreno contido e o fundo, sem os de fundação e sem o piso no
    fundo (D-684 c);
  - `fases_travadas`: fases do app (balanço até o fundo, ativo; final com lajes rígidas, repouso, D-684 b);
  - a cortina integrada com laje no trecho vai ao motor com essas fases; aviso e hipótese próprios. Sem laje no
    trecho, continua em balanço com o aviso de antes.
- `tools/comparar_cortina_murocalc.py`: caso C10, a cortina travada com as mesmas fases digitadas no app. Os valores
  são iguais; aceita pavimentos e `integrado` por caso.
- D-684; D-600 com a hipótese 2 parcial; ROADMAP com P.6h7a [x] e P.6h7b nova.

### Testes
`tests/test_cortina_p6h7.py`: lajes à mão (com e sem DFS, não integrada), fases, números do MuroCalc (C10) e a
integrada sem laje.

### Pendências
- P.6h7b: as reações das lajes no pórtico e as estacas integradas à análise.
