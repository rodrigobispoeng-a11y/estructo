## 29/11/2026 — T.4f2 Degrau do topo no detalhe da viga (D-798)

Pedido (coordenador, 29/11/2026): desenhar o degrau do topo da viga com desnível por trecho (#826) na elevação e no
corte e interromper as barras de cima nele como o TQS (V209 do Guilherme-Anna, 00040209.DWG); se der, mandar o DFS por
trecho na ida ao TQS.

O TQS na V209 (lido do DWG nativo): N1 2 ø10 do balanço 19/30 rebaixado 20 cm passa reto pelo P18 (194 cm, dobra 16 na
ponta); N2 2 ø10 do vão começa 2 cm dentro da face esquerda do P18 com perna de 39 para baixo; o degrau fica na face do
pilar do lado do balanço; sem linha entre o balanço e o pilar dentro da altura do balanço.

O que mudou:
- `vigas/entrada.py`: `VigaEntrada.desniveis`, `desnivel(s)` e `degraus`; `montar_entrada(desniveis=, dfs=)` leva o
  degrau num apoio para a face do pilar do lado do trecho alterado (a regra da seção, D-411); sai o aviso do #826.
- `vigas/armacao.py`: `degraus_do_topo` interrompe a barra de cima que passa o degrau: lado baixo reto ℓb além dele
  (9.4.2.4, aderência da posição no trecho alto); lado alto do cobrimento da face, perna de ℓb,nec com gancho
  (9.4.2.5, As,calc = As,ef), mínimo 9.4.2.3, máximo h − 2c − 2φt com aviso; porta-estribos com a perna mínima; pedaços
  baixos iguais juntados. Corte no trecho alto: barra rebaixada Δ abaixo, num arranjo próprio.
- `aplicacoes/viga_desenho.py`: `yt(s)`, `yt_min`, `_topo`, `degraus`; topo de cada trecho, face do degrau, nada dentro
  da peça; barra de cima sob o topo mais baixo da extensão dela (vale para a armadura importada do TQS); estribos no
  gabarito até o topo do trecho; sem cota de ponta na barra que começa no degrau; seção do trecho («19/50») não cai
  sobre a cota da ponta solta.
- `tqs/ida.py` e `tools/tqs_ponte/montar_no_tqs.py`: «trechos» (b, h, DFS por segmento, cm) na ida; a ponte ainda
  lança com a seção da viga e avisa cada trecho a alterar à mão (a API do trecho precisa ser conferida no TQS).

Testes: `tests/test_d798_degrau_detalhe.py` (5, oráculo à mão no cabeçalho: ℓb 38 cm boa aderência; perna 38 cm
= 0,7·53,81; φ16 limitada a 44 cm com aviso; corte y = 26,5 e 46,5 cm; elevação). `test_d798_desnivel_por_trecho.py`:
os 2 testes do aviso viraram os do degrau na entrada e dos trechos na ida (o comportamento pedido mudou).

Resultado na V209: com a armadura do TQS, o desenho do Estructo fica como o do TQS (N1 baixo passando o P18, N2 com a
perna no degrau). O Guilherme-Anna tem edições manuais (Eng. Rodrigo, 29/11): a V209 serve de forma, não de medida.

Ajuste do mesmo dia (Eng. Rodrigo, 29/11/2026 17h54 Cuiabá: «detalhamentos mais enxutos... sem consumo de aço acima do
necessário»): ℓb,nec com o As,calc/As,ef real (As exigida na seção do apoio do degrau, com o ΔAsl de torção, sobre a
das barras principais que passam o degrau), em vez de 1. V209 armada pelo Estructo: 4 N1 ø16 do balanço de C=227 para
C=185 (19 cm além do degrau, o mínimo 0,3ℓb governa); pernas dos N2/N3 de 43 cm com aviso para 26 cm, sem aviso. Capturas em `estructo/d798/` da pasta do projeto.

Pendências: ponte com seção/DFS por trecho pela API do TQS (rodada no notebook); degrau no fundo (desnível com a mesma
altura) só desenhado, as barras de baixo não são interrompidas.

### Ajuste (29/11, 23h20 UTC): barra do lado baixo sem a redução As,calc/As,ef

O EST-ENC-DEGRAU rodou no TQS V26 (V1 com balanço rebaixado, V2 com vão rebaixado). A forma bate com a do Estructo
(a barra do lado baixo passa reta pelo pilar; a do lado alto começa no degrau com perna para baixo), mas a barra do lado
baixo passa 87,5 cm (V1, Ø16) e 75,5 cm (V2, Ø20) além do degrau, e o Estructo dava 37 e 49 cm por reduzir o ℓb,nec pela
As do apoio. No degrau a barra baixa trabalha com a tensão toda, com o braço do trecho baixo, e a do trecho alto só fica
efetiva depois da ancoragem dela: o lado baixo passa a usar ℓb,nec com As,calc/As,ef = 1 (HIPÓTESE CONSERVADORA, D-798;
cartão ao Eng. Rodrigo com a opção recomendada). A perna do lado alto mantém a razão real. V1/V2 do teste: 54 cm além do
degrau; V209: N1 C=185 → 227.

Pendência à parte: com seção por trecho (D-411), a cobertura do diagrama usa a menor altura na viga toda, o que dá aviso
falso de «armadura superior insuficiente» em apoio de trecho alto (P2 da V1 do EST-ENC-DEGRAU).
