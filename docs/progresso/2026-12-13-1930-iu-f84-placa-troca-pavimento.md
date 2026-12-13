## 13/12/2026 — IU.F84 Planta pela placa de vídeo: troca de pavimento e pré-seleção

Pedido do Eng. Rodrigo (13/12, versão local 0.1.1978): «o botão de seleção de pavimento não está fazendo a troca; o
pavimento fica fixo, às vezes a troca é feita»; «a pré-seleção também não está funcionando»; «mover um pilar ou viga não
deixa o elemento preso ao cursor como antes».

Causas (as duas só com a placa de vídeo, ligada por padrão desde o IU.F78, 13/12 15h11 UTC; os testes rodam com ela
desligada):
1. `DesenhadorPlaca.desenhar` reenviava os buffers só quando `CenaNaPlaca.versao` mudava. A versão recomeça em toda cena
   nova, e a troca de pavimento põe outra cena no canvas (cena guardada por pavimento, M2b). Com as duas cenas na
   mesma versão (o comum logo depois da montagem) a placa continuava pintando os traços do pavimento anterior; o
   seletor e o estado da planta trocavam, a tela não. Correção: cada `CenaNaPlaca` tem um número de série e o
   desenhador confere série e versão.
2. O brilho da pré-seleção fica na cena escondido. A `CenaNaPlaca` não guarda caixa de item escondido (NADA); quando ele
   aparece dentro da caixa de itens guardados (o brilho do pilar dentro do pilar), a região do Qt ficava «explicada»
   pelos guardados e o brilho não era lido de novo. Correção: `CenaNaPlaca.escondidos` (poucos itens) são relidos em
   toda atualização com regiões.

Testes: `tests/test_placa_troca_pavimento.py` (processo filho com xvfb + xcb, como o M1c): botões acima/abaixo oito vezes
com cenas guardadas, quadro na tela = o da primeira vez daquele pavimento (abaixo de 0,5 % dos pixels: fase do
tracejado) e pavimentos diferentes > 2 %; brilho sobre o pilar aparece na placa e some ao sair. Os dois falhavam na
main. Testes da placa, M2b, pré-aquecimento e modelador passam (52).

Pendências: o Mover flutuante na nuvem desenha o contorno preso ao cursor igual com e sem a placa; conferir no notebook
se o «preso ao cursor» volta com esta correção. Na nuvem (Mesa), a planta pela placa fica preta com a vista 3D aberta
ao lado (dois contextos GL na janela); não visto no Windows, fica anotado.
