# Referência do MuroCalc para a aplicação de muro (P.6c)

**Situação: VALIDADO** em 13/11/2026 (`docs/duvidas/D-158.md`): opção A, por arranjo, com o muro como elemento do
modelador (lançado como uma viga, seção configurável, 3D e anotações); sub-itens no ROADMAP P.6c1 a P.6c6.

Fonte lida: repositório `murocalc` (somente leitura), `murocalc/detalhamento.py` (posições, 2 048 linhas),
`murocalc/dxf.py` (prancha, 2 368 linhas), `docs/DUVIDAS.md` do app (D-41, D-42, D-57). Exemplo gerado para esta
análise: muro em L do exemplo `lint` do app (Domingues, 1997, item 4.1), `dxf_secao(projeto, 0)`.

## 1. O que a prancha do MuroCalc tem

Uma folha A1 por trecho, em cm (`$INSUNITS = 5`), escala 1:30 por padrão (1:25 a 1:100 automática), Romans, camadas
por assunto, cotas DIMENSION:

| Vista | Conteúdo |
|---|---|
| Seção transversal (1:25 no exemplo) | concreto, barras em perfil (eixo com o raio de dobra), pontos das barras corridas, rótulos em leque «80 N1 Ø16 C/12,5 C=433», cotas da base e da altura, níveis |
| Fichas de dobramento | um croqui por posição com os trechos e a chamada |
| Seção de forma (1:50) e vista frontal | contorno com cotas; elevação «CORTINA / BASE CORRIDA» |
| Planta e cortes A-A, B-B | só no trecho com planta (quebras, marca de corte, comprimento) e nas estacas |
| Detalhe da drenagem | detalhe típico (brita, manta, tubo, barbacã), só com drenagem |
| Tabela de aço, resumo, quadro de concreto | canto superior direito; resumo com «Peso Total 50A =» |
| Moldura e carimbo A1 | não entra (o Estructo tem a prancha própria, P.7) |

## 2. Posições do muro em L (exemplo `lint`, um trecho de 10 m, pontas livres)

| N | Papel | Chamada |
|---|---|---|
| N1 | vertical da face do aterro (longa) | 80 N1 Ø16 C/12,5 C=433 |
| N2 | arranque da face do aterro | 80 N2 Ø16 C/12,5 C=211 |
| N3 | vertical da face livre | 50 N3 Ø8 C/20 C=433 |
| N4 | arranque da face livre | 50 N4 Ø8 C/20 C=110 |
| N5 | base, face inferior | 67 N5 Ø16 C/15 C=305 |
| N6 | base, face superior | 100 N6 Ø12,5 C/10 C=295 |
| N7 | dente | 66 N7 Ø10 C/15 C=161 |
| N8 | distribuição (fuste e base, corridas) | Ø8 C/15 C=994 em cinco grupos de linhas |

Regras (D-41 do app):
- comprimento pelo **eixo** (retos + arcos r·θ, r = D/2 + Ø/2), cada trecho arredondado para cima em cm. É
  diferente do SapataCalc (soma dos trechos externos, convenção `simples` do P.6a);
- quantidade n = ⌊(L − e0 − e1)/s⌋ + 1, com e = c + Ø/2 na ponta e s/2 no canto;
- corte das verticais do aterro (longa/curta) pela envoltória de momentos (item 4.7 do app); arranques com
  ancoragem/traspasse pela NBR 6118 (o Estructo já tem `estructo/concreto/ancoragem.py`);
- distribuição em linhas corridas de barras de 12 m com traspasse ℓ0t;
- variantes: fuste trapezoidal (a barra segue a face inclinada), principal por fora (item 8.77), dente, L-EXT
  (divisa), estacas sob o muro (feixes em U, D-57), contrafortes, cantos em meia-esquadria.

## 3. O ponto principal: as posições dependem do dimensionamento

No MuroCalc as posições saem do resultado do cálculo (Ø e s de cada face, alturas de corte, razões As,calc/As,ef dos
ganchos). O fecho de dependências de `detalhamento.py` é praticamente o app inteiro: empuxo, estabilidade,
esforços, dimensionamento, estacas, contrafortes, fases (≈ 14 mil linhas). O Estructo não dimensiona muro.

Duas formas de fazer a aplicação:

- **A. Por arranjo, como a sapata (recomendada).** O formulário recebe a geometria e o arranjo (Ø e s de cada face,
  altura de corte das verticais do aterro, emenda), e o Estructo calcula as posições com as regras do MuroCalc
  para o muro em L simples (pontas livres, sem estacas nem contrafortes), com a ancoragem do
  `estructo/concreto/ancoragem.py`. Sem esforços, a razão As,calc/As,ef é 1 (o lado conservador, como o app faz sem
  dimensionamento). A verificação entra quando houver esforços validados (G04T/G10A), como diz o P.6.
- **B. Trazer o motor do MuroCalc.** Empuxo, estabilidade, dimensionamento e detalhamento, com os testes e os
  oráculos do app. É uma frente própria (cálculo novo no Estructo, com gate), não um item do editor.

## 4. Proposta de convenções (para aceite)

1. Números iguais aos do MuroCalc: mesmas posições, quantidades, trechos, C (pelo eixo, como o app) e espaçamentos;
   o formato da família (D-149) para textos, tabela e resumo; croqui de cantos vivos como no P.6a? **Não**: no muro
   o app desenha a barra pelo eixo com o raio de dobra, e o croqui segue o app.
2. Escopo do primeiro corte: muro em L (L-INT e L-EXT), fuste reto ou trapezoidal, dente opcional, trecho isolado
   com pontas livres. Fora, para depois: cantos, estacas, contrafortes, cortina, drenagem, planta e cortes.
3. Vistas: seção transversal com barras e pontos, rótulos, cotas e níveis; fichas; tabela e resumo. A seção de
   forma e a vista frontal entram no mesmo item da janela.
4. Tolerâncias da comparação: as da seção 10 de REFERENCIA-SAPATACALC (aprovadas na D-149), com a ferramenta
   `comparar_dxf` e o mapa de camadas do MuroCalc.

## 5. Sub-itens propostos

- P.6c1 Muro em L: dados, arranjo e posições pelas regras do MuroCalc (oráculo: o exemplo `lint` do app, à mão).
- P.6c2 Documento: seção transversal (barras, pontos, rótulos em leque, cotas, níveis), fichas, tabela e resumo.
- P.6c3 Janela do muro e entrada no ribbon (Armaduras › Editor › Muro).
- P.6c4 [validação] Caso comparativo com o DXF do MuroCalc nas tolerâncias aceitas.
