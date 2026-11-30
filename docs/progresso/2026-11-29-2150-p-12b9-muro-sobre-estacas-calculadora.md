## 29/11/2026 — P.12b9 muro sobre estacas na calculadora de muro

Thread «Calcular muro sobre estacas» (frente 7, calculadoras isoladas; fila do HANDOFF, item 4).

O que mudou:
- `estructo/fundacoes/muros/calculadora.py`: `EstacasIsoladas` (tipo do FundaCalc, Ø, s, L, capacidade informada ou
  pela sondagem, arrasamento, NA, camadas e SPT) em `DadosMuroIsolado.estacas`; `capacidade` chama o FundaCalc da
  calculadora de estaca (topo no fundo da base, ponta L abaixo, sem armadura); `modelo` põe `Muro.estacas` com a
  compressão admissível (Padm do FundaCalc ou a informada) e sem σadm; `resultado` é o `central.calcular_muro` do muro
  lançado mais a tração pela sondagem (D-894). Tipos aceitos: hélice, escavadas (sem e com fluido), raiz e pré-moldada
  circular (os do muro do MuroCalc).
- `estructo_ui/janelas/calculadora_muro.py`: seção «Fundação» (direta ou estacas em binário), painel das estacas e da
  sondagem (`janelas/sondagem_isolada.TabelaSondagem`, as tabelas da calculadora de estaca), resumo da Padm do
  FundaCalc; σadm desabilitado com estacas; h passa a 40 cm (bloco do MuroCalc) ao ligar as estacas se for menor.
- `estructo_ui/janelas/calculo_muro.py` (vale também para o muro lançado): forças das estacas em tf e distâncias em m
  na tabela (antes saíam «—»), arranjo com o feixe sobre as estacas e o estribo do bloco, resumo com as estacas no
  lugar da σadm; parâmetro `calculo` para a calculadora juntar a verificação D-894.
- Testes: `tests/test_calculadora_muro_estacas_p12b9.py` (15): oráculos [C] à mão do binário (M-A Ø40 c/1,5: 119,19 /
  74,19 / 27,75 kN; M-B Ø30 c/2,0: 418,11 kN) e da Padm e tração do FundaCalc (188,50 e 65,97 kN; 137,13 e
  49,48 kN).
- Capturas: `docs/capturas/P12b9-calculadora-muro-estacas.png`, `P12b9-calculadora-muro-sondagem.png`,
  `P12b9-detalhe-muro-estacas.png` (o detalhe v7 aprovado, sem mudança).

Pendências:
- D-894 a confirmar (tração pela sondagem também no muro lançado?).
- Para a calibração do detalhamento: no detalhe do muro sobre estacas da captura, o editor avisa «Base inferior, extremo
  da ponta: ancoragem não cabe (ℓb,nec = 47,1 cm, reto disponível 20,1 cm)» com a ponta de 30 cm e Ø12,5; e a ponta
  com Ø40 a 0,30 m da borda fica «Não verificado» no motor (ponta sem estaca sob ela). Comportamentos do motor/detalhe
  do muro, não desta fatia.
- A calculadora de estaca ainda tem as tabelas da sondagem próprias; pode passar a usar a `TabelaSondagem` comum.

### 29/11/2026 20h50 (Cuiabá) — P.12b9a seção esquemática

Pedido do Eng. Rodrigo no RV-845 («quero ver uma seção transversal do muro esquemática, para facilitar a inserção de
dados»): `estructo/fundacoes/muros/esquema.py` (geometria sem Qt, na convenção do motor) e
`estructo_ui/janelas/secao_esquematica_muro.py` (figura fixa em cima da lateral, cotas em corrente por baixo, H e h à
esquerda, t em cima; q, NA, solo à frente e estacas cortadas; a cota ou o elemento do campo com foco em destaque).
Capturas `docs/capturas/P12b9a-esquema-direta.png` e `P12b9a-esquema-estacas.png`.
