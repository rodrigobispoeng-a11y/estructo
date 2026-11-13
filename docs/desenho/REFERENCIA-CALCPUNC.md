# Referência do CalcPunc para a aplicação de punção (P.6d)

**Situação: AGUARDA VALIDAÇÃO** do escopo e das convenções (`docs/duvidas/D-159.md`), antes do código (CLAUDE.md:
tolerância aprovada antes; P.6: dados sintéticos, DXF do app como referência).

Fonte lida: repositório `calcpunc` (somente leitura): `detalhamento.py` (posições e desenho, 3 703 linhas),
`exportar_dxf.py` (181 linhas), `PLANEJAMENTO.md` do app (seções 5 e 6, decisões D21 a D28, D38, D55). Exemplo gerado
para esta análise: o pilar P1 50/20 interno do app (laje h = 18, d = 15, c = 2,5, Ø8, so = 7, sr = 11), com os
critérios NBR (estribos fechados) e alternativo (pente). O `acesso_estructocalc.py` e os dados do TQS em
`tests/dados_tqs` do app não entram no Estructo.

## 1. O que a prancha do CalcPunc tem

Um desenho por pilar (ou vários lado a lado), em cm (`$INSUNITS = 5`), escala 1:25 (1:20 e 1:50), textos de 2 mm no
papel, cotas DIMENSION, camadas próprias:

| Vista | Conteúdo |
|---|---|
| Planta do pilar | pilar hachurado (`PUNC-PILAR`), porta-estribos em linha cheia (`PUNC-PORTA-ESTRIBO`), estribos ou pentes (`PUNC-ARMADURA`, estribos tracejados), cadeia de cotas so, sr, sr… (`PUNC-COTAS`), bordas livres e furos, contornos C, C′ e C″ opcionais (tracejado) |
| Chamadas e croquis | «4x3 N2 Ø8 C/11 C=74», «2x2 N4 Ø8 C=128 (porta-estribo)», croqui do estribo com largura e altura |
| Tabela de aço e resumo | «PILAR P1 - ARMADURA DE PUNÇÃO», resumo «Peso Total 50A =» |
| Título e notas | «ARMADURA DE PUNÇÃO – P1», «ESCALA 1:25», notas (medidas, materiais, c e d, contato com a armadura longitudinal, item da norma) |

## 2. Posições do exemplo

| Estilo | Chamadas |
|---|---|
| Estribos fechados (padrão, D26/D28) | 14 N1 Ø8 C/11 C=76; 4x3 N2 Ø8 C/11 C=74; 4x2 N3 Ø8 C=98 (porta-estribo); 2x2 N4 Ø8 C=128 (porta-estribo); 8x2 N5 Ø8 C=27 (porta-estribo) |
| Pente (D22) | 10 N1 Ø8 C=52 |
| Studs | um trilho por alinhamento do pente; formato da chamada «24 T1 · 4 conectores Ø10 h=13» (comentário do código do app) |

Regras do app (PLANEJAMENTO do CalcPunc, seção 5):
- medidas **externas**, cada uma arredondada para cima em cm; pente C = 2·ponta + m·perna + (m − 1)·horizontal; estribo
  C = 2·(largura + altura) + 2·gancho (135°, ponta máx(5Ø; 5 cm)). É a convenção `simples` do P.6a, a da sapata;
- alinhamentos radiais (pente e studs, D21): extremidades de cada face, leques nos cantos com arco ≤ 2d na última
  linha, espaçamento uniforme em C′; aumenta até atender as barras por contorno do cálculo;
- estribos fechados em faixas em cruz com porta-estribos em par (D26) e faixa a 45° nos cantos voltados para a laje
  (D28); estribo rente à face vizinha do pilar;
- borda livre e aberturas (D23): recuo c + Ø/2; pernas dentro de abertura retiradas, com aviso;
- pilar retangular, circular (só pente ou studs) e em L (D38); viga numa direção só (D55).

## 3. O ponto principal: o detalhamento já é separável do cálculo

Diferente do MuroCalc (D-158), o CalcPunc tem a entrada do detalhamento isolada: `DadosDetalhe` (pilar, bordas livres,
tipo, Ø, barras por contorno n, linhas, so, sr, se, d, h, c, furos, critérios). O resultado do cálculo só preenche
esses campos (`dados_do_resultado`). O cálculo de punção (`calculo.py`, 922 linhas, τSd, τRd1, τRd2, τRd3, contornos)
precisa dos esforços do pilar, que o Estructo ainda não tem validados (G04T).

Duas formas de fazer a aplicação:

- **A. Por arranjo, como a sapata (recomendada).** O formulário recebe o pilar e a laje (do modelo ou digitados) e o
  arranjo (tipo e estilo, Ø, barras por contorno, linhas, so, sr), e o Estructo gera as posições e o desenho com as
  regras do CalcPunc trazidas para `estructo/aplicacoes/puncao.py`. Sem cálculo: nenhuma verificação na tela, só os
  avisos geométricos do app (2d na última linha, pernas retiradas). A verificação entra com os esforços validados.
- **B. Trazer também o cálculo.** O `calculo.py` com os testes e os memoriais de referência do app, ligado aos
  esforços do pórtico quando houver. É cálculo novo no Estructo (gate próprio), não um item do editor.

## 4. Proposta de convenções (para aceite)

1. Números iguais aos do CalcPunc: as mesmas posições, quantidades, medidas externas e chamadas; o formato da família
   (D-149) para textos, tabela e resumo; fonte Romans (D-157).
2. Escopo do primeiro corte: pilar retangular e circular, interno, de borda e de canto, os três estilos (fechado,
   pente, studs), furos. Fora, para depois: pilar em L (D38 do app), contornos C/C′/C″ (dependem do cálculo), viga
   numa direção só (D55).
3. Croqui do estribo e do pente: como o app, de cantos vivos pelas medidas externas (já é o `contorno_externo` do
   formato da família).
4. Tolerâncias da comparação: as da seção 10 de REFERENCIA-SAPATACALC (D-149), com o `comparar_dxf` e o mapa de
   camadas do CalcPunc (`PUNC-*`).

## 5. Sub-itens propostos

- P.6d1 Punção: dados, arranjo e posições pelas regras do CalcPunc (oráculos: «10 N1 ø 8 C=52» e «24 N1 ø 8 C=102»
  dos memoriais de referência do app, e o P1 fechado acima, conferido à mão).
- P.6d2 Documento: planta com pilar, porta-estribos, estribos/pentes/studs, cotas, chamadas, croquis, tabela, resumo e
  notas.
- P.6d3 Janela da punção e entrada no ribbon (Armaduras › Editor › Punção), aberta pelo pilar do modelo.
- P.6d4 [validação] Caso comparativo com o DXF do CalcPunc nas tolerâncias aceitas.
