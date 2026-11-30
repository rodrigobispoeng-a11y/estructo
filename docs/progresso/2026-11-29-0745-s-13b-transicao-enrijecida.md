## 29/11/2026 — S.13b Pórtico com a viga de transição enrijecida (pilares)

Pedido (coordenador, 29/11/2026): seguir com a S.13b, prioridade porque o P7 do FRONTEIRA ficava contra a segurança
(N 3,8 tf no pórtico elástico; 7,98 no TQS).

- `analitico.pilares_nascendo`: `vigas_de_transicao` (pela geometria, «Sempre», «Nunca»), `portico_enrijecido`
  (Iy e Iz × MULETR só no ELU_vertical) e `resolver_enrijecido` (verticais resolvidos de novo; horizontais reaproveitados).
- `aplicacoes.pilares_do_modelo.portico_resolvido` devolve `PorticoResolvido` (a mesma tupla, com `.enrijecido`);
  `esforcos_da_transicao` leva à envoltória do dimensionamento os esforços do enrijecido dos pilares que nascem em
  viga (`pilares.dimensionamento.processar_pilares(extras=...)`).
- Critério `portico_transicao_multiplicador` (Pórtico espacial; Vigas e Pilares), padrão 10 (MULETR do TQS V26).
- Testes em `tests/test_pilar_nascendo_carga.py` (modificadores só na VA e só no conjunto vertical; N do P3 maior no
  enrijecido; 1 desliga; envoltória dos pilares) e contagens de `test_criterios_por_elemento.py`.
- FRONTEIRA: Nd máx do P7 5,84 → 16,54 tf.

Pendências: S.13b2 (vigas pela envoltória dos dois, depois do #786) e S.13d (molas P1: sem elas o pórtico bate com o TQS).
