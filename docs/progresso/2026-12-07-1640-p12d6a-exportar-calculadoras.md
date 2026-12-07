## 07/12/2026 — P.12d6a Detalhe DXF e memorial PDF nas calculadoras

- Item: P.12d6a. Pedido do Eng. Rodrigo (07/12, 10h58 Cuiabá): «para todas, adicione um botão para exportar o detalhe
  em dxf» e «detalhe de armaduras e memorial de cálculo».
- O que mudou:
  - `estructo_ui/exportar_calculadora.py`: `Exportador` com os botões «Detalhe DXF» e «Memorial PDF» no cabeçalho
    (antes do Calcular). Só exporta o resultado em dia (com a faixa Atualizado); senão avisa e não grava.
  - DXF: os `DocumentoDesenho` que a calculadora já desenha, por `dxf_documento.exportar`; mais de um documento
    (plantas positiva e negativa da laje, trechos do muro) = um arquivo por documento.
    Laje (plantas), estaca (detalhe do FundaCalc), punção, muro (`muro_desenho.documentos`), sapata (`sapata_desenho.novo`
    com a armadura do cálculo) e bloco (treliça em todas as combinações + `processamento._armar` +
    `blocos_do_modelo._armar`, o caminho do bloco lançado). Viga, pilar, protendida, oblíqua, escada e chumbamento: botão
    cinza «em construção» até o P.12d6b.
  - Memorial PDF: `relatorio_pdf.exportar` (A4 do PADRAO-MEMORIAL-PDF), com os dados de entrada (campos visíveis e
    ligados, como na tela), a figura, indicadores, tabelas, memória e avisos, na ordem da tela; nada recalculado.
  - Teste `tests/test_exportar_calculadoras.py` (5): DXF relido no ezdxf com o cabeçalho do Estructo, PDF válido,
    nada gravado sem resultado em dia.
- Pendências: P.12d6b. Bloco com arranque tracionado (momento no pilar) não detalha na calculadora: o detalhe precisa
  das barras do pilar (Q.5d3), o aviso diz isso.
