## 09/12/2026 — OBRA-3 R02 folha 011: armadura das vigas do térreo em ordem estrita

- Montagem automática (`montagem.montar`): depois do primeiro detalhe que ela põe numa folha, o seguinte não volta ao
  alto da folha preencher um vão (`folha.lugar_livre(..., voltar_ao_topo=False)`). Antes, a V28 entrava na 1ª linha
  da continuação, depois da V16. Regra do Eng. Rodrigo (08/12): ordem crescente, da esquerda para a direita e de
  cima para baixo; o detalhamento em si não muda; o número de folhas pode diferir da entrega.
- Uma vista posta à mão no pé de uma folha ainda não impede a montagem de começar do alto dela; «Redistribuir» segue
  como era.
- OBRA-3 R02 térreo: V1–V14, V15–V27, V28–V29 (entrega R01: V1–V15, V16–V29; nossos detalhes são um pouco mais
  largos, a V15 não cabe na 1ª folha).
- Teste: tests/test_montagem_ordem_08_12.py::test_nas_linhas_o_seguinte_nao_volta_ao_alto_da_folha.
