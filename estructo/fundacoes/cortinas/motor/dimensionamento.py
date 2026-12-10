"""`dimensionamento` da cortina = o mesmo módulo do motor do muro (`estructo.fundacoes.muros.motor.dimensionamento`).

Revisão do código, item M1 (resto, 10/12/2026): a cópia do muro é a da cortina mais as peças no topo (P.6c9c) e os
esforços externos (P.6c9b), que não agem sem esses dados; o ramo dos contrafortes e o da troca para cortina voltaram
para ela. A cortina passa a usar a do muro, com o resultado medido igual. O nome antigo continua valendo e é o MESMO
objeto de módulo (troca em `sys.modules`), para que quem importa por este caminho, inclusive `monkeypatch`, veja um
módulo só.
"""

import sys

from estructo.fundacoes.muros.motor import dimensionamento as _do_muro

sys.modules[__name__] = _do_muro
