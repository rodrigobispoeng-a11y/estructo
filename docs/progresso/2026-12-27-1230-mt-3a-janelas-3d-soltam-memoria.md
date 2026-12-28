## 27/12/2026 — MT.3a: as janelas 3D fechadas saem da memória

- Data: 27/12/2026. Item: MT.3a.
- Causa: o VTK guarda no C++ a função dada ao `AddObserver`. O cubo de navegação e os gestos davam funções que alcançavam a vista, num ciclo que o
  coletor do Python não vê. Toda vista 3D com o cubo (modelo, esforços, blocos, elementos finitos, ligação) ficava na memória depois de fechada.
- Correção: `estructo_ui/observadores_vtk.py` (`fraco` e `soltar_na_destruicao`). `AddObserver` novo que alcance uma janela usa um dos dois.
- A calculadora de ligação metálica fechada no programa sai da memória; antes ficava guardada até se abrir a próxima.
- Programa (nuvem, tela por xvfb, abrir, calcular e fechar 4 vezes, `tools/bench/memoria_janelas_3d.py`), memória em uso depois de cada fechada:
  antes 519, 566, 605 e 642 MB, com a janela, a vista e o resultado vivos; depois 479, 481, 481 e 484 MB (repetido na versão final: 482, 496 e 498), com nada vivo.
- O resto do que o CI acumulava era memória já livre que o malloc do Linux não devolve ao sistema: `tests/conftest.py` a devolve quando o processo cresce 150 MB.
- `test_calculadora_ligacao_metalica_janela.py` num processo só (`tools/bench/memoria_por_teste.py`): fim em 2.236 MB antes e em 1.106 MB depois. Nenhuma janela, vista nem resultado fica vivo entre os testes; o resto que ainda cresce (5 a 15 MB em alguns testes) não vem do cálculo, que sozinho volta sempre ao mesmo valor.
- Pendências: não medido no Windows. O pico durante cada cálculo não mudou.
