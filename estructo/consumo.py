"""Consumo de materiais do edifício para o Resumo estrutural (pedido do Eng. Rodrigo, 28/11/2026: «no resumo
estrutural mostre gráficos com o consumo, taxa de armadura etc.»). Modelo do conteúdo: o «Resumo do consumo e taxas»
do resumo estrutural do TQS (privado/REF-RESUMO), sem copiar o leiaute.

- Concreto e fôrma: `desenho.quantitativos_planta` (os mesmos números da planta de fôrmas), vezes as repetições.
- Aço: o peso dos ferros dos detalhes de armadura do edifício (`relacao_ferros.resumo`, com as perdas de 7,5 %, D-06),
  vezes o multiplicador do detalhe (elementos igualados) e as repetições do pavimento. Sem detalhe, sem aço: o
  número diz «detalhado até agora». O detalhe de pilar vale a prumada inteira e fica na linha «Pilares (prumadas)».
- Taxas como as do TQS: divididas pela área do pavimento (projeção em planta das peças) e pelo volume de concreto.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.desenho import quantitativos_planta as qp

GRUPO_DO_DOCUMENTO = {"armadura_pilar": "Pilares", "armadura_viga": "Vigas", "armadura_laje": "Lajes",
                      "armadura_escada": "Escadas", "armadura_fundacao": "Fundações", "armadura_muro": "Muros e cortinas",
                      "armadura_cortina": "Muros e cortinas"}
PRUMADAS = "Pilares (prumadas)"


@dataclass
class ConsumoPavimento:
    nome: str
    repeticoes: int
    area: float                                    # m², todas as repetições
    concreto: dict = field(default_factory=dict)   # grupo → m³ (todas as repetições)
    forma: dict = field(default_factory=dict)      # grupo → m²
    aco: dict = field(default_factory=dict)        # grupo → kg

    @property
    def concreto_total(self) -> float:
        return sum(self.concreto.values())

    @property
    def forma_total(self) -> float:
        return sum(self.forma.values())

    @property
    def aco_total(self) -> float:
        return sum(self.aco.values())


@dataclass
class Consumo:
    pavimentos: list                       # ConsumoPavimento, de cima para baixo
    aco_prumadas: float = 0.0              # kg dos detalhes de pilar (prumada inteira, sem pavimento)
    aco_por_grupo: dict = field(default_factory=dict)

    @property
    def area(self) -> float:
        return sum(p.area for p in self.pavimentos)

    @property
    def concreto(self) -> float:
        return sum(p.concreto_total for p in self.pavimentos)

    @property
    def forma(self) -> float:
        return sum(p.forma_total for p in self.pavimentos)

    @property
    def aco(self) -> float:
        return sum(self.aco_por_grupo.values())

    def concreto_por_grupo(self) -> dict:
        saida: dict = {}
        for p in self.pavimentos:
            for g, v in p.concreto.items():
                saida[g] = saida.get(g, 0.0) + v
        return saida


def _peso_do_documento(doc) -> float:
    from estructo.desenho import relacao_ferros as rf
    from estructo.desenho.relacao_prancha import _multiplicador
    try:
        r = rf.resumo(doc)
    except Exception:                       # noqa: BLE001 (detalhe sem ferros válidos não entra)
        return 0.0
    return sum(r.total_por_aco.values()) * _multiplicador(doc)


def consumo_do_edificio(edificio) -> Consumo:
    quant = qp.quantitativos_do_edificio(edificio)
    pavs = sorted(edificio.pavimentos, key=lambda p: -p.cota)
    por_id = {}
    for pav in pavs:
        q = quant[pav.id]
        n = q.repeticoes
        por_id[pav.id] = ConsumoPavimento(pav.nome, n, q.area * n, {g: c * n for g, _f, c in q.linhas},
                                          {g: f * n for g, f, _c in q.linhas})
    aco_grupo: dict = {}
    prumadas = 0.0
    for doc in getattr(edificio, "documentos", ()):
        g = GRUPO_DO_DOCUMENTO.get(getattr(doc, "tipo", ""))
        if g is None:
            continue
        peso = _peso_do_documento(doc)
        if peso <= 0:
            continue
        pav = por_id.get(getattr(doc, "pavimento_id", "") or "")
        if pav is None and g == "Pilares":
            prumadas += peso
        elif pav is not None:
            peso *= pav.repeticoes
            pav.aco[g] = pav.aco.get(g, 0.0) + peso
        aco_grupo[g] = aco_grupo.get(g, 0.0) + peso
    return Consumo([por_id[p.id] for p in pavs], prumadas, aco_grupo)
