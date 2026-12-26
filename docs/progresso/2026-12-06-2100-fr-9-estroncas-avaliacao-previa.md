## 06/12/2026 — FR.9 estroncas e painel de avaliação prévia (procedimentos França 9505 e 9503, D-1244)

- FR.9a `fundacoes/cortinas/estroncas.py`: para cada laje que trava a cortina integrada, a reação característica por
  metro da fase final (`Rk_m`, a mesma do pórtico, D-685) entra na tabela do 9505: até 35 tf/m estronca 50×25, até
  40 tf/m VH 25×25 + VL 25×25, acima «dimensionar caso a caso». Reação de tração marcada. Só sugestão.
- Janela «Calcular contenção» (`janelas/calculo_cortina.py`): tabela própria «Estroncas nas lajes que travam a cortina»
  (trecho, laje, profundidade, reação em tf/m, seção sugerida; fora da tabela em vermelho), escondida sem lajes.
- Critérios novos «Cortinas de estacas» (5): `cortinas_estronca_limite` (35 tf/m), `cortinas_vh_limite` (40 tf/m),
  `cortinas_estronca_secao` (50×25), `cortinas_vh_secao` e `cortinas_vl_secao` (25×25).
- FR.9b `avaliacao_previa.py`: página «Avaliação prévia» dos Relatórios (link no início e na página sem resultado):
  picos de esforço por pavimento (Md da laje por metro, Md e Vd da viga, Nd do pilar, barra contra o maior do
  edifício), taxa de aço × quantitativo preliminar (base kg/m³ ou kg/m², desvio e situação, os números do R.6) e
  pavimentos semelhantes (índice de Jaccard das assinaturas das peças, pares a partir de 90 %).
- Critérios novos «Avaliação prévia» (4): `avaliacao_taxa_preliminar` (0 = sem), `avaliacao_taxa_base`,
  `avaliacao_taxa_tolerancia` (15 %), `avaliacao_semelhanca_minima` (90 %).
- Testes: tests/test_fr9a_estroncas.py e tests/test_fr9b_avaliacao_previa.py (oráculos à mão: 35 tf/m = 343,23 kN/m,
  faixas da tabela, Jaccard 3/4 e 2/4, taxa 100 kg/m³ contra 90 e 80, picos absolutos).
- Capturas: docs/capturas/FR.9a-estroncas-cortina.png e FR.9b-avaliacao-previa.png.
- Revisão independente: 1ª REPROVADA (limite da VH abaixo do da estronca nos critérios derrubava a janela da cortina;
  capturas fora do repositório). Corrigido: a faixa da VH some com limites invertidos (teste abrindo a janela), capturas
  em docs/capturas. Menores também corrigidos: taxa do pavimento sem o concreto dos pilares e só como referência (o
  veredito é do edifício), paredes e regiões de carga na assinatura da laje, estronca tracionada «prever a ligação»,
  notas dos picos (VSd do trecho mais solicitado; vigotas e nervuras fora do Md por metro).
- Calibração: dimensionar a estronca (compressão com flambagem); torres semelhantes; avaliação prévia no PDF completo.
