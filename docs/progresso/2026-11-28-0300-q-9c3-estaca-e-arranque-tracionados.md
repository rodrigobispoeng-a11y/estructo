## 28/11/2026 — Q.9c3 estaca e arranque tracionados

- `armacao.suspensoes_da_trelica`, `Suspensao` e `Necessidades.suspensoes`: As = T/fyd por estaca tracionada.
- D-696 decidida («Só a espera da estaca»): sem peça nova; aviso com a área pedida; `nos.verificar` ancora a
  suspensão com α = 0,7 (gancho no topo) e boa aderência.
- Arranque tracionado deixa de ser recusado quando o nó do pilar tem a barra dimensionada (Q.5d3); sem ela, recusa com
  a mensagem «sem a armadura do pilar dimensionada».
- Testes: `tests/test_blocos_suspensao.py` (50 kN → 1,150 cm²; ℓb,nec 421,9 mm); `test_blocos_nos` atualizado para
  α = 0,7 na suspensão (decisão do Eng. Rodrigo); `test_necessidades_recusa_envoltoria_incompleta` usa o arranque sem
  barra.
- Desenho: nenhuma peça nova; blocos antes recusados saem no formato já aprovado.
