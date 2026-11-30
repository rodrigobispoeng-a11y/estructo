## 28/11/2026 — P.6h8d: notas e detalhes gerais da cortina atirantada (modelo DET-TIRANTES)

Pedido do Eng. Rodrigo (28/11/2026), com o DET-TIRANTES: «o exemplo na verdade são das notas gerais, iguais ao da
cortina em balanço».

- `aplicacoes/cortina_tipicos`: com linhas de tirantes, os detalhes típicos saem do modelo da atirantada, em três
  partes (cortes e vigas de ancoragem; método executivo; ligações, tubos de injeção e notas), preenchidas com os
  tirantes do projeto: TIR por linha, tabela do item 4 por trecho e linha, «solução para o trecho», sequência de
  escavação por linha, níveis, cargas, comprimentos e as cotas do corte AA. Hipóteses em D-781.
- `desenho/tipico_parametrico`: troca por posição (mesmo texto em dois lugares), bloco de texto que desce linha a
  linha (com recuo «\t» e sem as linhas vazias quando passa do tamanho do modelo), troca em cota, moldura fechada da
  tabela que cresce e célula de duas linhas.
- `desenho/importar_dxf_detalhe`: MULTILEADER explodido; MTEXT em uma linha de texto por linha do CAD; cota com
  DIMLFAC próprio entra com o valor que o CAD mostra («T.L. = 6,00 m»).
- `desenho/dxf_documento`: DIMLFAC das cotas pela unidade do arquivo (a folha sai em mm: 4,50 m aparecia «450000»);
  cota sem texto grava o ponto do texto (a cópia na folha falhava).
- `tools/tipico_de_dxf.py`: configuração em lista (um detalhe por parte) e blocos de texto.
- Testes: `test_cortina_p6h8d_tipicos.py` (DXF sintético e caso C12 à mão), `test_importar_dxf_detalhe.py` (+3),
  `test_dxf_documento.py` (DIMLFAC).
- Capturas da emissão (folhas A0, A0, A1) fora do repositório, em `capturas/P.6h8d/` da pasta do projeto: mostram o
  desenho do escritório.

Ajustes pedidos em 28/11/2026 (23h42 e 23h43 em Cuiabá): estacas dos croquis em planta do item 7 no passo do
projeto (justaposta encostadas, a manta do modelo cai nas juntas; decisão do cartão «Encostadas, manta nas juntas»),
chamadas «ESTACAS» nos centros novos e seta «SOLO» afastada das estacas (`estacas_planta` do detalhe paramétrico);
cabeçalho da tabela do item 4 com letra de 3 mm (`alturas`).

Pendência: ok visual do Eng. Rodrigo.
