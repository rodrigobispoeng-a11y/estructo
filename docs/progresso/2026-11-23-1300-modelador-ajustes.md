## 23/11/2026 13h00 Cuiabá — Ajustes do modelador (thread «MODELADOR», PR #579)

Pedidos do Eng. Rodrigo em 23/11/2026, das 10h15 às 11h06 (Cuiabá). Aprovado para mesclar às 12h54.

### O que mudou
- **Corte na planta**: com o ortogonal ligado, a alça da ponta mantém o corte alinhado (o inclinado trava em 0°/90°); com o
  ortogonal desligado, a alça é livre. A seção rebatida é uma peça só, sem a linha no encontro laje-viga, com borda de
  1 px que segue o símbolo de interrupção e cinza médio (esquema `Corte.secao`: ACI 252 na tela, 254 na plotagem).
- **Parâmetros de visualização**: no modelo «Fôrmas», os desníveis hachurados e as cargas ficam ocultos; no modelo de
  vista, as cargas ficam ligadas, com o item «Cargas» nos parâmetros.
- **Pavimento acima e abaixo**: ícones novos, com três pisos, o de destino em destaque e uma seta verde.
- **Copiar planta**: coluna do pavimento de destino (padrão: o de cima).
- **Consistência da planta**: linha elástica do marcador do erro até o cursor (modelo do TQS); o Esc solta.
- **Reservatório**: a carga é escolhida primeiro, fica presa ao cursor e só entra inteira numa laje; senão, aparece o erro
  «a carga deve estar contida inteiramente na laje».
- **Parede sobre laje e carga em região**: concluem no Enter e no botão direito (antes nada acontecia).
- **Cargas**: todas se selecionam, arrastam, editam (dois cliques, inclusive no texto «CD») e apagam. As de dentro da
  laje e da viga ganham o ID derivado `<dono>#carga:<lista>:<i[,j]>` (`estructo/modelo/cargas_internas.py`). A planta
  redesenha quando muda a carga de uma laje ou viga.
- **Lista de emissão**: botão «Abrir folha». **Árvore**: «Fechar projeto» no botão direito do nó do projeto.
- **Editores de armadura**: o botão Armaduras abre o detalhe do elemento escolhido (sem detalhe, roda o Detalhar do tipo);
  a pasta Vigas, Lajes etc. abre o editor de armaduras, sem a aba «em construção».

### Testes
Testes dos itens, todos passando: test_cortes_edicao, test_parametros_formas_cargas_23_11,
test_consistencia_linha_elastica_23_11, test_reservatorio_na_laje_23_11, test_parede_regiao_enter_23_11,
test_cargas_editaveis_23_11, test_fechar_projeto_23_11, test_editor_pasta_23_11, test_emissao, test_navegador e os de
cargas. A suíte completa roda no CI (label `pronto`).

### Pendências
Nenhuma aberta. Capturas em /mnt/project-files/estructo/modelador-23-11/.
