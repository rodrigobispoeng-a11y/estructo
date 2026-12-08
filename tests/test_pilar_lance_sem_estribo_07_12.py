"""Lance sem estribo fora da fundação (07/12/2026, emissão real da OBRA-4: a divisão dos grampos pela quantidade de
estribos, zero, derrubava o detalhamento de todos os pilares). Oráculo: o detalhe recusa com `ValueError` nomeando o
lance, que o `detalhar_ou_avisar` transforma em aviso daquele pilar."""
import dataclasses

import pytest

from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.pilares import armacao as ar

COB = 0.03


def test_lance_sem_estribo_fora_da_fundacao_recusa_com_value_error():
    lances = [ar.LanceArmacao("GAR1", 0.0, 3.42, 1.20, 0.35, 18, 25.0, 8.0, 0.20, arranjo=(9, 2)),
              ar.LanceArmacao("LZR", 3.42, 6.5, 1.20, 0.25, 18, 25.0, 8.0, 0.20, arranjo=(9, 2))]
    arm = ar.armar_pilar(lances, fck=25.0, cobrimento=COB, prolongamento_topo=0.35, embutimento_arranque=0.5,
                         arranque_junto=False, estribos_fundacao=True, traspasse_escritorio=True, fim_no_topo=True)
    q = next(p for p in arm.posicoes if p.tipo == "estribo" and "GAR1" in p.lances)
    total = q.quantidades[q.lances.index("GAR1")]
    arm = dataclasses.replace(arm, estribos_fundacao=total) if dataclasses.is_dataclass(arm) else arm
    if not dataclasses.is_dataclass(arm):
        arm.estribos_fundacao = total
    with pytest.raises(ValueError, match="sem estribo no lance GAR1"):
        pdt.documentos("P5", lances, arm, nivel_base="FUND", cobrimento=COB, embutimento_arranque=0.5)
