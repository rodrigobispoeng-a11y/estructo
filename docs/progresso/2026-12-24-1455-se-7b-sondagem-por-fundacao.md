## 24/12/2026 — SE.7b: sondagem de cada fundação e editor das fundações e do solo

- A janela da interação solo-estrutura ganhou a aba «Fundações e solo»: a lista de blocos, sapatas, tubulões e estacas de radier, a planta com os furos que valem na
  escolhida (e o peso de cada um) e as camadas do furo com a linha das tabelas de coeficientes. Dois cliques abrem a janela do elemento; «Editar o furo…», a do boletim.
- Cada fundação segue o critério do edifício, outro critério ou um furo só (D-2890). A linha fixada na camada muda as molas e os recalques, não a resistência (D-2891).
- Comandos de domínio: `definir_sondagem` (várias fundações numa ação só) e `definir_linha_da_camada`. Os resultados de antes ficam vencidos na hora.
- O relatório em PDF lista as sondagens próprias e as linhas fixadas. Projetos antigos não mudam: os campos vazios não entram na revisão do modelo.
- Testes: `test_sondagem_por_fundacao_se7b.py` (oráculo: o edifício que só tem o furo escolhido e a conta à mão com o valor da tabela) e
  `test_elementos_interacao_se7b.py`. Capturas: `tools/bench/capturar_se7b.py`.
- Pendência: comparar com os editores do SISEs na tela do TQS.
