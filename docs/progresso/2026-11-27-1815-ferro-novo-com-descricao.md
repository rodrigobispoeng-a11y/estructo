## 27/11/2026 — editor de armaduras: ferro e estribo novos nascem com a descrição (18h15)

**Pedido do Eng. Rodrigo (27/11/2026 12h26 Cuiabá):** «Adicionar um ferro deve criar a descrição na hora» e «O mesmo
vale para estribos».

**Causa:** no formato do TQS (viga, pilar) o ferro não escreve a própria chamada; no detalhe gerado ela é texto solto
do conjunto. As ferramentas Ferro reto, Estribo, Grampo, Estribo circular e Ferro genérico criavam só a barra, sem
chamada nem medidas. Nos outros formatos (laje, fundação, muro) a chamada já aparecia.

**O que mudou:**
- o ferro criado pelas ferramentas, no formato do TQS, liga `Ferro.cotas_trechos` (o mesmo do juntar/agrupar,
  `_unificar`): a chamada «1 N1 ø 10 C=200» numa linha e as medidas dos trechos, que acompanham as edições (mover ponta,
  grip, trocar bitola);
- estribo: a chamada embaixo do croqui, centrada (fora das pernas), e só as duas medidas externas (o lado mais longo e
  o mais longo não paralelo a ele), como o croqui do detalhe do pilar; sem as medidas dos ganchos;
- estribo circular: só a chamada (sem as medidas dos trechos do círculo);
- ferro genérico pela face: a vista na elevação continua só a barra; a descrição fica na cópia cotada, como antes.

**Teste:** `tests/test_ferro_novo_com_descricao_27_11.py` (6 testes; todos falham sem a mudança).

**Pendência:** ver no desenho se a posição da chamada do estribo agrada (a mesma régua de afastamento dos outros
textos, 1 mm abaixo do croqui).
