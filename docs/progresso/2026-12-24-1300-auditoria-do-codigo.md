## 24/12/2026 — Auditoria do código: carga de laje fora do pórtico, variáveis favoráveis e roadmap conferido

Pedido do Eng. Rodrigo (24/12/2026): verificação completa do código, dos erros de engenharia e do desempenho, com o
roadmap e a memória em dia.

**Corrigido, com teste:**

- `relatorio_global.ocorrencias`: quando a grelha de uma planta não resolve, os pilares e as fundações saem
  dimensionados sem a carga dela. O aviso ficava só na lista do processamento, e o relatório do global mostrava os
  pilares e as fundações como atendidos. No edifício-exemplo, sem a grelha do Tipo, a carga do P6 cai de 2.093 para
  665 kN. Agora sai como ERRO, etapa «Pórtico», com a planta (e também a protensão sem o hiperestático, o pórtico
  enrijecido e a envoltória do VTN que falharem). Teste: `test_carga_fora_do_portico_e_erro`.
- `blocos.cargas.gerar`: com duas ou mais variáveis secundárias, o gerador punha todas ou nenhuma. Faltava a combinação
  em que só uma parte é favorável e sai (NBR 8681:2003, 5.1.3.1). Vale para Calcular bloco, Calcular sapata, muro no
  pórtico e o critério `combinacoes_variaveis_sempre` = não; as novas entram no fim da finalidade, sem renumerar as
  outras. Com o padrão como o TQS (D-2236) nada muda. Conferido com a envoltória enumerada à parte em 20.000 casos
  aleatórios: diferença antes de até 6,9 (esforços até 10), agora zero. A calculadora MEF e a envoltória por grupo do
  muro já faziam assim. Teste: `test_envoltoria_com_parte_das_secundarias_favoravel`.
- Sem mudar resultado: comentário velho do η1 do CA-60 (D-572) e três linhas sem efeito.

**Conferido sem erro:** flexão e cortante de vigas (6.000 casos), pilares à flexão oblíqua contra integração por fibras
(180 seções, até 0,08 %), contato de sapata (1.500), perímetro de punção com aberturas (400) e 12 variações do
edifício-exemplo pelo processamento global.

**Roadmap:** 95 itens marcados com a nota «Conferido no código em 24/12/2026 (auditoria)»: grupos com todos os sub-itens
feitos e itens com o código na main. Ficam 155 abertos, 13 deles de validação do Eng. Rodrigo.

**Pendências:** a transferência monta e resolve uma grelha por repetição do pavimento-tipo; nas repetições com a mesma
carga o resultado é igual (diferença de 1e-17) e dá para reaproveitar.
