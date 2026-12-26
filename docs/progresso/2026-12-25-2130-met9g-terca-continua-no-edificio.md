## 25/12/2026 — MET.9g Terça contínua com transpasse no edifício metálico

- Macro de terças: apoio «Contínuas com transpasse», com o transpasse de cada lado e outro valor para o 2º e o penúltimo pórtico. Recusa, com o motivo,
  menos de três pórticos, perfil que não seja U ou Ue dobrado, menos de 1,5 vez a altura e transpasse que não cabe no vão.
- Pórtico, peso próprio e massa: dois perfis no trecho do transpasse.
- Verificação: a linha inteira é uma peça, com os esforços do pórtico, a sucção local, a carga variável alternada, a força axial e os parafusos.
  As contas são as da calculadora (`terca_continua.py`), que passou a aceitar esforços de fora.
- Critérios novos em Perfis metálicos: parafuso, classe, quantidade na ponta e no suporte e distância até a ponta do perfil.
- Relatório «Perfis de aço»: a página da terça traz todas as verificações, os vãos e o transpasse.
- Testes: `tests/test_terca_continua_edificio_met9g.py`. O edifício repete a calculadora, que tem oráculo do guia do AISI, em 2, 3 e 4 vãos.
- Tempo: num galpão de 12 pórticos, 9 linhas e cerca de 200 combinações com vento e sucção local, a verificação leva 5,8 s (1,5 s com biapoiadas); eram 9,5 s antes de reaproveitar as resistências fixas.
- Pendências: ok visual; dividir e juntar barras (#2379) ainda não trata o transpasse; transpasse desenhado no 3D.
- Capturas: `docs/capturas/met-9g-*.png` (roteiro `tools/bench/capturar_met9g.py`).
