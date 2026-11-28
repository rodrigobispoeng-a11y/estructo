"""P.12c-estaca: estaca isolada da calculadora (Ferramentas › Calculadora › Estaca), fora do modelo. Sem Qt.

A calculadora não tem cálculo próprio: monta a entrada do motor do FundaCalc trazido no Q.9g2
(`fundacalc.calculo.calcular`: Aoki-Velloso, Décourt-Quaresma, Teixeira, NBR 6122:2022 e a carga estrutural da
NBR 6122/6118) com os parâmetros padrão do app (`fundacalc.parametros.Parametros`). Nada entra no projeto.

Unidades internas: m (diâmetro, profundidades), kN, MPa (fck), m² (armadura). O FundaCalc recebe o diâmetro e a
armadura em cm e cm²: a conversão é feita aqui.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.fundacoes.estacas.fundacalc import calculo as calc
from estructo.fundacoes.estacas.fundacalc import parametros as pm

TIPOS = tuple(pm.NOME_TIPO)
SOLOS = tuple(pm.TIPOS_CAMADA)


@dataclass
class CamadaSolo:
    topo: float                 # m, profundidade
    base: float                 # m
    solo: str = pm.SOLOS[0]


@dataclass
class DadosEstacaIsolada:
    """O padrão é o exemplo conferido à mão do FundaCalc (`tests/fundacalc/test_calculo.py`): hélice Ø 40, ponta a
    5 m, argila arenosa de 0 a 3 m sobre areia argilosa, SPT 4, 6, 8, 12, 15, 20, 25, 30 a cada metro."""
    nome: str = "E1"
    tipo: str = pm.HELICE
    diametro: float = 0.40                  # m (lado na pré-moldada quadrada)
    ponta: float = 5.0                      # m, profundidade da ponta
    topo: float = 0.0                       # m, cota de arrasamento (profundidade)
    fck: float | None = None                # MPa; None = o mínimo do tipo (NBR 6122:2022, Tabela 4)
    armadura: float = 0.0                   # m², longitudinal
    carga_projeto: float | None = None      # kN; None = só a carga admissível
    nivel_agua: float | None = None         # m, profundidade
    camadas: list[CamadaSolo] = field(default_factory=lambda: [CamadaSolo(0.0, 3.0, "Argila arenosa"),
                                                                CamadaSolo(3.0, 10.0, "Areia argilosa")])
    spt: list[tuple[float, float]] = field(default_factory=lambda: list(zip(
        (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0), (4.0, 6.0, 8.0, 12.0, 15.0, 20.0, 25.0, 30.0))))

    def validar(self) -> None:
        if self.tipo not in pm.NOME_TIPO:
            raise ValueError(f"tipo de estaca {self.tipo!r} desconhecido")
        if not self.diametro > 0:
            raise ValueError("o diâmetro deve ser positivo")
        if not self.ponta > self.topo:
            raise ValueError("a ponta deve ficar abaixo do topo")
        if not self.camadas:
            raise ValueError("informe as camadas da sondagem")
        if not self.spt:
            raise ValueError("informe as leituras do SPT")
        if max(c.base for c in self.camadas) < self.ponta:
            raise ValueError("a sondagem precisa chegar à ponta da estaca")
        if max(z for z, _n in self.spt) < self.ponta:
            raise ValueError("o SPT precisa chegar à ponta da estaca")


def calcular(d: DadosEstacaIsolada, par: pm.Parametros | None = None) -> calc.Resultado:
    """Resultado do FundaCalc. ValueError (ou `calc.ErroEntrada`) com o motivo."""
    d.validar()
    estaca = calc.Estaca(d.tipo, 100.0 * d.diametro, float(d.ponta), topo=float(d.topo),
                         as_cm2=1e4 * float(d.armadura), carga_projeto=d.carga_projeto,
                         fck=None if d.fck is None else float(d.fck))
    camadas = [calc.Camada(float(c.topo), float(c.base), c.solo) for c in d.camadas]
    leituras = [calc.LeituraSPT(float(z), float(n)) for z, n in d.spt]
    return calc.calcular(estaca, camadas, leituras, par or pm.Parametros(), nivel_agua=d.nivel_agua)


def armar(r: calc.Resultado, carga: float | None = None, par: pm.Parametros | None = None, disponiveis=None):
    """P.12c-estaca2: armadura mínima que atende (`fundacalc.armadura.armadura_minima`) e a verificação dela
    (`armadura.verificar`), com a carga característica no topo (None = a Padm, como no FundaCalc). Pré-moldada: a
    armadura é do fabricante (NBR 9062), ValueError. Devolve o `ResultadoArmadura`."""
    from estructo.desenho import ferros
    from estructo.fundacoes.estacas.fundacalc import armadura as arm
    if r.estaca.tipo in pm.PRE_MOLDADAS:
        raise ValueError("pré-moldada: a armadura é a do fabricante (NBR 9062), sem detalhe pelo FundaCalc")
    par = par or pm.Parametros()
    cargas = arm.Cargas(fz=carga)
    a = arm.armadura_minima(r, arm.Armadura(), par, cargas,
                            bitolas=ferros.filtrar(arm.BITOLAS_LONGITUDINAIS, disponiveis))
    if a is None:
        raise ValueError("nenhum arranjo de armadura atende (FundaCalc)")
    return arm.verificar(r, a, par, cargas)


def documento(r: calc.Resultado, ra, nome: str = "E1", par: pm.Parametros | None = None):
    """O detalhe da estaca, o mesmo DXF do FundaCalc que o modelo usa (`estacas.detalhe.documento_de_resultado`)."""
    from estructo.fundacoes.estacas import detalhe as dt
    return dt.documento_de_resultado(r, ra, par or pm.Parametros(), 1, nome)
