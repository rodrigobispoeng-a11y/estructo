## 28/11/2026 — Q.8b4 Tela de edição da treliça

**O que mudou**
- Visualizador do bloco: aba «Edição da treliça» com ação (desligar, ligar, acrescentar), tipo, extremos De/Para
  (pilares, estacas e nós da combinação, também digitáveis), lista numerada das edições, «Desligar a barra escolhida»,
  «Remover a edição» (a escolhida; sem escolha, a última) e «Voltar à treliça automática». A barra escolhida na aba
  Bielas e tirantes preenche os extremos e o tipo. Treliça que não fecha não derruba a tela: a edição fica na lista e o
  motivo vai aos avisos.
- Comando de domínio novo `remover_edicao_trelica(edificio, bloco_id, indice)`; desfazer põe a edição no mesmo lugar.
- Janela do bloco do modelo: a edição vai pelos comandos de domínio (`editar_trelica_bloco`, `remover_edicao_trelica`,
  `limpar_edicao_trelica`) no desfazer da janela principal. A tela mostra o pilar pelo nome (P1) e o modelo guarda o
  id interno: `edicao_trelica.traduzir` faz a ida e a volta (antes, uma edição gravada com o id do pilar não achava o
  nó na janela, que renomeia os pilares).
- Testes: `tests/test_blocos_edicao_trelica_tela.py` (14). O equilíbrio da treliça editada continua com o oráculo do
  Q.5e (tirantes diagonais à mão); aqui, as seis operações dadas pela tela, simetria das diagonais, mecanismo ao tirar
  uma diagonal, tradução dos nomes e desfazer.
- Captura: docs/capturas/Q.8b4-edicao-trelica.png.

**Pendências**
- Desfazer feito na janela principal não recalcula o visualizador aberto (Calcular de novo pega a lista do modelo).
- Rótulos do 3D do visualizador ainda em kN fixo (a planta já está em tf); fica para o item de tokens e unidades do Q.8b.
- Restante do Q.8b: cortes 2D, triedro e tipo dos nós no 3D, seleção de barra no 3D com o «Por quê?», cotas e
  envoltória na planta.
