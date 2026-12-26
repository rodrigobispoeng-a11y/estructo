## 01/12/2026 — Detalhe BIM: travar a vista, tags e cotas manuais, PDF vetorial e detalhes salvos no modelo

Pedidos do Eng. Rodrigo (01/12/2026): chamadas «só manual»; tags com a descrição do ferro ou texto livre; «imagine o
detalhe BIM como uma janela do 3D ... o usuário posiciona a vista e escala, configura transparências, cores, sombra e cor
do fundo; então ele "trava" a vista, e daí pode inserir cotas, tags, descrição, título e subtítulo»; «as cotas e textos
permanecem em tamanho fixo do tamanho configurado impresso»; «na prancha ele entra como detalhe típico em uma categoria
especial»; «o detalhe deve ficar em alta resolução quando plotado em PDF e não como uma imagem»; «por padrão, o detalhe
BIM fica em perspectiva ortogonal».

## O que mudou
- Painel «Detalhe BIM» no trilho de toda janela 3D (`estructo_ui/vista3d/editor_detalhe_bim.py`): escala, altura do
  texto (mm), fundo (branco liso por padrão), sombra, «Travar vista» (a câmera para; os botões de vista desligam),
  ferramentas Tag (peça → texto; nos ferros sugere «28 N2 ø5 c/12») e Cota (três cliques), Apagar, título, subtítulo,
  descrição e «Salvar no modelo». Na tela o texto já tem o tamanho impresso na escala escolhida.
- Ligar o Detalhe BIM põe a projeção ortogonal; desligar devolve a de antes.
- Prancha: tags, cotas, título, subtítulo e descrição saem como linhas e textos do documento (vetoriais no PDF, Romans,
  altura fixa em mm); só o 3D sombreado é imagem, capturada com 300 dpi ou mais no tamanho impresso (sem perda no PDF).
- Detalhe salvo no modelo: documento com o estado (câmera, escala, textos, tags e cotas) para reabrir; fora da montagem
  automática; aparece em Detalhes típicos › «Detalhes BIM (do modelo)» com a prévia, e entra na folha por cópia.
- `anotacoes3d.cota_manual` (cota de três cliques, com teste à mão).
- Os ferros em 3D perderam o código próprio de chamadas (agora é o painel comum).

## Testes
`test_anotacoes3d.py` (cota manual), `test_detalhe3d_folha.py` (anotações vetoriais, 300 dpi, salvar/copiar/biblioteca),
`test_janela_3d_unica.py` (ortogonal por padrão, painel: travar, tag, cota, salvar e reabrir),
`test_armaduras_3d_estilo_bim.py` (fundo branco, envio com 300 dpi).

## Pendências
- Ok visual do Eng. Rodrigo (capturas `docs/capturas/detalhe-bim-travado.png` e `detalhe-bim-pdf-vetorial.png`).
- Reabrir um detalhe salvo a partir da lista (hoje reabre pelo estado salvo, via `EditorDetalheBIM.restaurar`).
