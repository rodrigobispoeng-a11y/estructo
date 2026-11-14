"""P.12b1: a sapata isolada da calculadora (Ferramentas › Calculadora › Sapata), fora do modelo do projeto. Sem Qt.

A calculadora não tem cálculo próprio: monta um edifício provisório com um pavimento «Fundação», um pilar retangular
centrado e a sapata isolada sob ele (`modelo.sapatas.sapata_sob_pilares`), e o cálculo é o mesmo da sapata lançada
(`sapatas.calculo.calcular_sapata`, P.6i3d5a). Assim os resultados da calculadora e os do modelo saem do mesmo motor e
não podem divergir. O edifício provisório nunca entra no projeto.

Dimensões em m, tensões em kPa, fck e fyk em MPa (unidades internas). B ao longo de x (a direção de bx do pilar).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

PILAR = "P1"


@dataclass
class DadosSapataIsolada:
    nome: str = "S1"
    B: float = 2.00                      # m, ao longo de x
    L: float = 2.00                      # m, ao longo de y
    h1: float = 0.60                     # m, altura total (no centro)
    h0: float = 0.25                     # m, altura na borda (h0 = h1: reta)
    bx: float = 0.40                     # m, pilar ao longo de x
    by: float = 0.40                     # m, pilar ao longo de y
    fck: float = 25.0                    # MPa
    fyk: float = 500.0                   # MPa
    cobrimento: float = 0.05             # m
    tensao_admissivel: float | None = None   # kPa; None = pressão não verificada (como na sapata do modelo)
    profundidade: float | None = None        # m, Df; None = reaterro desconhecido

    def validar(self) -> None:
        for nome in ("B", "L", "h1", "h0", "bx", "by", "fck", "fyk", "cobrimento"):
            if not getattr(self, nome) > 0:
                raise ValueError(f"{nome} deve ser positivo")
        if self.h0 > self.h1:
            raise ValueError("h0 não pode passar de h1")
        if self.bx >= self.B or self.by >= self.L:
            raise ValueError("o pilar precisa caber na base (bx < B e by < L)")
        if self.profundidade is not None and self.profundidade < self.h1:
            raise ValueError("Df (do terreno ao fundo da base) não pode ser menor que h1")

    def para_dict(self) -> dict:
        return asdict(self)


def modelo(d: DadosSapataIsolada):
    """(edifício provisório, id do pavimento, sapata) da calculadora. ValueError com o motivo."""
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo import elementos as el
    from estructo.modelo import sapatas as sm
    d.validar()
    ed = Edificio("Calculadora", "Residencial",
                  pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    fund, tipo = ed.pavimentos
    ed.fck_fundacoes = float(d.fck)
    p = el.Pilar(PILAR, id=PILAR, x=0.0, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id)
    el.sincronizar_lances(ed, p)
    for lance in p.lances:
        lance.b, lance.h = float(d.bx), float(d.by)
    ed.pilares.append(p)
    s = sm.sapata_sob_pilares(ed, fund.id, [PILAR], "Isolada", dimensoes=(float(d.B), float(d.L)),
                              altura=float(d.h1), altura_borda=float(d.h0), nome=d.nome or "S1")
    s.fck, s.fyk, s.cobrimento = float(d.fck), float(d.fyk), float(d.cobrimento)
    s.tensao_admissivel = None if d.tensao_admissivel is None else float(d.tensao_admissivel)
    s.profundidade = None if d.profundidade is None else float(d.profundidade)
    fund.sapatas.append(s)
    return ed, fund.id, s
