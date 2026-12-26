## 05/12/2026 — R.1c: página do lance pela memória do pilar (fonte única com o memorial)

Frente «Apresentação dos resultados», fila R.1c (combinada com a frente do memorial em 28/11).

O que mudou:
- `estructo/relatorios_resultados.py`: a página `pilar/<id>/<lance>` desenha a memória do lance de
  `pilares.memoria_pilar` (a mesma do memorial em PDF), pelos critérios do processamento
  (`aplicacoes.memorias.memorias_de_pilares`; `Contexto.memoria_do_lance`, em cache por lance).
  Resumo: uma linha por verificação, agrupada pela seção da memória, com o item, a conta (`calculo`) e a barra de
  Sd/Rd (`Verificacao.razao`); desenvolvimento por seção (condição, conta, situação) com âncoras `passo-k`;
  faixa vermelha com `Memoria.falhas()[0]` (âmbar para lance não verificado ou pendente).
- `estructo/resultados_grupos.py`: saíram `PassoVerificacao`, `passos_do_lance`, `_passo_detalhamento` e o campo
  `LancePilar.passos` (o passo a passo tinha duas fontes). `recusados` fica, com a tabela própria no fim da página
  (a tabela igual da memória não se repete).
- A página e o PDF do relatório completo (R.7) passam a ter as mesmas contas do memorial: esbeltez com o passo a passo
  da 15.8.2, flexão por estação, longitudinal, estribos e cortante.

Testes: `tests/test_relatorios_resultados.py` (oráculo à mão do caso da fatia de pilares: As,mín = 4,00 cm²,
As,máx = 80,00 cm², φℓ,máx = 25 mm, agora lidos da memória; faixa do passo que não atende e lance não verificado);
`test_relatorio*`, `test_memorial*`: 164 passaram.

Capturas: `docs/capturas/R.1c-01..05` (05: demonstração com um passo marcado à mão como não atende).

Pendências: ok visual do Eng. Rodrigo (muda tela).
