## 04/12/2026 — CD.1 Chamada de detalhe ampliado na folha

- Pedido do Eng. Rodrigo (04/12/2026, 18h58–20h Cuiabá): no editor da folha, um retângulo numa região do desenho cria
  a chamada; a região fica indicada no original e o detalhe ampliado (o dobro da escala, configurável) entra na mesma
  folha, móvel, vinculado ao original (mudou a planta, muda o detalhe); dentro do editor do ampliado entram títulos,
  linhas de chamada, notas, cotas e hachuras. O mesmo desenho continua sem poder entrar duas vezes na folha.
- Domínio (`estructo/desenho/chamada_detalhe.py`): documento `ampliado_formas`/`ampliado_armaduras` com a origem, a
  região (m) e a letra; o desenho do original entra recortado (XCLIP) na hora de desenhar, nunca copiado; textos do
  original com a altura impressa (D-1100). Escala = maior escala usual ≤ escala do original ÷ `ampliacao_chamada`
  (critérios de pranchas, padrão 2). Lugar livre mais perto da região; sem lugar, fora da folha à direita, em
  conflito, com aviso.
- Padrão do escritório (imagens do Eng. Rodrigo): no original, retângulo da região, linha de chamada com seta e
  hexágono dividido (letra em cima, número da folha do detalhe embaixo), posto onde não cruza o desenho; no ampliado,
  círculo dividido (letra/folha), «DET. A - [DESCRIÇÃO]» sobre a linha e «1:N» abaixo. Número da folha vivo (segue a
  ordem da lista de emissão). Descrição pedida ao criar e editável pelo menu da vista («Editar descrição do
  detalhe…»); trocar a escala refaz título e escala e guarda as anotações do usuário.
- Editor do ampliado: o original recortado aparece ao fundo (esmaecido, sem seleção), com snap nas linhas dele.
- Testes: `tests/test_chamada_detalhe_04_12.py` (oráculos à mão: escala, região, posição do título, marca, hexágono
  desviando, número da folha) e `tests/test_chamada_detalhe_tela_04_12.py` (botão, dois cliques, menu, Esc, descrição).
- Pendências: CD.2 tag inteligente (reconhece pilar, viga, laje ou ferro clicado e insere a descrição, como a tag do
  Detalhe BIM); D-1100 a confirmar no ok visual.
- 2ª rodada (04/12/2026 19h37–19h38 Cuiabá, marcações do Eng. Rodrigo): o limite do ampliado virou linha de
  interrupção cinza médio (ACI 8, camada INTERRUPCAO, NBR 8403 ruptura longa) com zigue-zague no meio de cada grupo
  de linhas do original que atravessa o lado; o retângulo da região na planta saiu tracejado, com o tipo de linha no
  critério `linha_regiao_chamada` (Contínua, Tracejada, Traço-ponto; padrão Tracejada). O padrão do tracejado é de
  papel e leva em conta o $LTSCALE 500 da planta da tela.
- 3ª rodada (04/12/2026 20h10 Cuiabá): o recorte do original segue a linha de interrupção (XCLIP com o
  zigue-zague); no ampliado, os textos de um mesmo rótulo (título e dimensão) se aproximam na razão das escalas, em
  volta do título, e saem com o arranjo da planta; no modelador, o deslocamento da dimensão levada pelo grip fica
  gravado em 1:50 e vale N/50 na vista 1:N (o texto e o afastamento crescem juntos).
