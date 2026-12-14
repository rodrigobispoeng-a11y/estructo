## 14/12/2026 — IU.F91: pintura depois do comando só onde mudou

Pedido do Eng. Rodrigo (14/12/2026): «trabalhe nesses cortes de tempos até atingirmos as metas de desempenho
avançada» (comandos ≤ 50 ms, plano diretor de 12/12). Sem a placa de vídeo (Rodrigo, 14/12: desligada de propósito).

Achado: depois de mover um pilar no TÉRREO da OBRA-7, a pintura repassava ~700 textos e ~400 figuras (~75 ms). A
região suja vinha dos 28 X dos vazios, que o redesenho por partes tirava e punha de novo a cada comando (ficavam no
«resto», refeito sempre); os X são grandes e cobrem a planta quase toda.

O que mudou:
- `_desenhar_vazios`: no redesenho por partes os X ficam fora do «resto» e são mantidos quando a lista inteira de
  diagonais sai igual (todos ou nenhum). X mudado: tira os antigos e põe os novos antes da primeira cota mantida. A
  figura refeita entra antes do primeiro X mantido, e a ordem de empilhamento fica figuras → X → cotas, como na
  planta inteira. A cena guardada do pavimento (M2b) conta os X nos itens dela.
- `TextoCad`: medidas, traços e caneta guardados no item até `setText`/`setFont` (só o Python os chama); a caneta pela
  cor, pela espessura de papel e pela altura das letras.
- `_ItemFigura`: a caixa guardada (o Qt a pede a cada item em cada pintura); `setPath` a refaz.

Medida (OBRA-7, nuvem, xvfb, 12 repetições, `privado/DESEMPENHO/pt1/ui4b.py`, P50 total até o quadro):

| Pavimento | Comando | antes | IU.F91 |
|---|---|---|---|
| TÉRREO | mover pilar | 228 ms (pintura 74) | 185 ms (pintura 59) |
| TÉRREO | mover viga | 308 | 236 |
| TÉRREO | grip | 306 | 262 |
| TÉRREO | apagar viga | 321 | 230 |
| LAZER | mover pilar | 320 | 276 |
| LAZER | mover viga | 387 | 293 |

O resto da pintura é o que o comando mexeu de fato (eixos de locação do pilar, que cruzam a planta, grips, a viga e as
cotas refeitas). O comando em si (115–230 ms) é a próxima fatia.

Oráculo: a planta desenhada inteira numa vista nova (o retrato do MS.2, item a item na ordem de empilhamento).
Testes: `tests/test_vazios_mantidos_iu_f91.py` (edifício-modelo com lajes apagadas para abrir vazios; os mesmos
itens dos X ficam) e `tests/test_pintura_guardada_iu_f91.py` (texto e figura trocados pintam igual a um item novo,
pixel a pixel). Obras: 124 comandos (mover pilar e viga, apagar laje, desfazer, refazer) nos 3 maiores pavimentos de
OBRA-7, OBRA-2 e OBRA-3, 0 diferenças (`privado/DESEMPENHO/pt1/valida_f91.py`).
