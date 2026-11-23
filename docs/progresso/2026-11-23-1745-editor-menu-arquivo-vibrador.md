## 23/11/2026 — Editor de armaduras: menu Arquivo, vibrador nas vigas, ortogonal e snaps (17h45 UTC)

Pedidos do Eng. Rodrigo (23/11/2026).

## Menu Arquivo do editor
- Novo: pergunta se salva o desenho aberto (Sim/Não/Cancelar), pede formato (Viga, Pilar, Laje, Contenção, Fundação),
  nome e escala e abre um desenho limpo em rascunho (fora do projeto). O formato é o tipo do documento e define o
  conjunto de ferramentas e os níveis de partida (os do detalhe gerado).
- Abrir: lista dos desenhos do edifício por pasta e pavimento. Fechar: pergunta se salva.
- Salvar: grava e continua; o rascunho pede nome, pasta e pavimento (pasta do edifício fica sem pavimento) e entra no
  projeto pelo comando `criar` (desfazer). Salvar como: cópia com outro id, o original fica.
- Exportar em DXF (o mesmo do editor de detalhe) e em PDF (`saida_folha.exportar_pdf_documento`: o DXF da vista na
  escala do documento, página do tamanho do desenho + 10 mm de margem).
- Campo novo `DocumentoDesenho.pasta` (vazio = pasta do tipo).
- Testes: `tests/test_arquivo_editor.py`, `tests/test_menu_arquivo_editor.py`. Captura: `docs/capturas/editor-menu-arquivo.png`.

## Vibrador (D-522)
- Arranjo da seção com abertura livre para a agulha; decisão: 45 mm, só na face de cima, nos critérios
  (`vigas_diametro_vibrador`, `vigas_vibrador_todas_as_faces`). Testes: `tests/test_arranjo_vibrador.py`.

## Pendências
- Rascunho de viga/pilar sem elemento do modelo: as ferramentas do grupo do elemento (furo, alojamento...) pedem o
  elemento ligado e avisam.
- Flecha e fissuração fora do processamento usam o padrão do vibrador (ver D-522).

## Ortogonal e snaps (17h40 UTC)
- Barra de capturas do modelador no editor (mesmos modos, ícones e botões, lista com todos e «Configurar capturas…");
  F8/F10 alternam o Ortogonal. O estado é o mesmo da janela principal (`definir_capturas`). Constantes comuns em
  `estructo_ui/capturas_comuns.py`. Testes: `tests/test_capturas_editor.py`. Captura: `docs/capturas/editor-capturas.png`.
