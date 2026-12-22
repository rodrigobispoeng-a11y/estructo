## 16/12/2026 — VE.11: 1ª troca para deslocamentos (D) no visualizador de esforços

Pedido do Eng. Rodrigo (16/12, 12h06 Cuiabá): «continue cortando tempos do visualizador até atingirmos metas que tornem
a manipulação e controles da vista quase instantâneos».

Medida da main (0c4c1d0) na OBRA-7, separando a CPU de cada gesto do quadro (na nuvem o OpenGL é por software): a
troca para a grandeza D era o gesto mais lento depois de abrir (2,2 s até o quadro na 06-LAZER, 1,0 s no pórtico).
Os deslocamentos dos casos em todas as estações (`deslocamentos_em_bloco`, VE.6) preparavam cada barra em cada caso
(seção, comprimento, cargas locais por `_local` em Python, as potências de cada estação) e cada «nível» de carga
uniforme percorria todas as estações de todas as barras, montando as tabelas da carga barra a barra em Python, duas
vezes (uma por direção).

O que mudou (`estructo/analitico/combinacoes.py`, `estructo/analitico/visualizador_esforcos.py`):
- `deslocamentos_em_vetores` (o `deslocamentos_em_bloco` continua, por cima dele): a parte de cada barra que não
  depende do caso (recusas por elo, trecho P1 e Iyz; seção, L, 6·L³, modificadores) guardada no índice do snapshot
  (`_preparo_da_barra`, `_barras_preparadas`), e x, x/L, (x/L)², (x/L)³ de cada barra (potências pelo `**` do Python,
  como antes) guardados pelas estações; as cargas locais de todas as barras numa conta só (`_locais_em_bloco`, a soma
  do `sum()` do Python); cada carga só nas estações da barra dela, com a função de Green de cada ponto de Gauss feita
  uma vez para as duas direções, na mesma ordem de contas.
- O avaliador recebe matrizes (sem uma tupla por estação) e as barras que o cálculo recusa vão pela interpolação dos
  nós em bloco (`_interpolados_em_bloco`, as mesmas contas; a mistura de tipos fica no caminho de antes).

Medida (nuvem; OBRA-7; CPU da cena D com um avaliador novo, `ve.cena`):

| | antes | depois |
|---|---|---|
| 06-LAZER (16,6 mil barras) | 1,75 s | 0,79 s |
| 04-TÉRREO | 0,77 s | 0,43 s |
| Pórtico | 0,68 s | 0,30 s |

Igualdade: `tools/bench/igual_diagramas.py` na OBRA-7 (360 casos, D incluído: pontos, células, valores, cores de cada
ator e os valores da cena), main × ramo: iguais. Testes `test_deslocamentos_em_bloco_iguais_a_um_a_um` (oráculo: o
cálculo estação a estação) e os da cena D passam sem mudança.

Roteiro: `tools/bench/medir_visualizador_esforcos.py` passa a dar a CPU de cada gesto («… CPU P50 ms», sem o quadro),
as coletas de lixo de cada janela e congela o projeto como o app.py (M11).

Pendente: a troca de combinação (VE.12); coletas parciais de 100–200 ms logo depois de abrir.
