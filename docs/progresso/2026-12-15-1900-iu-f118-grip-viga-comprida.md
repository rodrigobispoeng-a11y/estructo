## 15/12/2026 — IU.F118 Grip na ponta de viga comprida refaz só a vizinhança

Pedido: Eng. Rodrigo (15/12), cortar os tempos do modelador até as metas de desempenho avançadas (comandos ≤ 50 ms);
fila da seção B do HANDOFF: a 2ª etapa da planta no LAZER (viga comprida fazia a conta por partes desistir).

O que mudou (`estructo/planta.py`, conta das vigas da planta por partes, sem mudar o desenho):
- Viga que só teve os pontos mexidos (mesmo número de vértices, sem rampa nem articulações) marca como mudados só os
  pedaços do eixo que mudaram (`_trechos_mexidos`, `_pedacos_mexidos`): lado igual não entra; lado que cresceu ou
  encurtou na mesma reta entra só com o pedaço ganho ou perdido; os outros com a faixa varrida. Antes, a caixa da
  viga inteira (25–34 m) cruzava meia planta.
- Laje: as vigas só leem dela o item de `_fundos_das_lajes` (contorno, fundo, nervuras; `_leitura_da_laje`). Laje que
  mudou noutra coisa não mexe nas vigas; a que só mudou pontos do contorno mexe só perto dos lados mudados.
- Sem pilar mexido, a regra «mudou meia planta, conta inteira» conta só as vigas de perto (as que só encostam vão para a
  2ª passada, que já refaz só as que encostam numa figura mudada).
- 2ª passada: a vizinha que chega ao que mudou entra com a volta de vizinhas dela. Corrige uma diferença que já
  existia na main (OBRA-7 LAZER, V805 depois do vértice da V806: faces vistas 0,6 mm fora) e a que a regra acima
  expunha (V405 na troca da largura da V418).

- IU.F118b (correção no topo da pilha): o lado que muda de direção leva os lados vizinhos inteiros, porque a
  esquadria entre os trechos (`faixas_da_polilinha`) muda a faixa do vizinho inteiro (OBRA-7 TELHADO, V913 com a
  última ponta puxada de lado: faces vistas da V911 diferentes da conta inteira). Trecho sem comprimento: a viga inteira.

Medida (nuvem, sem tela, `tools/bench/vigas_da_roda.py` com ESTICAR=1, OBRA-7 LAZER, grip de 5 cm esticando as 12
vigas mais compridas, P50 de 5): vigas da planta 30,6 → 10,1 ms (V403 30,5 → 10,9; V413 30,7 → 18,4; V418 33,2 → 9,6).
Com o grip de +5 cm em x (o do roteiro antigo), as vigas que começam à esquerda encurtam e abrem a laje do lado: a
laje inteira muda e a conta inteira continua (certo).

Prova de igual: `tools/bench/igual_planta.py` (novo no repositório; comandos aleatórios com ESTRUCTO_CONFERIR_PLANTA=1,
agora também grip nas pontas) — OBRA-2 sementes 1–2, OBRA-3 sementes 1–3, OBRA-7 sementes 1–4: ~2.400 comandos, iguais
menos 2 da OBRA-7, as duas na V805, ao lado da V802 curva (semente 4, passo 54: a mesma diferença na main; semente 2,
passo 212: do mesmo tipo, depois do fim da rodada da main).

Testes: tests/test_vigas_por_partes_ponta_iu_f118.py (5: pedaços com oráculo de geometria, assinatura, e grip numa viga
atravessando 4 cópias do edifício-modelo = conta inteira, por partes; na main o mesmo grip roda a conta inteira) e os do
M3/MS.2/IU.F90–F105.

Pendências: a diferença rara da V805 (contorno da V802 curva muda com a V806 na outra ponta: a volta única de vizinhas
do IU.F99 não basta ali); o desenho da 2ª volta no LAZER (~55 ms) precisa de ok visual para ser fatiado.
