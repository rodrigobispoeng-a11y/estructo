## 13/12/2026 — Seleção como no Modelador do TQS V26: laje pelo título, trecho de viga e comandos transparentes

Pedido do Eng. Rodrigo (13/12/2026), depois da rodada de observação no Modelador do TQS V26 (12/12/2026, roteiro
`ROTEIRO-SELECAO-MODELADOR-TQS-V26` na pasta do projeto). Muda a tela: aguarda o ok visual.

### O que mudou

- Laje só pelo título: o miolo da laje não brilha nem escolhe (`selecao._e_corpo_de_laje`); o título continua
  escolhendo, com o pontilhado de 11/11/2026. A caixa de seleção continua pegando lajes.
- Trecho de viga (vão): `estructo/modelo/trechos_viga.py` (sem Qt) acha o trecho do ponto e altera só ele
  (`alterar_trecho_viga`, pelo `comandos.alterar` de `secoes_trecho`, D-411/D-798: diferença e desfazer). Na planta,
  numa viga de dois ou mais trechos, o cursor na face (ou na seção escrita do vão, `data(11)`) brilha só o trecho; o
  clique escolhe a viga com o trecho realçado (`realce_trecho`, camada transitória, sem a seção dos pilares) e o
  painel «Trecho de viga» (largura, altura, DFS, excentricidade) altera só aquele vão. O título (ou o clique no grip
  dele) volta à viga inteira. Viga de um trecho: a face escolhe a viga, como antes.
- Comandos transparentes na planta (como no TQS): F8 janela por 2 pontos (com a caixa elástica), Shift+F8 janela
  total, Ctrl+F8 janela anterior (até 20), Alt+F8 deslocamento por 2 pontos, F11 afastar 0,5×. Rodam no meio de um
  comando sem mexer nele (base, prévia, pontos); Esc cancela só o transparente. O ortogonal sai do F8 da planta e
  fica no F10 e no Shift+F10 (rótulos atualizados); o F11 fora da planta continua a área máxima.

### Conferência

- `tests/test_trechos_viga_selecao.py`: oráculo à mão (V1 (0;0)(3;0)(6;0)(6;4): (4,5;0,3) → trecho 1, (5,8;2) →
  trecho 2, nó (3;0) → trecho 0), alterar e desfazer, trecho igual à viga sai da lista, recusas.
- `tests/test_selecao_tqs_trecho_transparente.py`: clique real na face do 2º vão da V2 (brilho, realce, painel,
  altera só o trecho, desfaz; título volta à viga inteira); laje só pelo título; transparentes no meio do Medir.
- 710 testes de 66 arquivos da planta e da seleção passam (3 testes antigos ajustados ao pedido: miolo da laje e F8).

### Medidas (notebook, fora da tela, exemplo 3D)

Clique no trecho 33 ms; brilho por movimento: mediana 7 ms, máximo 11 ms.

### Pendências

- Ok visual do Eng. Rodrigo (capturas Estructo × TQS).
- Estilo do retângulo do título (verde tracejado × branco contínuo do V26): pergunta em aberto.

### Correção do Eng. Rodrigo (13/12/2026): o clique no vão pegava mais de um vão

O «trecho» era o pedaço entre dois vértices da poligonal; uma viga reta por quatro pilares tem um trecho só, e o
clique pegava os três vãos. Agora o vão é o pedaço entre apoios (`trechos_viga.vaos_da_viga`: os vértices e o meio de
cada pilar do meio que o eixo atravessa; o pilar da ponta não divide). `alterar_vao_viga` põe vértices alinhados nas
pontas do vão quando faltam (a geometria não muda; o trecho dividido passa a seção às duas partes) e grava a seção no
trecho que fica sendo o vão, numa diferença só. O painel virou «Vão de viga». Apoio em outra viga ainda não divide o
vão (hipótese: o vão fica maior, nada fora dele muda). O brilho guarda o vão em `brilho_trecho` e o `brilho_id`
continua o da viga (o Enter do acelerador escolhe a viga).

Oráculo: V2 do exemplo, reta de (0; 5) a (14; 5) pelos pilares P5, P6 (4,5), P7 (9,5) e P8 → vãos [0; 4,5], [4,5; 9,5],
[9,5; 14]; alterar o 2º grava vértices em 4,5 e 9,5 e só o trecho 1; desfazer volta aos 2 pontos. 784 testes de 71
arquivos da planta e da seleção passam. Medidas: clique no vão 33 ms; brilho mediana 4 ms, máximo 7 ms.
