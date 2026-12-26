## 29/11/2026 — R.4: relatórios de lajes, muros e cortinas

Frente «Apresentação dos resultados» (pedido do Eng. Rodrigo de 28/11/2026, 11h29 a 11h39 Cuiabá: relatório por grupo
com aproveitamento e taxas, aceite por grupo, clique para o detalhe, tudo em tf na tela).

O que mudou:
- `estructo/resumos_lajes_contencoes.py` (sem Qt): lê os processamentos e monta o que as páginas mostram. Lajes:
  armaduras por metro (camadas) e por peça (vigotas da treliçada, nervuras, regiões maciças e tela da mesa da
  nervurada), com As,nec/As,ef. Muros: verificações de estabilidade por etapa e de dimensionamento na envoltória das
  etapas, com η como o motor do MuroCalc compara (FS mínimo/obtido nos fatores de segurança; solicitação/resistência
  nas demais) e as armaduras adotadas. Cortinas: trechos (estacas, ficha, armadura, Md/MRd, Vd/VRd, deslocamento do
  topo) e as verificações estruturais e geotécnicas com η pelo sentido do texto do motor («≤?» / «≥?»).
- `estructo/relatorios_lajes_contencoes.py`: páginas `grupo/lajes`, `laje/<id>`, `grupo/muros`, `muro/<id>`,
  `grupo/cortinas`, `cortina/<id>` no padrão das de pilares, vigas e fundações. Laje com a memória de cálculo do
  dimensionamento (`lajes.memoria`); passo que não atende em vermelho; faixa vermelha com a primeira reprovação.
- Tabela do grupo com uma linha de seção por pavimento (`relatorios_resultados._tabela` aceita a linha-título): uma
  tabela só, colunas alinhadas entre os pavimentos.
- O detalhamento das lajes guarda o processamento de cada pavimento (`ResultadoGlobal.lajes`, `detalhar.gerar(lajes=)`,
  `laje_desenho.documentos(calculadas=)`); laje com «Md não cabe na armadura simples» passa a «Não ok» (era «sem
  dimensionamento»).
- Texto dos motores na unidade da tela: kN/m e kPa também viram tf/m e tf/m²; o número da esquerda de «a ≤? b kN»
  recebe a unidade da direita antes da conversão (antes um lado saía em kN e o outro em tf); «≤?» vira «≤».
- `memoria.limpar`: a pontuação que sobra da referência interna tirada («(cálculo isolado, D-362)») não fica mais.
- Achado no caminho (commit próprio): duas lajes vizinhas sem o negativo de continuidade no lado comum se chamavam sem
  fim em `faixas.desenho_da_laje`; a cobertura do edifício-modelo ficava sem lajes. Teste
  `tests/test_lajes_faixas_sem_recursao.py`.

Testes: `tests/test_relatorios_lajes_contencoes.py` (oráculos à mão: As,ef de ø6,3 c/15, η dos fatores de segurança e
de e/B, η da cortina pelos dois sentidos, conversão 9,80665 kN = 1 tf).

Capturas: `docs/capturas/R.4-*.png` (edifício-modelo processado no global com uma cortina CE1 acrescentada).

Pendências: R.6 cordoalhas e R.7 relatório completo em PDF (fatias seguintes); flecha por laje no relatório (a
grelha não linear dá a flecha das vigas; a da laje ainda não sai por laje).
