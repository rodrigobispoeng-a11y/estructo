## 28/11/2026 — Q.8b12 Campo de tensões na apresentação do mapa topológico

Pedido do Eng. Rodrigo (28/11, 1h28 em Cuiabá): comparar com as imagens do All-Block para chegar no mesmo resultado,
com outras cores, «daquela forma» (a apresentação do mapa topológico do B5, que ele aprovou).

Comparação com as referências (lado a lado na pasta privada REF-BLOCOS/lado-a-lado, fora do repositório) e o que mudou
em `estructo_ui/blocos/campo_tensoes.py`:
- Faixas apagadas: antes cubos dos elementos; agora a parte do sólido nas faixas à vista, recortada dentro dos
  elementos (`vtkClipDataSet` pelo valor) e suavizada como o B5 (sinc janelado, Taubin 1995). Só as de baixo
  apagadas: quatro camadas aninhadas, as de fora semitransparentes, isolinhas na de fora.
- Escala de compressão, tração e von Mises: azul → vermelho do B5 (cores próprias; a referência usa amarelo →
  vermelho). Componentes com sinal seguem azul → branco → vermelho.
- Isolinhas cinza 1 px nos limites das 10 faixas sobre a superfície.
- Notas ao lado da base da barra: «além de X: cor do fim» e «k de 10 faixas apagadas».
- Tensões principais como na referência: concreto em sombra, traços curtos de comprimento inteiro (≈ 0,7 do
  elemento), cor até o percentil 98 dos valores (acima, cor do fim), barra própria e nota «traço inteiro e cor do
  fim: 98 % dos valores»; com o campo igual à principal, casca clara da região acima de 15 % do máximo.
- Rótulo do máximo com moldura.

Mantido de propósito (regras anteriores do Rodrigo): barra pequena abaixo do view cube, reações em tf no 3D, tema do
Estructo.

Testes: `tests/test_blocos_campo_leitura.py` reescrito para a nova apresentação (oráculo: nenhum valor desenhado dentro
da faixa apagada; com «só ela e as de cima», o menor valor desenhado é o limite da faixa); 41 testes das telas do
campo, B5, cubo e unidades passando.

Pendências: faixa apagada da barra sem hachura (fica vazia); marca do fcm na barra; botão «mostrar todas» ao lado da
barra (hoje é o seletor da barra de ferramentas).

Ajuste (28/11, 1h41 em Cuiabá, Rodrigo): a escala da compressão (σ3 e von Mises, também nos traços de σ3) voltou ao
amarelo → vermelho do All-Block, até o vermelho escuro no fim; a tração segue azul → vermelho do B5.
