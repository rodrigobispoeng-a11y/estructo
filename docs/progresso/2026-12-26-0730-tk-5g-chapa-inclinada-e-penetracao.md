## 26/12/2026 — TK.5g e TK.5h: chapa simples inclinada e solda de penetração

- A chapa simples pode acompanhar a viga inclinada, e o componente 146 do Tekla numa viga inclinada passa a virar ligação, com a folga medida. Antes ficava em peças soltas.
- As ligações têm «Tipo de solda»: filete ou penetração total. O componente 128 vira «Viga soldada», com a penetração.
- Na comparação com o Tekla, a perna guardada de uma solda que deixou de ser filete não conta mais como mudança daqui.
- As ligações verificadas de projetos salvos antes de um parâmetro novo não saem mais da prancha: o que falta vale o padrão.
- D-3820 e D-3821. Capturas: `tools/bench/capturar_tk5g.py`.

Pendente: a rodada no Tekla (`tekla_componentes_daqui.py --terceira`), com a viga inclinada para cima e para baixo, duas colunas e o atributo do tipo da solda.
