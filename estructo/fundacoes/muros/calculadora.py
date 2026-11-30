"""P.12b3: o muro de arrimo isolado da calculadora (Ferramentas › Calculadora › Muro de arrimo), fora do modelo. Sem Qt.

Como a sapata isolada (`fundacoes.sapatas.isolada`, P.12b1), a calculadora não tem cálculo próprio: monta um edifício
provisório com um pavimento «Térreo» na cota 0, o empuxo do aterro e um muro em L de 1 m de linha, não integrado ao
pórtico, e o cálculo é o mesmo do muro lançado (`fundacoes.muros.central.calcular_muro`, motor do MuroCalc: estabilidade
do P.6c8a e dimensionamento do P.6c8b). Assim a calculadora e o modelo não podem divergir. O edifício provisório nunca
entra no projeto.

P.12b9: o muro sobre estacas em binário (`DadosMuroIsolado.estacas`) vai ao mesmo cálculo do muro lançado com estacas
(P.6c10: binário e bloco do MuroCalc). A capacidade admissível à compressão de cada estaca é informada (projeto
geotécnico) ou sai da sondagem pelo motor do FundaCalc (o mesmo da calculadora de estaca, `fundacoes.estacas.calculadora`),
com o topo da estaca no fundo da base. Pela sondagem, a tração admissível é a menor entre a do motor do muro (70 % da
compressão, D-219) e a do FundaCalc pelo atrito lateral (`resultado`, D-894, hipótese conservadora).

Unidades internas: m, kN, kN/m³, kPa, MPa (fck), ângulos em rad. O nível d'água entra como altura acima do fundo da base
(`na_acima_do_fundo`), mais natural numa seção isolada; com o topo do muro na cota 0 (DFS 0), a cota absoluta é
`−H + na_acima_do_fundo`, a do `Empuxo.nivel_agua` do motor.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

from estructo.fundacoes.estacas import calculadora as ce
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.modelo.empuxo import METODOS_EMPUXO
from estructo.modelo.muros import SITUACOES_ETAPA, TIPOLOGIAS_MURO, CamadaAterro

# P.12b9: tipos do FundaCalc que o muro sobre estacas aceita → o tipo do muro (`modelo.muros.TIPOS_ESTACA_MURO`, o do
# desenho). Strauss, Franki e a pré-moldada quadrada não existem no muro do MuroCalc.
TIPOS_ESTACA = {pm.HELICE: "Hélice contínua", pm.ESC_SECO: "Escavada", pm.ESC_FLUIDO: "Escavada", pm.RAIZ: "Raiz",
                pm.PM_CIRCULAR: "Pré-moldada"}
CAPACIDADE_INFORMADA, CAPACIDADE_SONDAGEM = "Informada (projeto geotécnico)", "Pela sondagem (FundaCalc)"
CAPACIDADES = (CAPACIDADE_INFORMADA, CAPACIDADE_SONDAGEM)
TRACAO_SONDAGEM = "Estacas — tração pela sondagem (FundaCalc)"


def _sondagem_padrao():
    p = ce.DadosEstacaIsolada()
    return p.camadas, p.spt


@dataclass
class EstacasIsoladas:
    """P.12b9: as estacas em binário do muro isolado (`modelo.muros.EstacasMuro`), com o tipo do FundaCalc. Padrões: os
    do muro (hélice Ø30 a cada 2 m) com 5 m de comprimento, para a sondagem padrão (a do exemplo do FundaCalc, até 8 m)
    alcançar a ponta. `compressao` e `horizontal`: capacidades ADMISSÍVEIS por estaca (kN), None = não informada; pela
    sondagem a compressão é a Padm do FundaCalc e `compressao` não entra. `arrasamento`, `nivel_agua`: profundidades
    (m) na sondagem do topo da estaca (o fundo da base) e do NA; a ponta fica em `arrasamento + comprimento`."""
    tipo: str = pm.HELICE
    diametro: float = 0.30
    espacamento: float = 2.0
    comprimento: float = 5.0
    capacidade: str = CAPACIDADE_INFORMADA
    compressao: float | None = None
    horizontal: float | None = None
    arrasamento: float = 0.0
    nivel_agua: float | None = None
    camadas: list = field(default_factory=lambda: list(_sondagem_padrao()[0]))
    spt: list = field(default_factory=lambda: list(_sondagem_padrao()[1]))

    def validar(self) -> None:
        if self.tipo not in TIPOS_ESTACA:
            raise ValueError(f"tipo de estaca {self.tipo!r} fora dos tipos do muro sobre estacas")
        if self.capacidade not in CAPACIDADES:
            raise ValueError(f"capacidade {self.capacidade!r} desconhecida")
        for nome in ("diametro", "espacamento", "comprimento"):
            if not getattr(self, nome) > 0:
                raise ValueError(f"{nome} da estaca deve ser positivo")
        if self.arrasamento < 0:
            raise ValueError("a profundidade do arrasamento não pode ser negativa")

    @property
    def pela_sondagem(self) -> bool:
        return self.capacidade == CAPACIDADE_SONDAGEM

    def dados_fundacalc(self) -> ce.DadosEstacaIsolada:
        """A entrada da calculadora de estaca (FundaCalc): topo no arrasamento, ponta L abaixo, sem armadura (a
        carga estrutural sai do concreto simples, a favor da segurança)."""
        return ce.DadosEstacaIsolada(nome="Estaca do muro", tipo=self.tipo, diametro=float(self.diametro),
                                     ponta=float(self.arrasamento) + float(self.comprimento),
                                     topo=float(self.arrasamento), nivel_agua=self.nivel_agua,
                                     camadas=list(self.camadas), spt=list(self.spt))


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
    # P.12b9: None = fundação direta (σadm e φ' da base); com estacas a base vira bloco sobre o binário e σadm não entra
    estacas: EstacasIsoladas | None = None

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
        if self.estacas is not None:
            self.estacas.validar()

    def para_dict(self) -> dict:
        return asdict(self)


def capacidade(d: DadosMuroIsolado, par: pm.Parametros | None = None):
    """P.12b9: o resultado do FundaCalc da estaca do muro (`fundacalc.calculo.Resultado`), ou None sem estacas ou com a
    capacidade informada. ValueError com o motivo (sondagem curta, tipo, Ø)."""
    if d.estacas is None or not d.estacas.pela_sondagem:
        return None
    d.estacas.validar()
    try:
        return ce.calcular(d.estacas.dados_fundacalc(), par)
    except ValueError as erro:
        raise ValueError(f"estaca pela sondagem: {erro}") from erro


def _estacas_do_muro(e: EstacasIsoladas, fc):
    from estructo.modelo import muros as mu
    comp = float(fc.padm_final) if fc is not None else (None if e.compressao is None else float(e.compressao))
    return mu.EstacasMuro(tipo=TIPOS_ESTACA[e.tipo], diametro=float(e.diametro), espacamento=float(e.espacamento),
                          comprimento=float(e.comprimento), compressao=comp,
                          horizontal=None if e.horizontal is None else float(e.horizontal))


def modelo(d: DadosMuroIsolado, fc=None):
    """(edifício provisório, id do pavimento, muro) da calculadora. ValueError com o motivo. `fc`: o resultado do
    FundaCalc já calculado (`capacidade`); None = calcula aqui quando a capacidade é pela sondagem."""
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
    if d.estacas is not None:
        if fc is None:
            fc = capacidade(d)
        m.estacas = _estacas_do_muro(d.estacas, fc)
        m.tensao_admissivel = None              # a base é bloco sobre o binário: σadm não entra (P.6c10)
    erros = [p.mensagem for p in mu.validar_etapas(m, "muro") + mu.validar_camadas(m, "muro")
             + mu.validar_estacas(m, "muro") if p.severidade == "erro"]
    if erros:
        raise ValueError(erros[0])
    ed.pavimentos[0].muros.append(m)
    return ed, ed.pavimentos[0].id, m


def _check_tracao(etapa, fc) -> dict:
    """A tração por estaca do binário (a maior das duas linhas, o motor do muro) contra a tração admissível do FundaCalc."""
    from estructo.fundacoes.muros import estabilidade as es
    t = max((float(c["valor"] or 0.0) for c in etapa.checks
             if str(c["verificacao"]).startswith("Estacas — tração (")), default=0.0)
    lim = float(fc.tracao.padm)
    ok = t <= lim + 1e-9
    if t <= 0.0:
        det = "Sem tração nas estacas na combinação característica."
    else:
        det = (f"T = {t:.2f} kN {'≤' if ok else '>'} Padm,tração = {lim:.2f} kN do FundaCalc ({fc.tracao.criterio})"
               .replace(".", ","))
    return dict(verificacao=TRACAO_SONDAGEM, estado=es.ATENDE if ok else es.NAO_ATENDE, valor=t, limite=lim,
                detalhe=det, fonte="NBR 6122:2022 (tração pelo atrito lateral, FundaCalc); hipótese conservadora D-894",
                aproveitamento=t / lim if lim > 0 else None, combinacao="característica", por_combinacao={},
                memoria=[det])


def hipotese_sondagem(fc) -> str:
    n = lambda v: f"{v:.2f}".replace(".", ",")      # noqa: E731
    return (f"estacas pela sondagem (motor do FundaCalc, a calculadora de estaca): topo no fundo da base, ponta a "
            f"{n(fc.estaca.ponta)} m de profundidade na sondagem; compressão admissível Padm = {n(fc.padm_final)} kN "
            f"({fc.governante}); tração admissível a menor entre 70 % da compressão (D-219) e a do FundaCalc, "
            f"{n(fc.tracao.padm)} kN (D-894)")


def resultado(projeto, edificio, muro, fc=None):
    """O `ResultadoMuro` do muro da calculadora: o mesmo `central.calcular_muro` do muro lançado e, com a capacidade
    pela sondagem (`fc`), a tração das estacas também contra a do FundaCalc (D-894) em cada etapa."""
    from dataclasses import replace

    from estructo.fundacoes.muros import central as mc
    from estructo.fundacoes.muros import estabilidade as es
    r = mc.calcular_muro(projeto, edificio, muro)
    if fc is None or r.erro is not None:
        return r
    etapas = []
    for et in r.estabilidade.etapas:
        checks = (*et.checks, _check_tracao(et, fc))
        etapas.append(replace(et, checks=checks, estado=es.me.pior_estado(c["estado"] for c in checks)))
    est = replace(r.estabilidade, etapas=tuple(etapas), hipoteses=(*r.estabilidade.hipoteses, hipotese_sondagem(fc)))
    return replace(r, estabilidade=est)


def calcular(d: DadosMuroIsolado, criterios=()):
    """(edifício, pavimento, muro, ResultadoMuro) com os critérios dados (os do projeto aberto ou os padrões)."""
    from estructo.modelo import Projeto
    fc = capacidade(d)
    ed, pav_id, m = modelo(d, fc)
    projeto = Projeto(edificios=[ed], criterios=list(criterios))
    return ed, pav_id, m, resultado(projeto, ed, m, fc)
