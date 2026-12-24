## 24/12/2026 — SE.5d

Molas das estacas do radier pela sondagem refeitas com a carga que cada estaca recebe nele (D-2850).

- `radier_estacas.com_reacoes`: resolve os casos verticais do pórtico (Modelo VI) ou da grelha da planta (Modelo IV), refaz a mola de cada estaca
  com a carga dela e das vizinhas e troca só a parcela das estacas no vínculo; a mola do solo não muda. Critério `portico_molas_iteracoes`, uma volta
  por padrão. As cargas usadas ficam como parâmetros do modelo, e o dimensionamento lê as mesmas molas.
- Antes, toda estaca tinha a mola da carga admissível do solo. Num radier rígido com uma estaca curta que recebe 2,5 vezes a resistência lateral, a
  mola nova é menos de um quarto da antiga, e a carga na estaca cai para cerca da metade (722 kN; com a mola antiga, uns 1.530 kN).
- Modelo IV: `cargas_na_grelha`, dentro da geração da grelha. A primeira versão refazia só a grelha do radier e deixava a base dos pilares do pórtico
  com a mola antiga (até 4,6 vezes mais rígida num caso extremo); achado da revisão independente, corrigido e coberto por teste.
- Blocos e radier refeitos em separado (`molas_blocos.refeitas`): a falha de um não desfaz o outro.
- Os fatores do pórtico sobre as molas (D-2797) passaram a valer nestas estacas.
- Memória de cálculo: sondagens, faixa das cargas usadas e quanto a carga final se afasta delas; aviso acima de 10 %.
- Testes: `tests/test_radier_molas_reacoes_se5d.py` (radier rígido à mão com a curva bilinear da estaca; molas iguais às do motor da SE.1 com as
  cargas do radier, nos dois modelos).
- Pendente: SE.5e, a comparação com o SISEs no notebook.
