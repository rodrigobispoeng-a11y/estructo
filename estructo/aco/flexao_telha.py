"""AS.9v: a telha de aço à flexão entre as terças e entre as longarinas (D-4130). Sem Qt; kN e m por metro de largura, tensões em MPa.

Em cima, a seção da onda e a telha contínua, que servem a um caso avulso; embaixo, as telhas do edifício, com o vento do último processamento (`fixadores_telha.do_portico`).
NBR 14762:2010: larguras efetivas (9.2.2), escoamento da seção efetiva (9.8.2.1), cortante (9.8.3 e 9.8.4), flecha com a inércia efetiva (9.8.5) e esmagamento da alma (Anexo D)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from functools import lru_cache

import numpy as np

from estructo.aco import fixadores_telha as ft
from estructo.aco import laje_mista as lm
from estructo.aco.materiais import E, GAMA_A1
from estructo.aco.secoes import secao
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import produtos_fechamento as pr

FY = 230.0                                  # MPa: o menor que a NBR 14513 aceita em telha de 0,40 mm ou mais
GAMA_CONCENTRADA = 1.35                     # Anexo D
EXTREMIDADE, INTERNA = (4.0, 0.25, 0.68, 0.04), (19.5, 0.13, 0.13, 0.04)     # α, αr, αc, αh da Tabela D.4: mesa conectada, uma mesa carregada
RAIO = 5.0                                  # ri/t: o maior da força de extremidade; o catálogo não dá o raio
SOMA_M_R = 1.25                             # EN 1993-1-3:2006, 6.1.11, momento junto da reação; a NBR não traz
PESSOA = 1.2                                # kN (NBR 15575-5), numa tábua da largura da telha
FLECHA = {cj.COBRIR: 120, cj.REVESTIR: 180}                      # o que os catálogos usam; as normas de aço só tratam da terça e da longarina
PSI = {"q": (0.8, 0.7), "v": (0.6, 0.3)}    # NBR 8800:2024, Tabela 2: ψ0 e ψ1, coberturas e vento
PONTA = 0.01                                # m: menos que isto de balanço é a própria ponta
BALANCO_NO_CATALOGO = 3.0                   # o vão que a tabela do fabricante cobre para um balanço de 1 (D-4130)
PASSO = 0.05                                # m, do vão aconselhado
NO_VAO, NO_APOIO, CORTANTE, ALMA, COM_REACAO, PISAR, DEFORMA, CATALOGO = (
    "Momento no vão", "Momento no apoio", "Momento com cortante", "Esmagamento da onda no apoio", "Momento com a reação", "Pessoa sobre uma tábua", "Flecha", "Carga do catálogo")
PASSA = 1.0 + 1e-9
DESCE, SOBE = "Contra o apoio", "Sucção"


# --- a seção da onda ------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Onda:
    """m. Na senoide, crista zero."""
    altura: float
    passo: float
    crista: float = 0.0
    rampa: float = 0.0

    @property
    def vale(self) -> float:
        return self.passo - self.crista - 2 * self.rampa

    @property
    def alma(self) -> float:
        return math.hypot(self.altura, self.rampa)


# As medidas do catálogo da Tuper (TPR 40, 25 e 17), sem os frisos do vale, a favor da segurança. As de `produtos_fechamento` são as do desenho.
# A 17/995 é a da Isoeste, com a mesma onda. As de `pr.PELO_CATALOGO` ficam fora: passam dos limites das fórmulas ou não têm inércia de catálogo com que conferir (D-3761).
ONDAS = {"Trapezoidal 40/980": Onda(0.040, 0.196, 0.032, 0.0305), "Trapezoidal 25/1020": Onda(0.025, 0.170, 0.025, 0.015), "Ondulada 17/980": Onda(0.017, 0.0765),
         "Ondulada 17/995": Onda(0.017, 0.0765)}


@dataclass(frozen=True)
class Secao:
    inercia: float                          # m⁴/m
    modulo: float                           # m³/m, na fibra mais solicitada
    area: float                             # m²/m


@lru_cache(maxsize=4096)
def efetiva(o: Onda, t: float, tensao: float, vale_comprimido: bool) -> Secao:
    """A seção que trabalha quando a fibra mais solicitada está em `tensao` (9.2.2.1); com tensão zero, a inteira."""
    if not o.crista:
        return _senoide(o, t)
    perto, longe = (o.vale, o.crista) if vale_comprimido else (o.crista, o.vale)
    h, a = o.altura, o.alma
    y = h / 2                                                    # da mesa comprimida à linha neutra
    for _ in range(200):
        s = tensao * min(1.0, y / (h - y))                       # na mesa comprimida; a outra pode escoar antes
        partes = [(_larga(perto, t, 4.0, s), 0.0, 0.0), (longe, h, 0.0)]                                    # (comprimento, posição do meio, altura que ele ocupa)
        psi = -(h - y) / y
        cheia = _larga(a, t, 4 + 2 * (1 - psi) + 2 * (1 - psi) ** 3, s)
        b1 = cheia / (3 - psi)                                   # Tabela 5, casos c e d
        b2 = cheia / 2 if psi <= -0.236 else cheia - b1
        comprimida = a * y / h
        sen = h / a
        if b1 + b2 >= comprimida:
            partes += [(a, h / 2, h)] * 2
        else:
            resto = a - comprimida + b2                          # da linha neutra para a tração, e b2 junto dela
            partes += [(b1, b1 * sen / 2, b1 * sen)] * 2 + [(resto, h - resto * sen / 2, resto * sen)] * 2
        area = sum(b for b, _y, _h in partes)
        novo = sum(b * z for b, z, _h in partes) / area
        if abs(novo - y) < 1e-9:
            break
        y = novo
    inercia = sum(b * ((z - y) ** 2 + dz * dz / 12) for b, z, dz in partes) * t / o.passo
    return Secao(inercia, inercia / max(y, h - y), area * t / o.passo)


def _larga(b: float, t: float, k: float, tensao: float) -> float:
    """9.2.2.1: a largura efetiva de um elemento apoiado nas duas bordas."""
    lam = b / t / (0.95 * math.sqrt(k * E / tensao)) if tensao > 0 else 0.0
    return b if lam <= 0.673 else b * (1 - 0.22 / lam) / lam


def _senoide(o: Onda, t: float) -> Secao:
    """Inteira: no raio menor da onda a tensão crítica do cilindro, 0,6·E·t/R, passa de dez vezes o escoamento."""
    x = np.linspace(0.0, o.passo, 721)
    y = (o.altura - t) / 2 * np.sin(2 * np.pi * x / o.passo)
    ds = np.hypot(np.diff(x), np.diff(y))
    inercia = float((ds * (y[1:] ** 2 + y[1:] * y[:-1] + y[:-1] ** 2) / 3).sum()) * t / o.passo
    return Secao(inercia, inercia / (o.altura / 2), float(ds.sum()) * t / o.passo)


def momento(o: Onda, t: float, vale_comprimido: bool) -> float:
    """kN·m/m, 9.8.2.1."""
    return efetiva(o, t, FY, vale_comprimido).modulo * FY * 1e3 / GAMA_A1


def cortante(o: Onda, t: float) -> float:
    """kN/m, 9.8.3 com kv = 5, a componente vertical das duas almas de cada onda."""
    if not o.crista:
        return math.inf
    e, raiz = o.alma / t, math.sqrt(5 * E / FY)
    v = 0.6 * FY * o.alma * t if e <= 1.08 * raiz else 0.65 * t * t * math.sqrt(5 * FY * E) if e <= 1.4 * raiz else 0.905 * E * 5 * t ** 3 / o.alma
    return v * 1e3 / GAMA_A1 * 2 / o.passo * o.altura / o.alma


def esmagamento(o: Onda, t: float, apoio: float, interna: bool) -> float:
    """kN/m, Anexo D, com a mesa do apoio de largura `apoio` (m)."""
    if not o.crista:
        return math.inf
    alfa, ar, ac, ah = INTERNA if interna else EXTREMIDADE
    c = min(max(apoio, 0.020), 200 * t, 2 * o.alma)
    f = alfa * t * t * FY * (o.altura / o.alma) * (1 - ar * math.sqrt(RAIO)) * (1 + ac * math.sqrt(c / t)) * (1 - ah * math.sqrt(o.alma / t))
    return f * 1e3 / GAMA_CONCENTRADA * 2 / o.passo


# --- uma telha ------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Cargas:
    """kN/m² perpendiculares à telha. As de vento são as de cálculo, já com `gama_v`."""
    peso: float = 0.0
    peso_menor: float = 0.0                 # o da água mais inclinada, que alivia a sucção
    sobrecarga: float = 0.0
    dentro: float = 0.0
    fora: float = 0.0
    caso_dentro: str = ""
    caso_fora: str = ""
    gama_g: float = 1.5
    gama_q: float = 1.5
    gama_v: float = 1.4


@dataclass(frozen=True)
class Telha:
    """Uma chapa: o comprimento e os apoios, em m a partir da ponta de baixo."""
    comprimento: float
    apoios: tuple[float, ...]
    larguras: tuple[float, ...]             # m, da mesa de cada apoio

    @property
    def balanco(self) -> float:
        return max(self.apoios[0], self.comprimento - self.apoios[-1])

    def vezes(self, k: float) -> Telha:
        """Os vãos multiplicados por `k`; os balanços ficam."""
        a = self.apoios
        novos = tuple(round(a[0] + (x - a[0]) * k, 6) for x in a)
        return Telha(round(novos[-1] + self.comprimento - a[-1], 6), novos, self.larguras)

    def sem_balanco(self, presa: bool) -> Telha:
        """Com um apoio em cada ponta, ou cortada nos apoios extremos."""
        a, fim = self.apoios, self.comprimento
        if not presa:
            return Telha(round(a[-1] - a[0], 6), tuple(round(x - a[0], 6) for x in a), self.larguras)
        antes, depois = a[0] > PONTA, fim - a[-1] > PONTA
        return Telha(fim, (*((0.0,) if antes else ()), *a, *((fim,) if depois else ())), (*((0.0,) if antes else ()), *self.larguras, *((0.0,) if depois else ())))


@dataclass(frozen=True)
class Item:
    nome: str
    sentido: str
    caso: str
    solicitante: float
    limite: float
    unidade: str
    norma: str
    vao: float                              # m; no balanço, o comprimento dele
    balanco: bool = False
    face: str = ""

    @property
    def aproveitamento(self) -> float:
        return self.solicitante / self.limite


def combinacoes(c: Cargas, ultima: bool) -> list[tuple[str, str, float, float]]:
    """[(sentido, ações, carga em todos os vãos, carga só nos que pioram)], kN/m²; no serviço, as raras."""
    k = 0 if ultima else 1
    g, q, wd, wf = c.gama_g * c.peso, c.gama_q * c.sobrecarga, c.dentro, c.fora
    if not ultima:
        g, q, wd, wf = c.peso, c.sobrecarga, wd / c.gama_v, wf / c.gama_v
    saida = []
    if q > 0:
        saida.append((DESCE, "Peso e sobrecarga", g, q))
    if wd > 0:
        saida.append((DESCE, " + ".join([*(["Peso"] if g else []), *(["sobrecarga reduzida"] if q else []), c.caso_dentro]), g + wd, PSI["q"][k] * q))
        if q > 0:
            saida.append((DESCE, f"Peso + sobrecarga + {c.caso_dentro} reduzido", g + PSI["v"][k] * wd, q))
    if wf > c.peso_menor:
        saida.append((SOBE, c.caso_fora, wf - c.peso_menor, 0.0))
    return saida


def verificar(o: Onda, e: float, telha: Telha, c: Cargas, limite: int, util: float = 0.0) -> list[Item]:
    """O pior de cada verificação. `e`: a espessura nominal; `util`: a largura da tábua em que se pisa, ou zero na parede."""
    t, piores = e - ft.ZINCO, {}
    v = lm._continua(telha.comprimento, telha.apoios, 1.0)                                                          # noqa: SLF001
    md = {crista: momento(o, t, not crista) for crista in (True, False)}                   # pela mesa comprimida
    vd = cortante(o, t)
    rd = [esmagamento(o, t, larga, min(a, telha.comprimento - a) > 1.5 * o.alma) for a, larga in zip(telha.apoios, telha.larguras)]
    livre = np.array([b <= telha.apoios[0] + 1e-6 or a >= telha.apoios[-1] - 1e-6 for a, b in v.vaos])
    vaos = np.array([b - a for a, b in v.vaos])
    dos_nos = np.arange(len(v.x))

    def lados(n: int) -> list[int]:
        return sorted({min(max(k, 0), len(vaos) - 1) for k in ((n - 1) // lm.PARTES, n // lm.PARTES)})

    def anotar(nome: str, sentido: str, caso: str, sd, limites, unidade: str, norma: str, nos=dos_nos) -> None:
        sd, limites = np.asarray(sd, float), np.broadcast_to(np.asarray(limites, float), np.shape(sd))
        i = int(np.argmax(sd / limites))
        if sd[i] <= 1e-9 or not math.isfinite(limites[i]):
            return
        k = max(lados(int(nos[i])), key=lambda j: (livre[j], vaos[j]))                      # no último apoio, o momento é o do balanço
        novo = Item(nome, sentido, caso, float(sd[i]), float(limites[i]), unidade, norma, round(float(vaos[k]), 3), bool(livre[k]))
        if (nome, sentido) not in piores or novo.aproveitamento > piores[nome, sentido].aproveitamento:
            piores[nome, sentido] = novo

    def os_que_pioram(r, sinal: float):
        return np.maximum(sinal * r, 0.0).sum(axis=-1)

    for sentido, caso, todos, alguns in combinacoes(c, True):
        s = 1.0 if sentido == DESCE else -1.0
        tudo = s * v.momento.sum(axis=1) * todos
        barriga = np.maximum(tudo + alguns * os_que_pioram(v.momento, 1.0), 0.0)            # comprime a crista
        costas = np.maximum(-tudo + alguns * os_que_pioram(v.momento, -1.0), 0.0)
        no_vao, no_apoio = ((barriga, md[True]), (costas, md[False]))[:: int(s)]
        anotar(NO_VAO, sentido, caso, *no_vao, "kN·m/m", "9.8.2.1")
        anotar(NO_APOIO, sentido, caso, *no_apoio, "kN·m/m", "9.8.2.1")
        razao = np.maximum(barriga / md[True], costas / md[False])
        if math.isfinite(vd):
            corte = np.max([(sinal * v.cortante.sum(axis=2) * todos + alguns * os_que_pioram(v.cortante, sinal)).max(axis=0) for sinal in (1.0, -1.0)], axis=0)
            anotar(CORTANTE, sentido, caso, razao ** 2 + (corte / vd) ** 2, 1.0, "", "9.8.3 e 9.8.4")
        if sentido == DESCE:                                     # na sucção quem segura é o parafuso (AS.9t)
            r = np.maximum(v.reacoes.sum(axis=1) * todos + alguns * os_que_pioram(v.reacoes, 1.0), 0.0)
            nos = np.array(v.apoios)
            anotar(ALMA, sentido, caso, r, rd, "kN/m", "Anexo D", nos)
            if math.isfinite(rd[0]):
                anotar(COM_REACAO, sentido, caso, razao[nos] + r / np.array(rd), SOMA_M_R, "", "EN 1993-1-3, 6.1.11", nos)
    if util:
        g, p = c.gama_g * c.peso * v.momento.sum(axis=1), c.gama_q * PESSOA / util
        for crista, sinal in ((True, 1.0), (False, -1.0)):
            anotar(PISAR, DESCE, "Peso e pessoa", np.maximum(sinal * g + p * np.maximum(sinal * v.linha, 0.0).max(axis=1), 0.0), md[crista], "kN·m/m", "9.8.2.1")
    limites = np.array([min((2 if livre[k] else 1) * vaos[k] for k in lados(int(n))) for n in dos_nos]) * 1000 / limite
    for sentido, caso, todos, alguns in combinacoes(c, False):
        tudo = v.momento.sum(axis=1) * todos
        m = max(float(np.abs(tudo).max()), float((tudo + alguns * os_que_pioram(v.momento, 1.0)).max()), float((-tudo + alguns * os_que_pioram(v.momento, -1.0)).max()))
        w = np.max([sinal * v.flechas.sum(axis=1) * todos + alguns * os_que_pioram(v.flechas, sinal) for sinal in (1.0, -1.0)], axis=0)
        anotar(DEFORMA, sentido, caso, np.maximum(w, 0.0) * 1000 / (E * 1e3 * inercia_de_servico(o, t, m)), limites, "mm", "9.8.5")
    return list(piores.values())


def inercia_de_servico(o: Onda, t: float, m: float) -> float:
    """m⁴/m, 9.8.5: a efetiva na tensão que `m` (kN·m/m) dá, com o pior dos dois lados comprimido."""
    saida = []
    for vale in (True, False):
        s = 0.0
        for _ in range(30):
            x = efetiva(o, t, round(s, 3), vale)
            novo = min(FY, m / x.modulo / 1e3)
            if abs(novo - s) < 0.01:
                break
            s = novo
        saida.append(x.inercia)
    return min(saida)


# --- as telhas do edifício ------------------------------------------------------------------------------------------
@dataclass
class DaTelha:
    macro_id: str
    nome: str
    produto: str
    itens: list[Item] = field(default_factory=list)              # do mais ao menos solicitado
    sem_verificar: list[str] = field(default_factory=list)
    espessura: str = ""                     # a mais fina do produto que passa, quando a da macro não passa
    vao: float = 0.0                        # m, o maior que passa com a espessura da macro e os balanços como estão
    sem_balanco: bool = False               # basta o apoio na ponta, ou a telha sem o balanço
    vao_sem_balanco: float = 0.0            # m, o maior que passa se, além disso, os apoios se aproximam
    na_parede: bool = False
    com_translucida: bool = False

    @property
    def situacao(self) -> str:
        if any(x.aproveitamento > PASSA for x in self.itens):
            return ft.NAO_ATENDE
        return ft.INCOMPLETA if self.sem_verificar else ft.ATENDE

    def conselho(self) -> str:
        """Só o que a conta confirmou que atende."""
        ruins = [x for x in self.itens if x.aproveitamento > PASSA]
        partes, saidas = [], []
        ponta = "ponha um apoio na ponta da telha" if self.na_parede else "corte o balanço da telha"
        presa = "; se ela já é presa ali, marque em «Pontas da telha»" if self.na_parede else ""
        if any(x.nome != CATALOGO for x in ruins):
            if self.espessura:
                saidas.append(f"passe para a telha de {self.espessura}")
            if self.vao:
                saidas.append(f"aproxime os apoios para {self.vao:.2f} m".replace(".", ","))
            if self.sem_balanco:
                saidas.append(ponta + presa)
            elif self.vao_sem_balanco and not self.vao:
                saidas.append(f"{ponta} e aproxime os apoios para {self.vao_sem_balanco:.2f} m".replace(".", ",") + presa)
            pior = next(x for x in ruins if x.nome != CATALOGO)
            partes.append(" ou ".join(saidas) or (f"{ponta}, " if pior.balanco else "") + "aproxime os apoios e use uma telha mais resistente")
        for x in ruins:
            if x.nome == CATALOGO:
                outra = "diminua o balanço" if x.balanco else "aproxime os apoios"
                partes.append(f"{outra} ou use uma telha {'translúcida ' if self.com_translucida else ''}que aguente mais")
        return "; e ".join(partes)


@dataclass(frozen=True)
class Fatores:
    """γ da permanente e da variável no último processamento."""
    gama_g: float = 1.5
    gama_q: float = 1.5


def resultados(edificio, vento: dict[str, ft.NaBarra] | None, fatores: Fatores = Fatores()) -> list[DaTelha]:
    """Uma por macro de telhas ou de parede. `vento`: o de `fixadores_telha.do_portico`, no último processamento."""
    return [_da_macro(edificio, c, vento or {}, fatores) for c in edificio.conjuntos_metalicos if c.tipo in ft.ONDE]


def _da_macro(edificio, c, vento, fatores: Fatores) -> DaTelha:
    parede = c.tipo == cj.REVESTIR
    try:
        v = cj.conferir(c.tipo, c.parametros)
        p = fc.paginar(edificio, c)
    except cj.ConjuntoInvalido as erro:
        return DaTelha(c.id, c.nome, "", sem_verificar=[str(erro)], na_parede=parede)
    r = DaTelha(c.id, c.nome, f"{p.produto.nome}, {p.variante.nome}", na_parede=parede)
    if p.produto.linha not in (pr.TELHA, pr.TERMICA):
        r.sem_verificar.append("a resistência deste produto é a do catálogo do fabricante")
        return r
    maximo = min(v["comprimento"] or p.produto.comprimento, p.produto.comprimento)
    barras = ft.barras_da_telha(edificio, c)
    linhas = [ft.linhas_da_face(edificio, c, f, barras, maximo, v["recobrimento"]) for f in p.faces]
    pressoes, sem_vento, sem_faixa = ft.pressoes(p.faces, linhas, barras, vento)
    q = 0.0 if parede else max((cj.conferir(m.tipo, m.parametros)["variavel"] for m in fc.macros_de_apoio(edificio, c)), default=0.0)
    onda, casos, soltas = ONDAS.get(p.produto.nome) if p.produto.linha == pr.TELHA else None, [], set()
    do_catalogo = None
    for k, f in enumerate(p.faces):
        repetida = _alto_repetido(edificio, f) if parede else None
        dela = [x for x in pressoes if x.face == k and x.linha != repetida]
        dentro, fora = (max((getattr(x, lado) for x in dela), key=lambda x: x[1], default=("", 0.0)) for lado in ("dentro", "fora"))
        planos = np.hypot(*(np.diff(f._p, axis=0)[:, :2]).T) / np.diff(f.s) if not parede else np.zeros(1)                      # noqa: SLF001
        plana, ingreme = float(planos.max()), float(planos.min())
        cargas = Cargas(p.peso * plana, p.peso * ingreme, q * plana ** 2, dentro[1], fora[1], dentro[0], fora[0], fatores.gama_g, fatores.gama_q,
                        next(iter(vento.values())).gama if vento else 1.4)
        luz = replace(cargas, peso=p.prfv.peso * pr.KN * plana, peso_menor=p.prfv.peso * pr.KN * ingreme) if p.prfv and onda else cargas
        chapas, presas = [], v["pontas"] if parede else cj.PONTAS_LIVRES
        for chapa in p.chapas:
            if chapa.face == k and chapa.comprimento >= fc.MENOR_CHAPA:
                telha = _chapa(chapa, linhas[k], f, presas)
                chapas.append((chapa.translucida, telha))
                if len(telha.apoios) < 2:
                    soltas.add(f.nome)
        unicas = {t for de_luz, t in chapas if not de_luz and len(t.apoios) > 1}
        casos += [(f.nome, t, cargas) for t in sorted(unicas, key=lambda t: (t.comprimento, t.apoios, t.larguras))]
        if v["telha_carga"] and (onda is None or p.prfv):
            do_catalogo = max(filter(None, (do_catalogo, _pelo_catalogo(f.nome, luz, [t for de_luz, t in chapas if de_luz or onda is None], v["telha_carga"]))),
                              key=lambda x: x.aproveitamento, default=None)
    util = 0.0 if parede else p.produto.util
    r.com_translucida = bool(p.prfv) and onda is not None
    if onda is not None:
        r.itens = _juntar(onda, p.variante.e, casos, FLECHA[c.tipo], util)
        if any(x.aproveitamento > PASSA for x in r.itens):
            def passa(e, quais):
                return all(x.aproveitamento <= PASSA for x in _juntar(onda, e, quais, FLECHA[c.tipo], util))
            r.espessura = next((x.nome for x in sorted(p.produto.variantes, key=lambda x: x.e) if x.e > p.variante.e and passa(x.e, casos)), "")
            r.vao = _maior_vao(passa, p.variante.e, casos)
            if any(t.balanco > PONTA for _f, t, _c in casos):
                outros = [(f, t.sem_balanco(parede), x) for f, t, x in casos]
                r.sem_balanco = passa(p.variante.e, outros)
                r.vao_sem_balanco = 0.0 if r.sem_balanco or r.vao else _maior_vao(passa, p.variante.e, outros)
    if not v["telha_carga"]:
        if onda is None:
            r.sem_verificar.append(f"falta a carga que a telha{' termoacústica' if p.produto.linha == pr.TERMICA else ''} aguenta neste vão, do catálogo do fabricante")
        elif p.prfv:
            r.sem_verificar.append("falta a carga que a telha translúcida aguenta neste vão, do catálogo do fabricante; a conta é só a da telha de aço")
    r.itens = sorted([*r.itens, *([do_catalogo] if do_catalogo else [])], key=lambda x: (-round(x.aproveitamento, 6), x.nome, x.sentido))
    if sem_vento and not vento:
        r.sem_verificar.append("sem vento no último processamento")
    elif sem_vento:
        nomes = sorted(sem_vento)
        r.sem_verificar.append(f"sem vento no último processamento em {', '.join(nomes[:6])}{f' e mais {len(nomes) - 6}' if len(nomes) > 6 else ''}")
    if sem_faixa:
        r.sem_verificar.append(f"pressão do vento não deduzida em {', '.join(sorted(sem_faixa))}")
    if soltas:
        r.sem_verificar.append(f"chapa com menos de dois apoios em {', '.join(sorted(soltas))}")
    return r


def _alto_repetido(edificio, f) -> int | None:
    """A linha do alto da parede, se a carga da de baixo dela vem toda do último pavimento, com a mesma pressão. O vento dá à do alto a carga até a barra da cobertura, a telha acaba
    antes, e a pressão deduzida dela sai maior que a da parede (`fixadores_telha.linhas_da_face`: nos parafusos fica assim, a favor da segurança)."""
    if f.vaos or len(f.apoios) < 2:
        return None
    cotas = sorted(i.cota for i in edificio.instancias())
    antes = f.apoios[-3] if len(f.apoios) > 2 else f.regiao.bounds[1]
    de, linha, fim = (float(f.no_espaco(0.0, s, 0.0)[2]) for s in ((antes + f.apoios[-2]) / 2, f.apoios[-1], f.regiao.bounds[3]))
    mesmo = fim <= cotas[-1] + 0.05 and not any(de + 1e-3 < z < linha for z in cotas)
    return len(f.apoios) - 1 if mesmo else None


def _chapa(chapa, linhas, f, presas: str) -> Telha:
    """A chapa com os apoios que ela alcança. A borda de um vão a menos de 50 cm da terça ou longarina só fecha um tramo curto, que não entra na conta."""
    ts, ss = zip(*chapa.contorno)
    a, b, t = min(ss), max(ss), (min(ts) + max(ts)) / 2
    firmes, mesas = {}, {}                                   # cota → a linha e a mesa do apoio
    for x in linhas:
        if x.ordem and a - 1e-6 <= x.s <= b + 1e-6:
            dela = [_mesa(perfil) for de, ate, perfil in x.perfis if de < max(ts) + 0.05 and ate > min(ts) - 0.05]
            if dela or not x.perfis:                         # a linha sem barra nenhuma já sai no aviso dos parafusos
                firmes[x.s], mesas[x.s] = x, min(dela, default=0.0)
    for x in linhas:
        if x.ordem or not x.t[0] - 1e-6 <= t <= x.t[1] + 1e-6 or not a - 1e-6 <= x.s <= b + 1e-6:
            continue
        if all(abs(x.s - s) >= ft.CURTO for s in firmes):
            firmes[x.s], mesas[x.s] = x, min((_mesa(perfil) for _de, _ate, perfil in x.perfis), default=0.0)
        elif x.alem > PONTA:                                 # AS.9z3: a telha passa da borda até o vão poligonal, em balanço
            continue
        elif firmes and not min(firmes) < x.s < max(firmes):
            a, b = (max(a, min(firmes)), b) if x.s < min(firmes) else (a, min(b, max(firmes)))
    if presas in (cj.NO_PE, cj.PE_E_ALTO) and abs(a - f.regiao.bounds[1]) < 1e-3:
        mesas.setdefault(a, 0.0)
    if presas == cj.PE_E_ALTO and abs(b - f.regiao.bounds[3]) < 1e-3:
        mesas.setdefault(b, 0.0)
    compr, apoios = round(b - a, 3), {}
    for s, mesa in mesas.items():
        onde = round(min(max(s - a, 0.0), compr), 3)
        onde = 0.0 if onde < PONTA else compr if compr - onde < PONTA else onde
        apoios[onde] = max(mesa, apoios.get(onde, 0.0))
    return Telha(compr, tuple(sorted(apoios)), tuple(apoios[s] for s in sorted(apoios)))


@lru_cache(maxsize=512)
def _mesa(perfil: str) -> float:
    return secao(perfil).b


def _pelo_catalogo(face: str, c: Cargas, telhas, admissivel: float) -> Item | None:
    """Termoacústica e translúcida: a maior carga de serviço, sem o peso dela, contra a que o catálogo dá para o vão. O balanço `a` vale por um vão de 3·a: acima do maior vão,
    a carga do catálogo cai com o cubo da razão, como na flecha."""
    cargas = [(s, caso, todos + alguns - (c.peso if s == DESCE else 0.0)) for s, caso, todos, alguns in combinacoes(c, False)]
    vao = max((b - a for t in telhas for a, b in zip(t.apoios, t.apoios[1:])), default=0.0)
    if not cargas or not vao:
        return None
    sentido, caso, q = max(cargas, key=lambda x: x[2])
    balanco = max(t.balanco for t in telhas if len(t.apoios) > 1)
    if BALANCO_NO_CATALOGO * balanco > vao:
        return Item(CATALOGO, sentido, caso, q, admissivel * (vao / BALANCO_NO_CATALOGO / balanco) ** 3, "kN/m²", "Catálogo", balanco, True, face)
    return Item(CATALOGO, sentido, caso, q, admissivel, "kN/m²", "Catálogo", vao, face=face)


def _juntar(onda, e: float, casos, limite: int, util: float) -> list[Item]:
    piores: dict[tuple[str, str], Item] = {}
    for face, telha, cargas in casos:
        for x in verificar(onda, e, telha, cargas, limite, util):
            if (x.nome, x.sentido) not in piores or x.aproveitamento > piores[x.nome, x.sentido].aproveitamento + 1e-9:
                piores[x.nome, x.sentido] = replace(x, face=face)
    return list(piores.values())


def _maior_vao(passa, e: float, casos) -> float:
    """m, múltiplo de 5 cm: todos os vãos diminuídos na mesma proporção. Zero: nem com um terço do vão."""
    maior = max(b - a for _f, t, _c in casos for a, b in zip(t.apoios, t.apoios[1:]))
    n0, n1 = 0, math.ceil(maior / PASSO)
    while n1 - n0 > 1:
        n = (n0 + n1) // 2
        k = n * PASSO / maior
        n0, n1 = (n, n1) if passa(e, [(f, t.vezes(k), c) for f, t, c in casos]) else (n0, n)
    return n0 * PASSO if n0 * PASSO >= maior / 3 else 0.0
