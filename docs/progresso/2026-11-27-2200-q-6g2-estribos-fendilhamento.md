## 27/11/2026 — Q.6g2: estribos fechados em volta do pilar contra o fendilhamento (22h00)

**Pedido:** o Eng. Rodrigo escolheu «Estribo fechado em volta do pilar» para os estribos do BLO-20 (D-666).

**O que mudou:**
- `armacao.fendilhamento_das_combinacoes`: por pilar, a maior falta do fendilhamento nas combinações (o que a pele
  não cobre, Q.6g) em x e em y, com o b do prisma e a zona de 0,1·b a b abaixo do topo; vai em
  `Necessidades.fendilhamento`;
- `armacao.estribos_fendilhamento`: peça «estribo fendilhamento» (fechada, ganchos a 135°) com centro no pilar,
  medidas b × b limitadas ao bloco, n = máx(⌈As,x/(2Aφ)⌉; ⌈As,y/(2Aφ)⌉; 2) camadas na zona, s ≥ 5 cm;
- `armar_maior` acrescenta as peças; nos outros arranjos sai o aviso para detalhar no editor;
- `bloco_maior_desenho`: retângulo em planta com a marca, camadas cortadas no corte que atravessa o estribo, croqui
  à direita do da pele.

**Oráculo:** `test_estribos_do_fendilhamento_a_mao` (bloco largo de 6 estacas: 6 ø8 C/8, 120 × 120, C = 498 cm à
mão); `test_estribos_do_fendilhamento_no_desenho`.

**Captura:** `docs/capturas/q6g2-estribos-fendilhamento.png`.

**Pendências:** ok visual do Eng. Rodrigo; estribos na vista 3D; faixa das camadas no corte (hoje a chamada leva só
a quantidade total); outros arranjos (bloco de até 3 estacas e poligonal).
