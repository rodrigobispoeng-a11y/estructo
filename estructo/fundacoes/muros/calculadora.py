"""P.12b3: o muro de arrimo isolado da calculadora (Ferramentas › Calculadora › Muro de arrimo), fora do modelo. Sem Qt.

Como a sapata isolada (`fundacoes.sapatas.isolada`, P.12b1), a calculadora não tem cálculo próprio: monta um edifício
provisório com um pavimento «Térreo» na cota 0, o empuxo do aterro e um muro em L de 1 m de linha, não integrado ao
pórtico, e o cálculo é o mesmo do muro lançado (`fundacoes.muros.central.calcular_muro`, motor do MuroCalc: estabilidade
do P.6c8a e dimensionamento do P.6c8b). Assim a calculadora e o modelo não podem divergir. O edifício provisório nunca
entra no projeto.

Unidades internas: m, kN/m³, kPa, MPa (fck), ângulos em rad. O nível d'água entra como altura acima do fundo da base
(`na_acima_do_fundo`), mais natural numa seção isolada; com o topo do muro na cota 0 (DFS 0), a cota absoluta é
`−H + na_acima_do_fundo`, a do `Empuxo.nivel_agua` do motor.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

from estructo.modelo.empuxo import METODOS_EMPUXO
from estructo.modelo.muros import SITUACOES_ETAPA, TIPOLOGIAS_MURO, CamadaAterro


@dataclass
class EtapaIsolada:
    """P.12b7: etapa construtiva da calculadora (a `modelo.muros.EtapaMuro` com o NA medido do fundo da base, como o
    do muro). None = herda da etapa anterior (a primeira, do muro), a regra do `etapas_efetivas`. O muro isolado é
    sempre em balanço (o travamento pela laje só vale no muro integrado), então a etapa não tem esse campo."""
    nome: str
    altura_aterro: float | None = None        # m acima do topo da base, de 0 a H − h
    sobrecarga: float | None = None           # kPa
    na_acima_do_fundo: float | None = None    # m
    situacao: str | None = None               # "Permanente" ou "Transitória" (NBR 8681)


@dataclass
class DadosMuroIsolado:
    """Os padrões são os do `project.new_segment` do MuroCalc (os do `modelo.muros.Muro`) e o solo do exemplo T1 do app
    (γ = 18, φ' = 30°, q = 10 kPa), com a drenagem eficaz do escritório (D-279)."""
    nome: str = "M1"
    tipologia: str = TIPOLOGIAS_MURO[0]       # L-INT (talão sob o aterro) ou L-EXT (divisa)
    altura: float = 3.0                       # H, do fundo da base ao topo do fuste (m)
    espessura_topo: float = 0.20              # m
    espessura_base: float = 0.20              # m (≠ topo: fuste trapezoidal)
    altura_base: float = 0.30                 # h (m)
    largura_base: float = 2.0                 # B (m)
    ponta: float = 0.30                       # a: x da face livre do fuste (m)
    fck: float = 25.0                         # MPa
    cobrimento: float | None = None           # m; None = o da CAA do edifício provisório (padrão do motor)
    metodo: str = METODOS_EMPUXO[0]           # Rankine ou Coulomb
    gama: float = 18.0                        # kN/m³
    gama_sat: float | None = None             # kN/m³; None = critério `muros_gama_sat`
    phi: float = math.radians(30.0)           # rad
    coesao: float = 0.0                       # kPa
    delta: float = math.radians(20.0)         # rad (só no Coulomb)
    sobrecarga: float = 10.0                  # kPa
    inclinacao_aterro: float = 0.0            # rad (β)
    na_acima_do_fundo: float | None = None    # m; None = sem água
    drenagem_eficaz: bool = True              # D-279
    tensao_admissivel: float | None = None    # kPa; None = tensão na base não verificada
    atrito_base: float | None = math.radians(30.0)   # rad, φ' do solo de fundação; None = deslizamento não verificado
    solo_frente: float = 0.0                  # m, do fundo da base
    passivo: bool = False
    # P.12b7: etapas construtivas ([] = uma etapa só, a obra pronta) e camadas do aterro de cima para baixo ([] = aterro
    # homogêneo com γ, φ' e c' acima); as validações são as do modelo (`muros.validar_muro`)
    etapas: list[EtapaIsolada] = field(default_factory=list)
    camadas: list[CamadaAterro] = field(default_factory=list)

    def validar(self) -> None:
        for nome in ("altura", "espessura_topo", "espessura_base", "altura_base", "largura_base", "fck", "gama"):
            if not getattr(self, nome) > 0:
                raise ValueError(f"{nome} deve ser positivo")
        if self.tipologia not in TIPOLOGIAS_MURO:
            raise ValueError(f"tipologia {self.tipologia!r} desconhecida")
        if self.metodo not in METODOS_EMPUXO:
            raise ValueError(f"método de empuxo {self.metodo!r} desconhecido")
        if self.altura_base >= self.altura:
            raise ValueError("a altura da base (h) precisa ser menor que H")
        if self.ponta < 0 or self.ponta + self.espessura_base > self.largura_base + 1e-9:
            raise ValueError("o fuste precisa caber na base (0 ≤ a e a + t_base ≤ B)")
        if self.na_acima_do_fundo is not None and self.na_acima_do_fundo < 0:
            raise ValueError("o nível d'água acima do fundo não pode ser negativo")
        if self.solo_frente < 0 or self.solo_frente > self.altura:
            raise ValueError("a altura do solo à frente vai de 0 a H")
        for e in self.etapas:
            if not e.nome.strip():
                raise ValueError("toda etapa precisa de nome")
            if e.altura_aterro is not None and not 0 <= e.altura_aterro <= self.altura - self.altura_base + 1e-9:
                raise ValueError(f"etapa {e.nome}: a altura do aterro vai de 0 a H − h")
            if e.na_acima_do_fundo is not None and e.na_acima_do_fundo < 0:
                raise ValueError(f"etapa {e.nome}: o nível d'água acima do fundo não pode ser negativo")
            if e.situacao is not None and e.situacao not in SITUACOES_ETAPA:
                raise ValueError(f"etapa {e.nome}: situação {e.situacao!r} desconhecida")
        if len({e.nome for e in self.etapas}) != len(self.etapas):
            raise ValueError("os nomes das etapas se repetem")

    def para_dict(self) -> dict:
        return asdict(self)


def modelo(d: DadosMuroIsolado):
    """(edifício provisório, id do pavimento, muro) da calculadora. ValueError com o motivo."""
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo import muros as mu
    from estructo.modelo.empuxo import Empuxo
    d.validar()
    ed = Edificio("Calculadora", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    H = float(d.altura)
    na = None if d.na_acima_do_fundo is None else -H + float(d.na_acima_do_fundo)   # topo na cota 0 (DFS 0)
    ed.empuxo = Empuxo(metodo=d.metodo, gama=float(d.gama), gama_sat=d.gama_sat, phi=float(d.phi),
                       coesao=float(d.coesao), delta=float(d.delta), sobrecarga=float(d.sobrecarga), nivel_agua=na)
    m = mu.Muro(d.nome or "M1", pontos=[(0.0, 0.0), (1.0, 0.0)], tipologia=d.tipologia, altura=H,
                espessura_topo=float(d.espessura_topo), espessura_base=float(d.espessura_base),
                altura_base=float(d.altura_base), largura_base=float(d.largura_base), ponta=float(d.ponta),
                integrado=False, fck=float(d.fck),
                cobrimento=None if d.cobrimento is None else float(d.cobrimento),
                tensao_admissivel=None if d.tensao_admissivel is None else float(d.tensao_admissivel),
                atrito_base=None if d.atrito_base is None else float(d.atrito_base),
                inclinacao_aterro=float(d.inclinacao_aterro), solo_frente=float(d.solo_frente),
                passivo=bool(d.passivo), drenagem_eficaz=bool(d.drenagem_eficaz),
                etapas=[mu.EtapaMuro(e.nome, True, altura_aterro=e.altura_aterro, sobrecarga=e.sobrecarga,
                                     nivel_agua=None if e.na_acima_do_fundo is None
                                     else -H + float(e.na_acima_do_fundo), situacao=e.situacao)
                        for e in d.etapas],
                camadas=[mu.CamadaAterro(**asdict(c)) for c in d.camadas])
    erros = [p.mensagem for p in mu.validar_etapas(m, "muro") + mu.validar_camadas(m, "muro") if p.severidade == "erro"]
    if erros:
        raise ValueError(erros[0])
    ed.pavimentos[0].muros.append(m)
    return ed, ed.pavimentos[0].id, m


def calcular(d: DadosMuroIsolado, criterios=()):
    """(edifício, pavimento, muro, ResultadoMuro) com os critérios dados (os do projeto aberto ou os padrões)."""
    from estructo.fundacoes.muros import central as mc
    from estructo.modelo import Projeto
    ed, pav_id, m = modelo(d)
    projeto = Projeto(edificios=[ed], criterios=list(criterios))
    return ed, pav_id, m, mc.calcular_muro(projeto, ed, m)
