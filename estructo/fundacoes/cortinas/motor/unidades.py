"""`unidades` da cortina = o mesmo módulo do motor do muro (`estructo.fundacoes.muros.motor.unidades`).

Revisão do código, item M1 (10/12/2026): as duas cópias do motor do MuroCalc eram iguais neste arquivo (a menos dos
imports trocados de pacote); a cortina passa a usar a do muro. O nome antigo continua valendo e é o MESMO objeto de
módulo (troca em `sys.modules`), para que quem importa por este caminho, inclusive `monkeypatch`, veja um módulo só.
"""

import sys

from estructo.fundacoes.muros.motor import unidades as _do_muro

sys.modules[__name__] = _do_muro
