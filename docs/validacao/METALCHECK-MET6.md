# Perfis metálicos × MetalCheck (MET.6)

Comparação das barras de aço do Estructo com o MetalCheck do TQS instalado no notebook, nas edições de 2008 e de 2024 da NBR 8800. Tolerância
de 2 % em tudo, aprovada pelo Eng. Rodrigo em 25/12/2026. Os valores do MetalCheck ficam fora do repositório; aqui só as diferenças.

**Como foi feito.** `tools/bench/metalcheck_met6.ps1` chama a biblioteca de cálculo do MetalCheck, a mesma que a janela dele usa, com casos nossos.
`tools/bench/metalcheck_met6.py` calcula os mesmos casos e compara. Barras de 2, 4 e 8 m à compressão; travamentos a 0,5, 3, 6 e 12 m com
Cb 1,0 e 1,3; três cargas de flexocompressão em 4 m. Os números não foram lidos na janela do programa.

## Placar: 458 de 549 valores dentro de 2 %

Os 458 quase todos com 0,0 %. Os 91 de fora têm as causas da próxima seção; nenhum pediu mudança no nosso cálculo.

| Seção (fy 345) | Tração | Compressão | Flexão em x | Cortante y e x | Flexão em y | N + Mx | N + Mx + My |
|---|---|---|---|---|---|---|---|
| W 200 × 46,1, HP 310 × 79,0 e CS 300 | 0,0 | 0,0 | 0,0 | 0,0 | até 0,7 | 0,0 | 0,1 |
| W 150 × 13,0 | 0,0 | 0,0 | 0,0 | 0,0 | +52 (causa 1) | 0,0 | −4 e −6 (1) |
| W 310 × 38,7, W 410 × 60,0, W 530 × 72,0 e W 610 × 101,0 | 0,0 | 0,0 | até 0,1 | 0,0 | −64 a +46 (1) | 0,0 | −9 a +92 (1) |
| VS 1000, alma esbelta | 0,0 | 0,0 | 0,0 embaixo; até +230 em cima (2) | 0,0 | −86 (1) | +2,9 (3) | +75 (1) |
| VS 500, mesa de 6,3 mm | 0,0 | 0,0 | −8,1 até 6 m; 0,0 em 12 m (4) | 0,0 | −83 (1, 4) | +2,8 e +3,7 (4) | +57 a +77 (1) |
| VSM 500, mesas diferentes (só 2024) | 0,0 | −10 a −31 (5) | até 1,6 com a mesa larga comprimida; até −22 com a estreita (6) | 0,0 | −77 (1) | +33 (5) | +65 e +81 (1, 5) |

Diferença positiva na resistência: o Estructo dá mais. Na interação (N + Mx, N + Mx + My) o número é o aproveitamento: positiva, o Estructo é
mais rigoroso.

O MetalCheck só calcula I e H. Para U e T ele devolve apenas a tração, então a D-3046 (T com a mesa comprimida) não pôde ser conferida. Tubos,
cantoneiras e dupla cantoneira ele não tem. Com tração e momento ele não faz a interação, que a norma pede em 5.5.1.2.

## Causas das diferenças (D-3047)

1. **Flexão no eixo fraco.** O MetalCheck aplica ao I a flambagem local da alma, que a norma reserva ao U (D.2.8-c), e prolonga a reta da transição
   além de λr. A resistência chega a ficar negativa. No W 310 × 38,7 ela passa de Mpl, e somar My **reduz** o aproveitamento dele, de 0,70 para 0,63.
2. **Alma esbelta.** Numa seção com as duas mesas iguais, ele dá resistências diferentes conforme o sinal do momento. Com um sinal coincide com
   a nossa (0,0 %); com o outro usa um raio de giração menor, sem motivo na norma.
3. **Interação com alma esbelta.** Ele usa o momento resistente da alma comum, e não o do Anexo E.
4. **Mesa esbelta.** Acima de λr a norma manda usar Mcr elástico. Ele continua na reta da transição e dá 8,8 % a mais, contra a segurança.
5. **Mesas diferentes, compressão.** Ele toma y0 = 0. O centro de cisalhamento está a 126 mm do centroide, e a flexo-torção (5.3.5.2-b) governa. O
   resultado dele é até 46 % maior, contra a segurança.
6. **Mesas diferentes, mesa estreita comprimida.** O λr dele não corresponde ao Mcr dele: em 3 m, Mcr é maior que Mr e ainda assim ele trata a barra
   como elástica. No nosso, o Mcr em λr vale Mr (diferença de 0,2 %). Ele também dá Zx 1,7 % maior; a conta à mão dá o nosso.

## Raio de concordância

O MetalCheck monta a seção só com as chapas. A tabela acima usa a mesma geometria. No programa usamos as propriedades do catálogo, com o raio,
e por isso os laminados resistem um pouco mais (edição de 2024):

| | Tração | Compressão | Flexão em x | Flexão em y |
|---|---|---|---|---|
| W 200 a W 610 | +1,4 a +1,7 % | até +4,2 % | +1,6 a +4,1 % | até +0,1 % |
| HP 310 × 79,0 | +2,3 % | até +2,2 % | +2,5 a +6,1 % | +0,3 % |
| W 150 × 13,0 | +5,4 % | até +2,4 % | +6,3 a +21,3 % | +1,5 % |

O ganho maior é o do W 150 × 13,0 com 12 m sem travamento, onde a torção manda e o raio pesa mais.
