"""EO.2 (07/12/2026): erros graves achados na emissão da OBRA-3 pelo Estructo × entrega real."""
from __future__ import annotations

from estructo.modelo import Edificio, Pavimento
from estructo.pilares import armacao_modelo as am


def _edificio():
    e = Edificio(nome="E")
    e.pavimentos = [Pavimento(nome="TERREO", cota=0.0, pe_direito=0.0),
                    Pavimento(nome="SUPERIOR", cota=3.0, pe_direito=3.0),
                    Pavimento(nome="ATICO", cota=6.0, pe_direito=3.0)]
    return e


def test_nivel_do_lance_nunca_e_o_id_interno():
    """Achado F1: o pilar que morre abaixo do nível da planta (topo do lance a 5,0 m, ático a 6,0 m) levava o UUID do
    lance como nome do nível no desenho; agora leva o nome da planta do lance."""
    e = _edificio()
    atico = e.pavimentos[2]
    assert am._nivel(e, 3.0, e.pavimentos[1].id) == "SUPERIOR"          # na cota: a ocorrência
    assert am._nivel(e, 5.0, atico.id) == "ATICO"                       # fora da cota: o nome da planta
    assert am._nivel(e, 5.0, f"{atico.id}#1") == "ATICO"
    assert am._nivel(e, 5.0, "sem-planta") == "sem-planta"              # sem planta: o que veio (nada a inventar)
