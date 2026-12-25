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

import logging
from dataclasses import dataclass, field

from estructo.desenho import quantitativos_planta as qp

GRUPO_DO_DOCUMENTO = {"armadura_pilar": "Pilares", "armadura_consolo": "Pilares", "armadura_calice": "Fundações", "armadura_viga": "Vigas", "armadura_laje": "Lajes",
                      "armadura_escada": "Escadas", "armadura_fundacao": "Fundações", "armadura_muro": "Muros e cortinas",
                      "armadura_cortina": "Muros e cortinas"}

_log = logging.getLogger(__name__)


class ErroAcoDoDetalhe(ValueError):
    """O resumo de aço de um detalhe não pôde ser montado (D1 da revisão de 10/12/2026: antes virava 0 kg calado)."""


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
    aco_grupo_bitola: dict = field(default_factory=dict)  # grupo → {bitola → kg} (tabela por piso, como o RESDES)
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
    # D1 (revisão de 10/12/2026): detalhes cujo aço não entrou na soma, «nome: motivo». O resumo de materiais mostra
    # a lista: o total de aço é menor que o real enquanto ela não estiver vazia.
    detalhes_fora: list = field(default_factory=list)

    @property
    def cordoalha(self) -> float:
        """kg de cordoalhas para a compra (peso + 4 %)."""
        return sum(c.peso_acrescido for c in self.cordoalhas)

    @property
    def ancoragens(self) -> tuple[int, int]:
        """(ativas, passivas) do edifício."""
        return sum(c.ativas for c in self.cordoalhas), sum(c.passivas for c in self.cordoalhas)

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


def _resumo_do_documento(doc):
    """(resumo de aço, multiplicador) do detalhe. Falha → `ErroAcoDoDetalhe` com o motivo; quem soma registra o
    detalhe em `Consumo.detalhes_fora` em vez de contar 0 kg calado."""
    from estructo.desenho import relacao_ferros as rf
    from estructo.desenho.relacao_prancha import _multiplicador
    try:
        aco = doc.aplicacao.get("aco") if getattr(doc, "tipo", "") in ("armadura_consolo", "armadura_calice") else None
        if aco:                             # P.12e1c2: o desenho do consolo não tem ferros inteligentes, só a lista deles
            from estructo.desenho import ferros as fe
            return fe.resumo_aco([fe.Posicao(doc.nome, k, *x) for k, x in enumerate(aco, 1)], fe.PERDAS_PADRAO), _multiplicador(doc)
        return rf.resumo(doc), _multiplicador(doc)
    except Exception as erro:               # noqa: BLE001 (qualquer defeito do detalhe vira aviso, nunca 0 kg calado)
        raise ErroAcoDoDetalhe(f"{type(erro).__name__}: {erro}") from erro


def _peso_do_documento(doc) -> float:
    """kg do detalhe (com as perdas), vezes o multiplicador. Levanta `ErroAcoDoDetalhe`."""
    r, m = _resumo_do_documento(doc)
    return sum(r.total_por_aco.values()) * m


def _bitolas_do_documento(doc) -> dict:
    """kg por bitola do detalhe (linhas do resumo de aço, com as perdas), vezes o multiplicador. Levanta
    `ErroAcoDoDetalhe`."""
    r, m = _resumo_do_documento(doc)
    saida: dict = {}
    for ln in r.linhas:
        saida[ln.bitola] = saida.get(ln.bitola, 0.0) + ln.peso_kgf * m
    return saida


def _nome_do_detalhe(doc) -> str:
    from estructo.desenho.relacao_ferros import nome_do_elemento
    try:
        nome = nome_do_elemento(doc)
    except Exception:                       # noqa: BLE001 (só o rótulo do aviso)
        nome = ""
    return nome or str(getattr(doc, "id", "") or "(sem nome)")


def _detalhe_fora(fora: list, doc, erro: Exception) -> None:
    texto = f"{_nome_do_detalhe(doc)}: {erro}"
    _log.warning("aço do detalhe fora do consumo: %s", texto)
    fora.append(texto)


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
    cordoalha: float = 0.0   # R$/kg de cordoalha (peso + 4 %), como o «Aço de protensão» dos preços do TQS
    ancoragem_ativa: float = 0.0     # R$ por ancoragem ativa (unidade, como no TQS)
    ancoragem_passiva: float = 0.0   # R$ por ancoragem passiva
    forma_nervura: float = 0.0       # R$ por fôrma ou enchimento de nervura (R.8); 0 = sem preço


def precos_do_projeto(projeto, edificio) -> Precos:
    """Os preços dos critérios «Custo estimado» (escritório ou edifício; padrão = hipótese de partida)."""
    from estructo import criterios as cr
    sob = getattr(projeto, "criterios", ()) or ()
    norma = getattr(edificio, "norma", "")
    v = lambda k: float(cr.valor_efetivo(k, sob, norma, edificio=getattr(edificio, "id", None)).valor)  # noqa: E731
    return Precos(v("custo_concreto"), v("custo_forma"), v("custo_aco"), v("custo_cordoalha"),
                  v("custo_ancoragem_ativa"), v("custo_ancoragem_passiva"), v("custo_forma_nervura"))


def custo(concreto: float, forma: float, aco: float, precos: Precos, cordoalha: float = 0.0, ativas: int = 0,
          passivas: int = 0, nervuras: int = 0) -> dict:
    """R$ por material: volume × preço do m³, área × preço do m², peso × preço do kg; com protensão, as cordoalhas
    (kg com os 4 %) e as ancoragens (por unidade, ativas e passivas, como nos preços cadastrados do TQS); com o preço
    da fôrma de nervura cadastrado, as `nervuras` (unidades)."""
    saida = {"Concreto": concreto * precos.concreto, "Fôrmas": forma * precos.forma, "Aço": aco * precos.aco}
    if cordoalha > 0:
        saida["Cordoalhas"] = cordoalha * precos.cordoalha
    if ativas or passivas:
        saida["Ancoragens"] = ativas * precos.ancoragem_ativa + passivas * precos.ancoragem_passiva
    if nervuras and precos.forma_nervura > 0:
        saida["Fôrmas de nervuras"] = nervuras * precos.forma_nervura
    return saida


# ------------------------------------------------------------------------------------------------ carbono (R.6c)
@dataclass(frozen=True)
class FatoresCarbono:
    """Fatores de carbono incorporado A1–A3 (critérios «Carbono incorporado»; padrão = hipótese D-1130)."""
    concreto_ate_c32: float      # kgCO2e/m³, fck ≤ 32 MPa
    concreto_acima_c32: float    # kgCO2e/m³, fck > 32 MPa
    aco: float                   # kgCO2e/kg
    cordoalha: float             # kgCO2e/kg

    def concreto(self, fck: float) -> float:
        return self.concreto_ate_c32 if fck <= 32.0 + 1e-9 else self.concreto_acima_c32


def fatores_carbono_do_projeto(projeto, edificio) -> FatoresCarbono:
    from estructo import criterios as cr
    sob = getattr(projeto, "criterios", ()) or ()
    norma = getattr(edificio, "norma", "")
    v = lambda k: float(cr.valor_efetivo(k, sob, norma, edificio=getattr(edificio, "id", None)).valor)  # noqa: E731
    return FatoresCarbono(v("carbono_concreto_ate_c32"), v("carbono_concreto_acima_c32"), v("carbono_aco"),
                          v("carbono_cordoalha"))


@dataclass(frozen=True)
class CarbonoPavimento:
    nome: str
    area: float                  # m²
    concreto: float              # kgCO2e
    aco: float
    cordoalha: float

    @property
    def total(self) -> float:
        return self.concreto + self.aco + self.cordoalha


def carbono(c: "Consumo", f: FatoresCarbono) -> tuple[list, float]:
    """kgCO2e por pavimento (concreto pelo fck de cada grupo: pilares com o dos pilares, o resto com o da planta, como
    `Consumo.concreto_por_fck`; aço e cordoalhas, com as perdas, pelo peso) e o aço das prumadas de pilar à parte."""
    linhas = []
    for p in c.pavimentos:
        conc = sum(v * f.concreto(p.fck_pilares if g == "Pilares" else p.fck) for g, v in p.concreto.items())
        linhas.append(CarbonoPavimento(p.nome + (f" (×{p.repeticoes})" if p.repeticoes > 1 else ""), p.area, conc,
                                       p.aco_total * f.aco, p.cordoalha * f.cordoalha))
    return linhas, c.aco_prumadas * f.aco


COR_CUSTO = {"Concreto": "#9BB3CF", "Fôrmas": "#C08A2E", "Aço": "#3B6EA8", "Cordoalhas": "#1E7F78",
             "Ancoragens": "#7A4FB0", "Fôrmas de nervuras": "#8A9A5B"}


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
    fora: list = []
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
        try:
            peso = _peso_do_documento(doc)
        except ErroAcoDoDetalhe as erro:
            _detalhe_fora(fora, doc, erro)
            continue
        if peso <= 0:
            continue
        try:
            por_bitola = _bitolas_do_documento(doc)
        except ErroAcoDoDetalhe as erro:     # o peso entrou; só a divisão por bitola fica de fora (registrada)
            _log.warning("bitolas do detalhe fora do consumo: %s: %s", _nome_do_detalhe(doc), erro)
            por_bitola = {}
        pav = por_id.get(getattr(doc, "pavimento_id", "") or "")
        vezes = 1
        if pav is None and g == "Pilares":
            prumadas += peso
        elif pav is not None:
            vezes = pav.repeticoes
            peso *= vezes
            pav.aco[g] = pav.aco.get(g, 0.0) + peso
        aco_grupo[g] = aco_grupo.get(g, 0.0) + peso
        for b, kg in por_bitola.items():
            bitolas[b] = bitolas.get(b, 0.0) + kg * vezes
            if pav is not None:
                pav.aco_por_bitola[b] = pav.aco_por_bitola.get(b, 0.0) + kg * vezes
                gb = pav.aco_grupo_bitola.setdefault(g, {})
                gb[b] = gb.get(b, 0.0) + kg * vezes
    return Consumo([por_id[p.id] for p in pavs], prumadas, aco_grupo, bitolas,
                   [cordoalhas[k] for k in sorted(cordoalhas, key=lambda k: (k[0], k[1]))], fora)


def _fck(edificio, pav, pilares: bool) -> float:
    try:
        return float(edificio.fck_do_pavimento(pav, pilares=pilares))
    except (AttributeError, TypeError, ValueError):     # modelo sem fck (teste ou edifício antigo)
        return 0.0


# ------------------------------------------------------------------------------------------------ por elemento (R.6b)
@dataclass
class ConsumoElemento:
    """Materiais de um elemento (pedido do Eng. Rodrigo, 29/11/2026: «e quanto ao resumo de materiais por
    elemento?»), com todas as repetições do pavimento. Pilar: a prumada inteira (soma dos lances)."""
    grupo: str
    nome: str
    pavimento: str             # nome do pavimento; «Prumada» nos pilares
    concreto: float = 0.0      # m³
    forma: float = 0.0         # m²
    aco: float = 0.0           # kg (detalhes gerados, com as perdas)
    cordoalha: float = 0.0     # kg (peso + 4 %)
    detalhado: bool = False    # algum detalhe do elemento entrou

    @property
    def taxa(self) -> float | None:   # kg/m³
        return self.aco / self.concreto if self.aco > 0 and self.concreto > 0 else None


def _nomes_do_modelo(edificio) -> dict:
    """id → nome de todo elemento do modelo (pilares, vigas, lajes, fundações, contenções…)."""
    saida: dict = {}
    for dono in [edificio, *edificio.pavimentos]:
        for valor in vars(dono).values():
            if isinstance(valor, list):
                for x in valor:
                    i, n = getattr(x, "id", None), getattr(x, "nome", None)
                    if isinstance(i, str) and isinstance(n, str):
                        saida.setdefault(i, n)
    return saida


def consumo_por_elemento(edificio) -> list[ConsumoElemento]:
    """Concreto e fôrma de cada elemento (`quantitativos_planta.quantitativos_por_elemento`, vezes as repetições);
    aço e cordoalhas dos detalhes pelo nome do elemento (o detalhe igualado «V1=V2» reparte o peso em partes iguais
    entre os membros). Detalhe sem elemento com esse nome no modelo fica numa linha própria, só com o aço."""
    nomes = _nomes_do_modelo(edificio)
    pavs = {p.id: p for p in edificio.pavimentos}
    ordem = {p.id: k for k, p in enumerate(sorted(edificio.pavimentos, key=lambda p: -p.cota))}
    linhas: dict = {}
    for q in qp.quantitativos_por_elemento(edificio):
        g = qp.GRUPO_DO_TIPO[q.tipo]
        pav = pavs[q.pavimento_id]
        n = int(getattr(pav, "repeticoes", 1) or 1)
        nome = nomes.get(q.elemento_id, q.elemento_id)
        prumada = q.tipo == "Pilar"                         # o consolo conta com os pilares, mas é da planta dele
        chave = (g, "", nome) if prumada else (g, q.pavimento_id, nome)
        el = linhas.setdefault(chave, ConsumoElemento(g, nome, "Prumada" if prumada else pav.nome))
        el.concreto += q.concreto * n
        el.forma += q.forma * n
    for doc in getattr(edificio, "documentos", ()):
        g = GRUPO_DO_DOCUMENTO.get(getattr(doc, "tipo", ""))
        if g is None:
            continue
        try:
            aco = _peso_do_documento(doc)
        except ErroAcoDoDetalhe as erro:      # o consumo do edifício (`detalhes_fora`) mostra o aviso
            _log.warning("aço do detalhe fora do consumo por peça: %s: %s", _nome_do_detalhe(doc), erro)
            aco = 0.0
        cord = sum(LinhaCordoalha(t, l.diametro, l.massa_linear, l.total * m).peso_acrescido
                   for t, l, m in _cordoalhas_do_documento(doc))
        if aco <= 0 and cord <= 0:
            continue
        pav = pavs.get(getattr(doc, "pavimento_id", "") or "")
        n = int(getattr(pav, "repeticoes", 1) or 1) if pav is not None else 1
        from estructo.desenho.relacao_ferros import nome_do_elemento
        app = getattr(doc, "aplicacao", None) or {}
        do_elemento = nomes.get(app.get("elemento_id")) if app.get("tipo") == "viga_rigidez" else None      # SE.3f2b: soma na sapata
        membros = [x.strip() for x in (do_elemento or nome_do_elemento(doc) or "").split("=") if x.strip()] or ["(sem nome)"]
        for nome in membros:
            if g == "Pilares" and doc.tipo != "armadura_consolo":
                chave = (g, "", nome)
            else:
                chave = (g, pav.id if pav is not None else "", nome)
            el = linhas.get(chave)
            if el is None:
                el = linhas.setdefault(chave, ConsumoElemento(g, nome, pav.nome if pav is not None else
                                                              ("Prumada" if g == "Pilares" else "—")))
            el.aco += aco * n / len(membros)
            el.cordoalha += cord * n / len(membros)
            el.detalhado = True

    def chave_ordem(item):
        (g, pav_id, nome), _el = item
        return (qp.GRUPOS.index(g) if g in qp.GRUPOS else 99, ordem.get(pav_id, -1), _natural(nome))
    return [el for _k, el in sorted(linhas.items(), key=chave_ordem)]


def _natural(nome: str) -> tuple:
    """«V2» antes de «V10»."""
    import re
    return tuple(int(t) if t.isdigit() else t for t in re.split(r"(\d+)", nome))
