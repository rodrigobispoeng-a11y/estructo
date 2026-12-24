## 24/12/2026 — SE.8b: armadura das estacas na prancha, tensões e bacia de recalques

- Prancha de blocos: com a fundação agregada ao pórtico, os detalhes das estacas usam a armadura da interação solo-estrutura, estaca por estaca.
  Mais de uma armação no mesmo diâmetro: a letra no título («ESTACAS Ø40A») e as estacas pelos números da locação, também sem agregar.
- Estaca que nenhum arranjo de barras atende: a seção com a tarja «IMPOSSÍVEL DIMENSIONAR» e o aviso.
- Janela da interação: aba «Tensões» (atrito por trecho, ponta e concreto) e aba «Bacia de recalques» (mapa em cores com curvas, recalque dos
  pilares e distorção angular entre vizinhos). As mesmas informações no relatório em PDF.
- D-2798: registrada a decisão do Eng. Rodrigo de manter o mínimo de 6 barras na estaca moldada no local. D-2799: a bacia soma o efeito das estacas; a do
  TQS é um ajuste do 3º grau (cartão).
- Exemplo: tensões e bacia em 0,6 s; relatório de 13 folhas em 3,5 s. Capturas: `docs/capturas/SE.8b-*.png`.
- Revisor: reprovado na 1ª rodada. Corrigidos, com teste: o detalhe antigo das estacas ficava junto dos novos quando a armação se dividia; faltava o aviso da
  estaca encurtada pela rocha; falha na armadura de um bloco derrubava os outros detalhes; atrito da estaca tracionada sem o fator 0,7; distorção de
  ELU comparada com limite de serviço; e a distorção angular não tinha teste.
- Lista: o seletor «Envoltória de ELU» não muda as abas Tensões e Bacia, que usam a de serviço (o texto da aba avisa).
- Pendente: sapatas e tubulões na bacia e as tensões nas bases (SE.6, SE.3c).
- Revisor, 2ª rodada: o detalhe antigo saía também quando o cálculo do diâmetro dele falhava. Agora só sai se todas as estacas desse diâmetro
  estiverem nos detalhes novos (ou se o diâmetro não existir mais), em qualquer pavimento.
