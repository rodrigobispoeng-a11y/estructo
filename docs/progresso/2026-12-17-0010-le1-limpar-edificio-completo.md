## 16/12/2026 — LE.1: Limpar edifício completo

- **Item:** LE.1 (pedido do Eng. Rodrigo, 16/12/2026 19h18 Cuiabá).
- **Inventário** (`tools/bench/inventario_limpeza.py`, edifício-exemplo 3D, todas as categorias): o processamento e o
  «Gerar detalhamento» deixam 68 documentos, 68 vistas, 24 folhas, 181 cotas automáticas com o registro da cotagem,
  o «obra.resultados» e, na sessão, o global (relatórios), os processamentos e as assinaturas. Antes do LE.1 a limpeza
  deixava as 24 folhas vazias, o «.resultados», as grelhas do último global em disco e o global da sessão (relatórios
  abriam iguais; pasta Grelha e Pilares «em dia»); e a caixa do processamento ficava desligada quando o registro não
  tinha avisos, então nada da sessão saía.
- **O que mudou:** `estructo/limpeza.py` (folhas vazias, registro com grupos e conferências, memórias do
  «.resultados», subpastas, vistas soltas); `memoria_grelhas.esquecer`; `JanelaPrincipal._limpar_resultados_da_sessao`;
  janela da limpeza avisa as folhas que saem.
- **Decisão:** as cotas automáticas das plantas ficam (Eng. Rodrigo, 16/12/2026, cartão).
- **Teste:** `tests/test_limpar_edificio.py` (casos à mão e o de ponta a ponta, lento: compara as linhas do arquivo
  antes do processamento e depois da limpeza, menos as cotas automáticas).
- **Achado (fora do item):** as cotas que o «Gerar detalhamento» põe na planta (`gerar_folhas._cotar_planta`) chegam
  ao modelo sem a marca `cota_auto` (o filtro de cópia de `cotagem_automatica` as trata como cota colada); depois do
  Gerar elas ficam iguais às lançadas à mão, e o «Cotar automaticamente» não as reconhece.
- **Pendências:** os quantitativos do pavimento continuam abrindo com o concreto e as fôrmas do modelo (dado de
  entrada; o aço sai zero sem detalhes).
