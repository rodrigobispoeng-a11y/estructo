## 25/12/2026 — R.15 «Abrir verificação» no botão direito

Pedido do Eng. Rodrigo (25/12/2026): clicar num elemento no modelador ou no 3D e, com o botão direito, abrir a calculadora
específica dele com os resultados de verificação.

- `estructo/verificacao_do_elemento.py`: do que o processamento guardou, uma linha por seção (viga), lance (pilar), armadura
  (laje) ou combinação (sapata e bloco), e a entrada da calculadora de cada uma. Nada é dimensionado ali.
- Calculadoras com `mostrar_elemento`: a viga recalcula a seção escolhida; pilar, laje e sapata mostram o próprio resultado do
  edifício; o bloco roda o visualizador com as combinações do edifício. Calcular de novo é simulação e não altera o modelo.
- `estructo_ui/principal/verificacao_elemento.py`: a opção no menu da planta e o menu novo do 3D (botão direito parado; arrastado
  continua o panorama). Sem processamento, processa o grupo; sem resultado, diz o motivo e não abre com números de exemplo.
- A laje sem calculadora equivalente (nervurada, treliçada, recortada, com furo) abre só com os resultados e as plantas.
- Conferência no edifício-exemplo: 143 seções de viga com o mesmo veredito do edifício (As adotado igual em 140; 3 diferem ~6 %
  pelo d real); pilares P1 a P3 com o mesmo arranjo.

Pendências: sapata corrida (sem calculadora: a mensagem indica os Relatórios); perfis de aço, quando entrarem na main; furo de
viga, consolo e tubulão ainda sem a opção.
