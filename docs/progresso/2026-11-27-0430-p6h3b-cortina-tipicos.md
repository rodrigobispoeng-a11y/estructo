## 27/11/2026 — P.6h3b: cortina de estacas, níveis alinhados, títulos e detalhes típicos do modelo

Thread «Fluxo cortina de estacas», pedidos do Eng. Rodrigo de 27/11/2026.

O que mudou:
- «Mantenha os níveis do detalhe alinhados»: corte típico e estacas num documento só («CE1 ESTACAS»); o corte desce até
  a face de baixo da viga cair na linha do nível do fundo da viga do detalhe do FundaCalc (as duas vistas a 1:50).
- «Compatibilize os tamanhos de texto dos títulos» e «diminua um pouco esses títulos (mesmo tamanho de títulos de
  detalhes de vigas e pilares)»: os três títulos da cortina com 4 mm (o do detalhe de pilares) e complemento 2,5 mm; o
  cabeçalho do FundaCalc sai na cortina (`gerar_dxf(titulos=False)`; nos blocos não muda).
- `folha.caixa_ocupada` conta os textos em pé.
- «Adicione os detalhes típicos e sequência executiva», «exatamente como no modelo»: detalhe típico paramétrico
  (`desenho.tipico_parametrico`: região do DXF do escritório, textos com campos, tabela que cresce com os dados),
  cadastrado pelo `tools/tipico_de_dxf.py` na biblioteca do escritório (`detalhes_tipicos.biblioteca_do_escritorio`,
  que a interface aponta para a pasta das bibliotecas); `aplicacoes.cortina_tipicos` preenche com os valores da cortina;
  o detalhador «cortinas» gera «CE1 DETALHES TÍPICOS» (ou avisa que o modelo não está na biblioteca).
- «Se preciso, crie mais pranchas ou coloque em A0»: `puxar_com_continuacao` põe o desenho maior que a folha vazia numa
  folha de continuação do formato maior seguinte (A1 → A0).
- D-601 (hipóteses dos típicos na cortina em balanço, aberta).

O modelo do escritório e a configuração dele ficam em privado/REF-PRANCHAS (fora do repositório): o arquivo da
biblioteca gerado lá é `detalhes-tipicos-escritorio.estructo-detalhes.json`.

Testes: `tests/test_cortina_p6h3.py`, `tests/test_cortina_p6h4.py` (DXF sintético), continuação, detalhes típicos.
