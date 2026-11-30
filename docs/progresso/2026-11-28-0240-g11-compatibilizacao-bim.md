## 28/11/2026 — G.11 Compatibilização BIM: anotações da vista 3D, relatório em cartões e IFC das disciplinas (thread «Visualizador 3D», 02h40 UTC)

## Pedido
Eng. Rodrigo (27/11, noite): marcações como as do Trimble (nuvem, seta, linha, texto com chamada, desenho) na vista 3D,
a captura vira anotação; o relatório de compatibilização junta tudo sozinho; navegar entre disciplinas, itens e
comentários num menu completo como a Lista de emissão, em cartões, com as disciplinas principais (EST × ARQ, HID, SAN,
ELE) no lugar das folhas; no menu, o 3D da estrutura onde se carregam os IFC das outras disciplinas, cada um
independente, com estilo próprio, na mesma origem, com controle de visualização e botões de adicionar, renomear,
excluir… (o 3D da estrutura não se exclui).

## O que mudou
- `estructo/modelo/anotacoes.py`: Marcacao, câmera e Comentario na anotação; EST × SAN e DISCIPLINAS_PRINCIPAIS.
- `estructo/desenho/relatorio_compatibilizacao.py`: PDF com marcadores, sumário clicável e anterior/próximo.
- `estructo_ui/janelas/relatorio_compatibilizacao.py`: janela em cartões (disciplinas › itens › vista e comentários),
  troca de status, comentário novo, abrir o item na vista 3D, gerar PDF, abrir o 3D da compatibilização.
- `estructo/modelo/modelos_ifc.py`, `estructo/bim/leitura_ifc.py` (IfcOpenShell, ADR-0014),
  `estructo_ui/vista3d/modelos_ifc.py`, `painel_ifc.py`: IFC das disciplinas no painel Modelos e no botão da barra.

## Testes
`tests/test_marcacoes_bim.py`, `tests/test_ifc_disciplinas.py` (oráculo: IFC4 em mm escrito à mão), testes das
anotações e da janela 3D. Sem suíte completa (regra do lote; #676 aguarda o Rodrigo).

## Pendências
PR separado depois do #676. Leitura de IFC grande ainda na linha da interface (cursor de espera).
