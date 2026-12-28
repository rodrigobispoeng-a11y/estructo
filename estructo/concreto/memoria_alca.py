"""PRE.23g (D-4100): a alça de içamento na memória da viga e do pilar pré-moldados. Unidades: as de `alca_icamento` (kN), escritas em tf."""
from __future__ import annotations

from estructo import memoria as me
from estructo.concreto import alca_icamento as ai
from estructo.memoria import numero_br as _br
from estructo.unidades import KN_POR_TF


def blocos(a: ai.Alca | None, motivo: str) -> list:
    """Vazio quando a peça não passou pela conta."""
    if a is None:
        return [me.Aviso(f"Alça não dimensionada: {me.limpar(motivo)}")] if motivo else []
    fd, frd, carga = (v / KN_POR_TF for v in (a.fd, a.frd, a.carga))
    dados = [("Alça", f"ø {_br(a.phi, 1).removesuffix(',0')} em aço liso ASTM A36, fyk = {_br(ai.FYK, 0)} MPa, em U, com as pernas de {_br(a.desce * 100, 1)} + "
                      f"{_br(a.perna * 100, 1)} cm e gancho; a mais carregada leva {_br(carga)} tf"),
             ("Ancoragem", f"{_br(a.ancoragem * 100, 1)} cm em cada perna, por aderência da barra lisa (η1 = 1,0) no concreto do saque")]
    return [me.ChaveValor(dados),
            me.Verificacao("Barra da alça", fd, frd, "tf", "NBR 9062:2017 5.3.2 e 5.3.3", me.ATENDE if a.fd <= a.frd * (1.0 + 1e-6) else me.NAO_ATENDE,
                           combinacao=f"saque e içamento, cabo a {_br(a.angulo, 0)}°", expressao="γf·β·F/sen α ≤ 2·As·fyd",
                           calculo=f"{_br(ai.GAMA_F, 1)} × {_br(ai.BETA, 1)} × {_br(carga)}/sen {_br(a.angulo, 0)}° = {_br(fd)} ≤ {_br(frd)} tf")]
