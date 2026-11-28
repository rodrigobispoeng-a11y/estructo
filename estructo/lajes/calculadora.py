"""P.12c-laje: laje maciça isolada da calculadora (Ferramentas › Calculadora › Laje), fora do modelo. Sem Qt.

Como a sapata (P.12b1) e o muro (P.12b3), a calculadora não tem cálculo próprio: monta um edifício provisório com
quatro pilares nos cantos, quatro vigas no contorno e a laje maciça retangular, e processa o pavimento pela grelha
(`lajes.processamento.processar_pavimento`: grelha do pavimento, momentos por faixa, dimensionamento e armação da
fatia 1 de lajes). Assim a calculadora e o modelo saem do mesmo motor. O edifício provisório nunca entra no projeto.

Hipótese da calculadora (declarada na tela): a laje apoia em vigas de bordo com a seção dada (padrão 20 × 60 cm), sem
continuidade; as vigas entram sem peso próprio (só a rigidez), porque o que se quer é a laje. Cargas em kN/m²
(permanente adicional e variável), além do peso próprio da laje que a grelha já soma. Unidades internas: m, kN/m², MPa.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class DadosLajeIsolada:
    nome: str = "L1"
    vao_x: float = 4.0            # m, entre eixos das vigas
    vao_y: float = 5.0            # m
    h: float = 0.10               # m
    permanente: float = 1.0       # kN/m², revestimento e outras permanentes além do peso próprio
    variavel: float = 1.5         # kN/m², sobrecarga de uso (NBR 6120)
    b_viga: float = 0.20          # m
    h_viga: float = 0.60          # m

    def validar(self) -> None:
        for nome in ("vao_x", "vao_y", "h", "b_viga", "h_viga"):
            if not getattr(self, nome) > 0:
                raise ValueError(f"{nome} deve ser positivo")
        if self.permanente < 0 or self.variavel < 0:
            raise ValueError("as cargas não podem ser negativas")
        if min(self.vao_x, self.vao_y) <= self.b_viga:
            raise ValueError("o vão precisa passar da largura da viga")


def modelo(d: DadosLajeIsolada):
    """(projeto provisório, edifício, pavimento, laje). ValueError com o motivo."""
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo import elementos as el
    d.validar()
    ed = Edificio("Calculadora", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                            Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    fund, ter = ed.pavimentos
    lx, ly = float(d.vao_x), float(d.vao_y)
    cantos = [(0.0, 0.0), (lx, 0.0), (lx, ly), (0.0, ly)]
    for i, (x, y) in enumerate(cantos, start=1):
        p = el.Pilar(f"P{i}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = float(d.b_viga), float(d.b_viga)
        ed.pilares.append(p)
    for i, (a, b) in enumerate(zip(cantos, cantos[1:] + cantos[:1]), start=1):
        ter.vigas.append(el.Viga(f"V{i}", b=float(d.b_viga), h=float(d.h_viga), pontos=[a, b],
                                 sem_peso_proprio=True))
    laje = el.Laje(d.nome or "L1", contorno=list(cantos), espessura=float(d.h))
    if d.permanente > 0:
        laje.cargas.append(el.CargaAplicada("Permanente", float(d.permanente), "permanente adicional"))
    if d.variavel > 0:
        laje.cargas.append(el.CargaAplicada("Variável", float(d.variavel), "sobrecarga de uso"))
    ter.lajes.append(laje)
    return Projeto(edificios=[ed]), ed, ter, laje


def calcular(d: DadosLajeIsolada):
    """`lajes.processamento.LajeProcessada` da laje (painel, momentos, dimensionamento, armação ou erro)."""
    from estructo.lajes import processamento as lp
    proj, ed, ter, laje = modelo(d)
    return lp.processar_pavimento(proj, ed, ter.id).lajes[laje.id]
