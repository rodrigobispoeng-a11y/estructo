## 26/12/2026 — AS.5k: chegada de viés, montante na alma do U e casos de geometria da escada

- `estructo/modelo/macros_escada.py`: a escada chega numa viga até 30° fora do esquadro, de aço ou de concreto; o último degrau acompanha a viga. Na viga de concreto ele para antes da chapa do topo, que
  antes atravessava. A frente e a traseira do primeiro degrau param acima da placa do pé.
- `estructo/aco/pe_topo_escada.py` e `escadas.py`: ligação do topo com o viés, último degrau com a carga da ponta larga e força do corrimão nos dois sentidos no pé e no topo.
- `estructo/aco/corrimao_na_escada.py`: cada ponta do último degrau com a sua mola e a sua conferência. No esquadro, a chapa lateral de partida passa de 0,93 a 0,71. Três casos novos de cascas.
- `estructo/modelo/macros_guarda_corpo.py` e `estructo/aco/ligacoes_escada.py`: opção «Na alma do U» na fixação do montante, com a verificação dela; trecho curto com dobra no meio; o corrimão afastado do eixo
  se fecha no canto.
- `tools/bench/cascas_do_corrimao.py --pe`: a força ao longo da escada na placa do pé some com até 0,27 mm de folga; fica fora da verificação.
- Dúvidas D-3726 a D-3729; D-3630 e D-3723 atualizadas. Testes: `tests/test_escada_vies_e_alma_as5k.py` e dois novos em `tests/test_corrimao_na_escada_as5i.py`. Capturas: `tools/bench/capturar_as5k.py`.
- Pendências: chegada de viés sem caso de cascas com lance inclinado; o vão e a inércia do último degrau no quadro do corrimão são os do comum.
