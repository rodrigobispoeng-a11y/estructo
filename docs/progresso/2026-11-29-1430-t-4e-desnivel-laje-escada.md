## 29/11/2026 — T.4e: desnível da laje e escada de outra planta na conferência da fôrma

- `tqs/formas_dxf._lajes`: o número no DIMLAJE abaixo do nome da laje («-17») é o desnível do topo, comparado com
  `Laje.rebaixo` (positivo para baixo). Cada número pertence ao nome mais próximo acima dele, até 30 cm para o lado e
  1,50 m abaixo; no FOR0006 do Guilherme-Anna o «-127» da L402 está 1,07 m abaixo. Uma laje rebaixada no Estructo sem
  número na fôrma também é apontada.
- Nome de escada lançada em qualquer planta do edifício deixou de ser «laje que não está na planta». A E1 do Térreo
  aparece também na fôrma do Subsolo e era apontada nas duas.
- Isso veio de uma implementação paralela do T.4b–T.4d nesta frente (#809). O #789 entrou antes e ficou como base;
  daquele trabalho só estas duas regras foram trazidas.
- Edifício de conferência (fora do repositório): as diferenças de laje das 6 plantas zeraram (E1 nas duas plantas).
  L214 (-17) e L402–L404 (-127) conferem.
- Testes: 2 novos em `tests/test_tqs_formas_dxf_t4b.py`.
