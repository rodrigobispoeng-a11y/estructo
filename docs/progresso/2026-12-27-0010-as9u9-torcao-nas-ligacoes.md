## 27/12/2026 — AS.9u9: torção nas ligações das pontas da viga

- A torção que a força na borda dos vãos e a quebra em planta põem nas pontas da viga entra nos esforços das «Ligações do projeto», nos dois sentidos, e a ligação se calcula com ela (D-4047).
- A ponta articulada com torção que conte começa pela chapa de topo. A nota da peça diz a torção e onde verificá-la.

Obras já processadas: a ligação de viga nessas condições fica desatualizada ao reler os esforços e precisa ser calculada de novo.

Testes: `tests/test_torcao_nas_ligacoes_as9u9.py`.

Pendências: o requadro do piso só se calcula depois da junção com a main, que tem a ligação de viga em viga. Viga em tubo ou U não tem ligação na calculadora.
