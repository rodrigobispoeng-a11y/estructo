## 14/12/2026 — IU.F88: pré-seleção como o TQS

Pedido do Eng. Rodrigo (14/12/2026 03h01 e 03h12–03h15 UTC, capturas do Modelador do TQS): a pré-seleção «não está
funcionando sempre»; no TQS, o pilar mostra um quadrado branco, o título uma caixa tracejada, e o clique nesse momento
escolhe o elemento.

Causa: `elemento_em` escolhia o item de cima no pixel; cotas, eixos de locação e cargas desenhados por cima do pilar
ganhavam, e o pilar não brilhava (só elementos estruturais brilham) nem se escolhia. No edifício-modelo, 26 de 39
alvos (centros de pilar e títulos) do pavimento mais cheio falhavam; depois da correção, 0 (e 1 de 200 na OBRA-7
TÉRREO, pilar sob viga).

O que mudou:
- `selecao.elemento_em` e `cursor._titulo_no_pixel`: com o cursor dentro de um elemento estrutural (pilar, viga, laje
  pelo título, abertura, furo de viga), ele vence o desenho por cima; fora deles, o desenho se escolhe como antes.
- Quadrado do pilar branco e quase cheio (petróleo no fundo claro), com lado mínimo de 6 px (no zoom do edifício
  inteiro o quadrado de 3–7 px com o ciano translúcido não aparecia); substitui o ciano de 11/11/2026.
- Caixa do título tracejada (10/6 px) e cheia, como no TQS.

Testes: `tests/test_preselecao_iu_f88.py` (falha antes, passa depois); testes de 11/11 e J.15 ajustados à cor e ao
lado mínimo. Pendente: brilho perto da ponta da viga, junto com a thread da articulação em trecho.

Ajustes do mesmo dia (Rodrigo, 03h46 UTC):
- «a caixa pontilhada deve enquadrar só o título (sem a dimensão)»: a caixa pega só o texto do título (P1, V1, L1),
  justa às letras Romans (`TextoCad.caixa_das_letras`), sem a seção, o h nem o desnível; o vão entre as letras também
  mostra a caixa.
- «o mover pilar e viga não deve ter a linha elástica presa à origem»: no Mover, sem a linha elástica (a cópia no
  cursor já mostra o deslocamento). O ponto base do Mover sai do pixel do mouse (depois de um zoom com o mouse
  parado, o ponto guardado era do quadro anterior e a cópia nascia longe do cursor).
