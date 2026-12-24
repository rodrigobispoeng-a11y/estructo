## 23/12/2026 — P.15d2: conferência da armadura adotada × calculada nos blocos

- Cada peça da armação do bloco guarda o As que o dimensionamento pediu (`Peca.as_req`), nos cinco arranjos: 2 estacas, 4 ou mais, malha
  uniforme, poligonal e 1 estaca, e no modelo de 14/11.
- O detalhe do processamento leva a exigência por marca em `aplicacao["exigido"]`. Marca que reúne peças diferentes vale pela mais exigida;
  blocos igualados, pela maior.
- Cada linha de tirantes e cada direção de malha se confere em separado dentro da marca: a folga de uma não cobre a falta de outra. Barra
  que o engenheiro acrescenta na mesma marca cobre a falta se a marca é de uma peça só e ela ainda está no desenho. A exigência acompanha o ferro pelo id, também
  depois de renumerar, apagar ou trocar a bitola.
- A adotada sai dos ferros do próprio desenho, então vale para bitola, quantidade e faixa editadas e para ferro apagado.
- Editor do detalhe: tabela «Adotada × calculada» na barra lateral, refeita a cada edição, e confirmação ao gravar abaixo do cálculo. A Central
  mostra o ARM-01 com o link do bloco.
- O detalhe de partida, sem processamento, continua sem conferência.
- Bloco poligonal: a malha somava menos que o pedido de distribuição ou superior, porque as barras do bico não cabem. Agora ganha barras até
  somar o pedido (5,00 cm² em y no triângulo dos testes: 15 ø6,3 = 4,68 passaram a 17 ø6,3 = 5,30). Só esses desenhos mudam.
- Detalhe de bloco já editado ou verificado aparece como desatualizado até ser refeito, porque o gravado não tem a exigência.

Teste: `test_conferencia_blocos_p15d2.py`, com contas à mão. Captura: `docs/capturas/P.15d2-conferencia-blocos.png`.

Hipótese: D-2702 (armadura das faces por metro na malha do bloco poligonal).

Limitação: bloco com a armadura importada do TQS não tem o As pedido por peça e fica sem a tabela.

Pendência: P.15d3 (pilares e vigas).
