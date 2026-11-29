"""Consumo de materiais do edifício para o Resumo estrutural (pedido do Eng. Rodrigo, 28/11/2026: «no resumo
estrutural mostre gráficos com o consumo, taxa de armadura etc.»). Modelo do conteúdo: o «Resumo do consumo e taxas»
do resumo estrutural do TQS (privado/REF-RESUMO), sem copiar o leiaute.

- Concreto e fôrma: `desenho.quantitativos_planta` (os mesmos números da planta de fôrmas), vezes as repetições.
- Aço: o peso dos ferros dos detalhes de armadura do edifício (`relacao_ferros.resumo`, com as perdas de 7,5 %, D-06),
  vezes o multiplicador do detalhe (elementos igualados) e as repetições do pavimento. Sem detalhe, sem aço: o
  número diz «detalhado até agora». O detalhe de pilar vale a prumada inteira e fica na linha «Pilares (prumadas)».
- Taxas como as do TQS: divididas pela área do pavimento (projeção em planta das peças) e pelo volume de concreto.
- Cordoalhas de protensão (R.6, 29/11/2026): as linhas da tabela de protensão gravadas no detalhe da viga protendida
  (`aplicacao["protensao"]["tabela"]`, `protensao.tabela.LinhaCabo`), vezes o multiplicador do detalhe e as repetições;
  peso = comprimento total × massa linear, com os 4 % do resumo de protensão do TQS (`protensao.tabela.resumo`).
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
    tipo: str = ""                                 # tipo do pavimento (Tipo, Térreo, Cobertura…)
    aco_por_bitola: dict = field(default_factory=dict)   # bitola (texto, «6.3») → kg
    cordoalha: float = 0.0                         # kg de cordoalhas (peso + 4 %), todas as repetições
    fck: float = 0.0                               # MPa, vigas, lajes e fundações da planta (`fck_do_pavimento`)
    fck_pilares: float = 0.0                       # MPa, pilares que nascem na planta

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
    aco_por_bitola: dict = field(default_factory=dict)   # bitola em mm (texto, «6.3») → kg
    cordoalhas: list = field(default_factory=list)       # LinhaCordoalha, por tipo e diâmetro

    @property
    def cordoalha(self) -> float:
        """kg de cordoalhas para a compra (peso + 4 %)."""
        return sum(c.peso_acrescido for c in self.cordoalhas)

    def concreto_por_fck(self) -> dict:
        """fck (MPa) → m³. Pilares com o fck dos pilares da planta; o resto com o da planta (hipótese: a viga
        protendida isolada, com o fck dos protendidos, conta com o da planta)."""
        saida: dict = {}
        for p in self.pavimentos:
            for g, v in p.concreto.items():
                f = p.fck_pilares if g == "Pilares" else p.fck
                saida[f] = saida.get(f, 0.0) + v
        return dict(sorted(saida.items()))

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


def _bitolas_do_documento(doc) -> dict:
    """kg por bitola do detalhe (linhas do resumo de aço, com as perdas), vezes o multiplicador."""
    from estructo.desenho import relacao_ferros as rf
    from estructo.desenho.relacao_prancha import _multiplicador
    try:
        r = rf.resumo(doc)
        m = _multiplicador(doc)
    except Exception:                       # noqa: BLE001
        return {}
    saida: dict = {}
    for ln in r.linhas:
        saida[ln.bitola] = saida.get(ln.bitola, 0.0) + ln.peso_kgf * m
    return saida


@dataclass
class LinhaCordoalha:
    """Uma linha do resumo de cordoalhas do edifício: um tipo e um diâmetro."""
    tipo: str                  # «CP190 RB · monocordoalha não aderente»
    diametro: float            # mm
    massa_linear: float        # kgf/m
    comprimento: float = 0.0   # m, todas as cordoalhas
    ativas: int = 0
    passivas: int = 0

    @property
    def peso(self) -> float:   # kg
        return self.comprimento * self.massa_linear

    @property
    def peso_acrescido(self) -> float:   # kg, com os 4 % do resumo de protensão
        from estructo.protensao.tabela import ACRESCIMO_PESO
        return self.peso * (1.0 + ACRESCIMO_PESO)


TIPO_CORDOALHA = "CP190 RB · monocordoalha não aderente"   # o aço e o tipo da tabela de protensão (W.6)


def _cordoalhas_do_documento(doc) -> list:
    """As linhas da tabela de protensão do detalhe (viga protendida), com o multiplicador (vigas iguais)."""
    info = (getattr(doc, "aplicacao", None) or {}).get("protensao") or {}
    if not info.get("tabela"):
        return []
    from estructo.desenho.relacao_prancha import _multiplicador
    from estructo.protensao.tabela import linhas_de_dicts
    try:
        linhas = linhas_de_dicts(info["tabela"])
        m = _multiplicador(doc)
    except (TypeError, ValueError):          # tabela gravada por versão antiga: não entra
        return []
    tipo = info.get("tipo_cordoalha") or TIPO_CORDOALHA
    return [(tipo, l, m) for l in linhas]


def ordenar_bitolas(bitolas) -> list[str]:
    return sorted(bitolas, key=lambda b: float(b))


# ------------------------------------------------------------------------------------------------ custo
@dataclass(frozen=True)
class Precos:
    concreto: float          # R$/m³
    forma: float             # R$/m²
    aco: float               # R$/kg
    cordoalha: float = 0.0   # R$/kg de cordoalha (peso + 4 %), colocada e protendida, com as ancoragens


def precos_do_projeto(projeto, edificio) -> Precos:
    """Os preços dos critérios «Custo estimado» (escritório ou edifício; padrão = hipótese de partida)."""
    from estructo import criterios as cr
    sob = getattr(projeto, "criterios", ()) or ()
    norma = getattr(edificio, "norma", "")
    v = lambda k: float(cr.valor_efetivo(k, sob, norma, edificio=getattr(edificio, "id", None)).valor)  # noqa: E731
    return Precos(v("custo_concreto"), v("custo_forma"), v("custo_aco"), v("custo_cordoalha"))


def custo(concreto: float, forma: float, aco: float, precos: Precos, cordoalha: float = 0.0) -> dict:
    """R$ por material: volume × preço do m³, área × preço do m², peso × preço do kg; as cordoalhas (kg com os 4 %)
    só entram quando o edifício tem protensão."""
    saida = {"Concreto": concreto * precos.concreto, "Fôrmas": forma * precos.forma, "Aço": aco * precos.aco}
    if cordoalha > 0:
        saida["Cordoalhas"] = cordoalha * precos.cordoalha
    return saida


COR_CUSTO = {"Concreto": "#9BB3CF", "Fôrmas": "#C08A2E", "Aço": "#3B6EA8", "Cordoalhas": "#1E7F78"}


def consumo_do_edificio(edificio) -> Consumo:
    quant = qp.quantitativos_do_edificio(edificio)
    pavs = sorted(edificio.pavimentos, key=lambda p: -p.cota)
    por_id = {}
    for pav in pavs:
        q = quant[pav.id]
        n = q.repeticoes
        por_id[pav.id] = ConsumoPavimento(pav.nome, n, q.area * n, {g: c * n for g, _f, c in q.linhas},
                                          {g: f * n for g, f, _c in q.linhas}, tipo=getattr(pav, "tipo", ""),
                                          fck=_fck(edificio, pav, False), fck_pilares=_fck(edificio, pav, True))
    aco_grupo: dict = {}
    bitolas: dict = {}
    prumadas = 0.0
    cordoalhas: dict = {}
    for doc in getattr(edificio, "documentos", ()):
        pav = por_id.get(getattr(doc, "pavimento_id", "") or "")
        for tipo, l, m in _cordoalhas_do_documento(doc):
            vezes = m * (pav.repeticoes if pav is not None else 1)
            c = cordoalhas.setdefault((tipo, l.diametro, l.massa_linear),
                                      LinhaCordoalha(tipo, l.diametro, l.massa_linear))
            c.comprimento += l.total * vezes
            c.ativas += l.ativas * vezes
            c.passivas += l.passivas * vezes
            if pav is not None:
                pav.cordoalha += LinhaCordoalha(tipo, l.diametro, l.massa_linear, l.total * vezes).peso_acrescido
        g = GRUPO_DO_DOCUMENTO.get(getattr(doc, "tipo", ""))
        if g is None:
            continue
        peso = _peso_do_documento(doc)
        if peso <= 0:
            continue
        pav = por_id.get(getattr(doc, "pavimento_id", "") or "")
        vezes = 1
        if pav is None and g == "Pilares":
            prumadas += peso
        elif pav is not None:
            vezes = pav.repeticoes
            peso *= vezes
            pav.aco[g] = pav.aco.get(g, 0.0) + peso
        aco_grupo[g] = aco_grupo.get(g, 0.0) + peso
        for b, kg in _bitolas_do_documento(doc).items():
            bitolas[b] = bitolas.get(b, 0.0) + kg * vezes
            if pav is not None:
                pav.aco_por_bitola[b] = pav.aco_por_bitola.get(b, 0.0) + kg * vezes
    return Consumo([por_id[p.id] for p in pavs], prumadas, aco_grupo, bitolas,
                   [cordoalhas[k] for k in sorted(cordoalhas, key=lambda k: (k[0], k[1]))])


def _fck(edificio, pav, pilares: bool) -> float:
    try:
        return float(edificio.fck_do_pavimento(pav, pilares=pilares))
    except (AttributeError, TypeError, ValueError):     # modelo sem fck (teste ou edifício antigo)
        return 0.0
