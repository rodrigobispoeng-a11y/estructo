"""MET.14k: a viga apoiada em assento no pilar (cantoneira, console ou chapa grossa) e a viga que passa por cima do apoio, no topo do pilar ou sobre outra viga.
Sem Qt. Os eixos são os de `ligacao_tipos`: o meio da altura da viga fica em Z = 0 e a face de baixo dela, em −h/2 (D-3357 a D-3359).

MET.14k2: a viga inclinada leva o assento ou a tampa junto. As medidas em x continuam na horizontal, da face do pilar ou do eixo do apoio, e o que é paralelo à viga
sobe `inclinacao` com x (D-4030). Em cima do apoio podem se encontrar duas vigas, cada uma com os parafusos do lado dela (D-4031).

A viga só se apoia: a força passa por contato, e os parafusos a seguram no lugar. Os esforços valem no ponto de apoio de `apoio_x`, onde o momento de quem é
biapoiado é nulo, e não na face do pilar."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.aco.ligacao_mef import Ligacao, LigacaoInvalida, Peca, Solda
from estructo.aco.ligacao_tipos import X, Y, Z

CANTONEIRA, CONSOLE, CHAPA = "cantoneira", "console", "chapa"
COMO = {CANTONEIRA: "Cantoneira de assento", CONSOLE: "Console de chapas, com nervura", CHAPA: "Chapa grossa soldada no pilar"}
SEM, PARAFUSADA, SOLDADA = "sem", "parafusada", "soldada"
TRAVAS = {PARAFUSADA: "Cantoneira parafusada", SOLDADA: "Cantoneira soldada nas pontas", SEM: "Sem trava em cima"}
ASSENTO, TRAVA = "Cantoneira de assento", "Cantoneira de trava"          # as barras de duas abas
NA_VIGA, NO_PILAR = "Aba na viga", "Aba no pilar"
CHAPA_DO_ASSENTO, NERVURA, MESA_DO_CONSOLE = "Chapa de assento", "Nervura do assento", "Mesa de baixo do console"
TAMPA, CALCO, DA_VIGA, DO_APOIO = "Tampa do pilar", "Calço", "Enrijecedor da viga", "Enrijecedor da viga de apoio"
DO_OUTRO_LADO = ("N'", "Vz'", "My'")                        # da viga que segue: os esforços da outra ponta, depois dos seis
CHAPA_DE_TOPO, PE, NERVURA_DO_PE = "Chapa de topo", "Pé", "Nervura do pé"
PONTA_DA_NERVURA = 0.010                                    # m, da ponta da chapa de assento à da nervura
NO_CONSOLE = 0.8                                            # da projeção: onde o AISC Manual, parte 10, põe a reação no assento enrijecido
LADOS = (-1, "esq."), (1, "dir.")
INCLINACAO_MAXIMA = 30.0                                    # graus: além disso o filete entre o assento e o pilar sai da faixa de 60° a 120° entre as faces
MENOR_NERVURA = 20.0                                        # mm, a altura dela na ponta, por baixo da viga que desce


@dataclass
class Assento:
    """mm. Na cantoneira e no console a espessura é `t_chapa`, os furos na viga são `furos`, (x da face do pilar, y), e os da cantoneira no pilar, `furos_mesa`,
    (y, distância abaixo da viga). No topo do pilar, `t_chapa` é a tampa e, sobre outra viga, o calço, nas medidas `placa_x` e `placa_y`."""
    como: str = CANTONEIRA
    largura: float = 200.0                                  # ao longo da face do pilar
    projecao: float = 101.6                                 # da face do pilar para fora
    altura: float = 101.6                                   # da aba no pilar ou da nervura
    soldada: bool = False                                   # a cantoneira no pilar, pelas duas bordas em pé
    nervura: float = 9.5
    nervuras: int = 1
    entre_nervuras: float = 100.0
    ponta: float = 30.0                                     # altura da nervura na ponta livre
    mesa_baixo: float = 0.0                                 # espessura da chapa que fecha o console por baixo e faz dele um perfil I; 0 = sem
    nas_mesas: bool = False                                 # na alma do pilar: a chapa vai de mesa a mesa e se solda nelas também
    trava: str = PARAFUSADA                                 # a cantoneira na mesa de cima, que segura a viga contra o tombamento
    trava_conta: bool = False                               # se ela leva carga na análise; senão o assento resiste sozinho (D-3358)
    trava_aba: float = 76.2
    trava_t: float = 6.3
    trava_largura: float = 150.0
    trava_furo: float = 45.0                                # da quina à linha dos furos, nas duas abas
    trava_gabarito: float = 90.0
    enrijecedor: float = 0.0                                # espessura das chapas entre as mesas da viga, em cima do apoio; 0 = sem
    enrijecedor_x: float = 0.0                              # da face do pilar; na viga por cima do apoio, dos dois lados do eixo, e 0 = um par só no meio
    inclinacao: float = 0.0                                 # graus com a horizontal, positiva quando a viga sobe ao se afastar do apoio (da esquerda para a direita)
    # a viga por cima do apoio
    segue: bool = True                                      # a viga passa; senão acaba `sobra` além do eixo do apoio
    sobra: float = 150.0
    girado: bool = False                                    # a alma do pilar atravessada, em vez de no plano da alma da viga
    calco: bool = False                                     # a chapa entre as duas vigas
    duas: bool = False                                      # com `segue`: em vez de uma viga que passa, duas que se encontram em cima do apoio
    entre_vigas: float = 10.0                               # entre as pontas delas
    outra: str = ""                                         # o perfil da segunda, do lado esquerdo; vazio = o mesmo
    # as duas em cima do pilar com chapas de topo, parafusadas uma na outra (`furos_mesa`, (y, z)) e soldadas cada uma num pé horizontal, que vai parafusado na tampa.
    # `largura` é a das chapas e dos pés, `altura` a da nervura entre o pé e a mesa da viga, e `nervura` a espessura dela (MET.14i2, D-4035)
    chapas: bool = False
    t_topo: float = 16.0
    t_pe: float = 16.0
    pe: float = 150.0                                       # comprimento de cada pé, do encontro das duas chapas para fora
    sobra_topo: float = 15.0                                # da chapa de topo acima da viga
    inclinacao_outra: float = 0.0                           # graus com a horizontal, da segunda viga: positiva quando ela sobe ao se afastar do apoio


def _do(p: lt.Parametros) -> Assento:
    if p.assento is None or p.assento.como not in COMO or p.assento.trava not in TRAVAS:
        raise LigacaoInvalida("escolha o tipo do assento")
    return p.assento


def _subida(q: Assento) -> tuple[float, float]:
    """(tangente, cosseno) da inclinação."""
    if not abs(q.inclinacao) <= INCLINACAO_MAXIMA:
        raise LigacaoInvalida(f"a inclinação da viga vai até {INCLINACAO_MAXIMA:.0f}°: além disso o filete do assento não vale como solda de ângulo comum")
    a = math.radians(q.inclinacao)
    return math.tan(a), math.cos(a)


def tem_trava(q: Assento) -> bool:
    """A cantoneira de trava tem as abas em esquadro e não encosta na mesa da viga inclinada: ali ela não entra, e a escolha fica para quando a viga volta à horizontal."""
    return q.trava != SEM and not q.inclinacao


def com_chapas(p: lt.Parametros) -> bool:
    """As duas vigas em cima do pilar com chapas de topo, em vez de cada uma apoiada na tampa."""
    q = p.assento
    return p.tipo == lt.SOBRE and p.apoio == lt.NO_TOPO and q is not None and q.segue and q.duas and q.chapas


def outra_viga(p: lt.Parametros) -> lt.Barra:
    """A segunda viga em cima do apoio, com o aço da primeira."""
    nome = p.viga.nome + lt.OUTRO
    return lt.barra_do_perfil(nome, p.assento.outra, p.viga.aco) if p.assento.outra else replace(p.viga, nome=nome)


def meio_do_contato(p: lt.Parametros) -> float:
    """mm do eixo do apoio ao meio do contato de cada uma das duas vigas em cima dele."""
    q, s = p.assento, p.pilar.secao
    alcance = p.placa_x if p.apoio == lt.NO_TOPO or q.calco else 1000 * lt._mesas(s)[0][0]
    return (q.entre_vigas + alcance) / 4


def apoio_x(p: lt.Parametros) -> float:
    """mm da face do pilar ao ponto em que a viga descarrega: 0,8 da projeção no console, como no assento enrijecido do AISC, e o meio do contato nos outros."""
    q = p.assento
    return max(NO_CONSOLE * q.projecao if q.como == CONSOLE else 0.0, (p.folga + q.projecao) / 2)


def altura_abaixo(p: lt.Parametros) -> float:
    """m, até onde o assento desce no pilar, a partir de z = 0."""
    q = p.assento
    c = _subida(q)[1]
    return (p.viga.secao.h / 2 + p.t_chapa / 1000) / c + (q.altura + q.mesa_baixo if q.como == CONSOLE else q.altura if q.como == CANTONEIRA else 0.0) / 1000


def altura_do_enrijecedor(p: lt.Parametros) -> list[tuple[str, float]]:
    """m, o do pilar: na altura da chapa de assento, que é onde a flexão do assento puxa ou empurra a mesa."""
    return [("do assento", -(p.viga.secao.h / 2 + p.t_chapa / 2000) / _subida(p.assento)[1])]


def com_folga(p: lt.Parametros, folga: float) -> lt.Parametros:
    """A viga afastada do pilar até `folga`, com os furos, o assento e o enrijecedor dela juntos; a trava passa à aba comercial em que os furos cabem."""
    d, q = folga - p.folga, p.assento
    furo = q.trava_furo + d
    precisa = q.trava_aba + d if q.trava == SOLDADA else max(q.trava_aba, furo + lig.borda_minima(p.furos.d))
    aba = next((a for a in lt.ABAS_COMERCIAIS if a >= precisa - 0.05), precisa)
    return replace(p, folga=folga, furos=replace(p.furos, posicoes=[(x + d, y) for x, y in p.furos.posicoes]),
                   assento=replace(q, projecao=q.projecao + d, enrijecedor_x=q.enrijecedor_x + d, trava_furo=furo, trava_aba=aba))


# ------------------------------------------------------------------------------------------------ o assento no pilar
def montar_assento(p: lt.Parametros, g: Ligacao) -> None:
    q, s = _do(p), p.viga.secao
    tan, c = _subida(q)
    if tan and q.como == CANTONEIRA:
        raise LigacaoInvalida("a cantoneira tem as abas em esquadro e não acompanha a viga inclinada: use o console ou a chapa grossa")
    face, h = lt._apoiar(p, g), s.h / 2
    alma = p.apoio == lt.ALMA
    if not p.furos.posicoes:
        raise LigacaoInvalida("a viga não tem parafusos no assento: sem eles nada a segura no lugar")
    if q.projecao < p.folga + 40:
        raise LigacaoInvalida(f"a viga se apoia em menos de 40 mm do assento: aumente a projeção dele ou diminua a folga, de {p.folga:.0f} mm")
    lt._caber_entre_as_mesas(p, max(b for b, _ in lt._mesas(s)), "a viga")
    if not (alma and q.nas_mesas and q.como != CANTONEIRA):
        lt._caber_entre_as_mesas(p, q.largura / 1000, "o assento")
    distancia = 1000 * face + apoio_x(p) if p.distancia is None else p.distancia
    r = _Rampa(face, tan, c)
    if tan:                                                 # a ponta fica a prumo, paralela ao pilar
        x0 = face + p.folga / 1000
        _viga(g, p.viga, r, x0, max(face + (q.projecao + 500 * s.h) / 1000, x0 + max(1.1 * s.h, 0.25)), distancia / 1000, p.casos)
    else:
        lt._ponta_da_viga(replace(p, distancia=distancia), g, face + p.folga / 1000, face, face + (q.projecao + 500 * s.h) / 1000)
    mesa = f"{p.viga.nome} mesa inferior"
    if q.como == CANTONEIRA:
        peca = _cantoneira(p, g, ASSENTO, face, -1, q.projecao, q.altura, p.t_chapa, q.largura, min(x for x, _ in p.furos.posicoes),
                           min((v for _, v in p.furos_mesa.posicoes), default=q.altura) if not q.soldada else q.altura)
        if q.soldada:
            for k, txt in ((-1, "esquerda"), (1, "direita")):
                a = (face + p.t_chapa / 2000) * X + k * q.largura / 2000 * Y - (h + p.t_chapa / 1000) * Z
                g.soldas.append(Solda(f"Assento, no pilar, {txt}", f"{NO_PILAR}, assento", lt._no_apoio(p), a, a + (p.t_chapa - q.altura) / 1000 * Z, k * Y, p.solda_mesa, p.fw))
        elif not p.furos_mesa.posicoes:
            raise LigacaoInvalida("a cantoneira de assento não tem parafusos no pilar")
        else:
            lt._parafusos(p.furos_mesa, g, face * X - h * Z, Y, -Z, -X, (f"{NO_PILAR}, assento", lt._no_apoio(p)))
    else:
        peca = _console(p, g, face, r)
    g.contatos.append((mesa, peca))
    lt._parafusos(p.furos, g, face * X + r.z(face, -h) * Z, r.D, Y, -r.n, (mesa, peca))
    if tem_trava(q):
        _por_a_trava(p, g, face)
        if not q.trava_conta:                               # presa só na viga: nada passa por ela ao pilar
            g.sem_carga = (f"{NO_PILAR}, trava",)
    if q.enrijecedor > 0:
        _enrijecer_a_viga(p, g, p.viga, r, face + q.enrijecedor_x / 1000)
    if tan:
        _deitar_os_cordoes(g)


@dataclass(frozen=True)
class _Rampa:
    """O eixo da viga: passa por z = 0 em `x0` e sobe `tan` por metro na horizontal. O que é paralelo a ele fica a uma distância medida na normal."""
    x0: float
    tan: float
    cos: float

    @property
    def D(self) -> np.ndarray:
        """Um metro na horizontal, ao longo da viga."""
        return X + self.tan * Z

    @property
    def u(self) -> np.ndarray:
        return self.cos * self.D

    @property
    def n(self) -> np.ndarray:
        return self.cos * (Z - self.tan * X)

    def eixo(self, x: float) -> np.ndarray:
        return x * X + (x - self.x0) * self.tan * Z

    def z(self, x: float, longe: float) -> float:
        """O z, na vertical de `x`, do plano paralelo à viga a `longe` do eixo dela."""
        return (x - self.x0) * self.tan + longe / self.cos


def _com_cada_canto(pecas: list[Peca], muda) -> list[Peca]:
    return [replace(x, poligonos=[np.array([muda(c) for c in pol]) for pol in x.poligonos]) for x in pecas]


def _viga(g: Ligacao, b: lt.Barra, r: _Rampa, a: float, fim: float, aplicacao: float, casos: dict, sobe: float = 0.0, passa: bool = False) -> None:
    """A viga de `a` a `fim`, com os esforços, nos eixos dela, em x = `aplicacao`. A ponta em `a` é a prumo; a outra, onde a análise a corta, e as duas da que
    passa, em esquadro. `sobe`: do eixo da rampa ao dela, na normal."""
    k, fora = (1 if fim > a else -1), sobe / r.cos * Z
    no_fim = lambda c: c - float((c - r.eixo(c[0]) - fora) @ r.n) * r.tan * r.u if passa or abs(c[0] - fim) < 1e-9 else c  # noqa: E731
    g.pecas += _com_cada_canto(lt.perfil_i(b, r.eixo(a) + fora, r.eixo(fim) + fora, Y, Z / r.cos), no_fim)
    g.extremos.append(lm.Extremo(b.nome, r.eixo(fim) + fora, np.array([k * r.u, k * Y, r.n]), False, r.eixo(aplicacao) + fora, {c: tuple(v[:6]) for c, v in casos.items()}))


def _cantoneira(p: lt.Parametros, g: Ligacao, barra: str, face: float, k: int, aba_x: float, aba_z: float, t: float, larg: float, furo_x: float, furo_z: float) -> str:
    """As duas abas, da quina para fora: `k` = −1 embaixo da viga e +1 em cima. Do encosto ao aperto do parafuso a aba dobra num trecho curto, que vai em faixas à malha.
    Devolve a aba que encosta na viga."""
    if min(aba_x, aba_z) <= 2 * t:
        raise LigacaoInvalida("a aba da cantoneira tem de ser maior que o dobro da espessura")
    onde = "assento" if k < 0 else "trava"
    canto = (face + t / 2000) * X - larg / 2000 * Y + k * (p.viga.secao.h / 2 + t / 2000) * Z
    for nome, v, aba, furo, outra in ((NA_VIGA, X, aba_x, furo_x, f"{p.viga.nome} mesa {'inferior' if k < 0 else 'superior'}"), (NO_PILAR, k * Z, aba_z, furo_z, lt._no_apoio(p))):
        peca = f"{nome}, {onde}"
        g.pecas.append(Peca(peca, lt._faixas(canto, v, larg / 1000 * Y, (furo - t / 2 - 0.75 * p.furos.d) / 1000, (aba - t / 2) / 1000), t / 1000, p.aco_chapa, barra=barra))
        if nome == NO_PILAR or k > 0:
            g.contatos.append((outra, peca))
    return f"{NA_VIGA}, {onde}"


def _console(p: lt.Parametros, g: Ligacao, face: float, r: _Rampa) -> str:
    """A chapa de assento e, no console, a nervura ou as duas embaixo dela e a mesa que o fecha."""
    q, t, no = p.assento, p.t_chapa / 1000, lt._no_apoio(p)
    pilar, w, topo = p.pilar.secao, q.projecao / 1000, -p.viga.secao.h / 2
    pe = p.solda_mesa * math.sqrt(2) / 1000
    em = lambda x, y: x * X + y * Y + r.z(x, topo - t / 2) * Z  # noqa: E731
    de_mesa_a_mesa = q.nas_mesas and p.apoio == lt.ALMA
    if de_mesa_a_mesa:
        (_, ts), (_, ti) = lt._mesas(pilar)
        y0, y1, c = -pilar.h / 2 + ti, pilar.h / 2 - ts, max(p.chanfro / 1000, pilar.raio)
        larg = (y0 + c, y1 - c)
        pol = [(face, y0 + c), (face + c, y0), (face + w, y0), (face + w, y1), (face + c, y1), (face, y1 - c)]
    else:
        y0, y1 = -q.largura / 2000, q.largura / 2000
        larg = (max(y0, -pilar.b / 2), min(y1, pilar.b / 2)) if p.apoio == lt.MESA else (y0, y1)
        pol = [(face, y0), (face + w, y0), (face + w, y1), (face, y1)]
    g.pecas.append(Peca(CHAPA_DO_ASSENTO, [np.array([em(x, y) for x, y in pol])], t, p.aco_chapa))
    lados = [(-1, "por baixo")]
    if q.como == CHAPA:                                     # sem nervura, a flexão da chapa pede o cordão de cima também
        if p.folga / 1000 < pe + 0.001:
            raise LigacaoInvalida(f"a folga entre a viga e o pilar ({p.folga:.0f} mm) não deixa lugar para o cordão de cima do assento, de perna {1000 * pe:.0f} mm: aumente-a")
        lados.append((1, "por cima"))
    for k, txt in lados:
        g.soldas.append(Solda(f"{CHAPA_DO_ASSENTO}, no pilar, {txt}", CHAPA_DO_ASSENTO, no, em(face, larg[0]), em(face, larg[1]), k * Z, p.solda_mesa, p.fw, binario=q.como == CHAPA))
    if de_mesa_a_mesa:
        fim = min(face + w, pilar.b / 2)
        if fim < face + c + 0.020:
            raise LigacaoInvalida("o assento é curto demais para se soldar nas mesas do pilar: aumente a projeção")
        livre = min(-y0, y1) - max(b for b, _ in lt._mesas(p.viga.secao)) / 2 > pe
        for y, mesa in ((y1, lt.MESAS_NA_BASE[0]), (y0, lt.MESAS_NA_BASE[1])):
            for k, txt in lados[:1] + [(1, "por cima")] * livre:
                g.soldas.append(Solda(f"{CHAPA_DO_ASSENTO}, na {mesa}, {txt}", CHAPA_DO_ASSENTO, f"{p.pilar.nome} {mesa}", em(face + c, y), em(fim, y), k * r.n,
                                      p.solda_mesa, p.fw, binario=True))
    if q.como == CONSOLE:
        _nervuras(p, g, face, r, topo - t, w - PONTA_DA_NERVURA, larg)
    return CHAPA_DO_ASSENTO


def _nervuras(p: lt.Parametros, g: Ligacao, face: float, r: _Rampa, longe: float, w: float, larg: tuple[float, float]) -> None:
    """Embaixo da chapa de assento: retas quando o console tem mesa de baixo, com a ponta cortada quando não tem."""
    q, no, H = p.assento, lt._no_apoio(p), p.assento.altura / 1000
    if q.nervuras not in (1, 2):
        raise LigacaoInvalida("o console vai com uma nervura ou duas")
    if q.nervuras == 2 and not q.nervura + 20 <= q.entre_nervuras <= 1000 * (larg[1] - larg[0]) - 4 * p.solda_alma:
        raise LigacaoInvalida("as duas nervuras não cabem no assento com essa distância entre elas")
    z1, z2 = r.z(face, longe), r.z(face + w, longe)        # embaixo da chapa de assento, no pilar e na ponta livre
    livre = H + z2 - z1                                     # a altura na ponta com a borda de baixo na horizontal
    if livre < MENOR_NERVURA / 1000:
        raise LigacaoInvalida(f"a viga desce {1000 * (z1 - z2):.0f} mm até a ponta do assento, e a nervura de {q.altura:.0f} mm acaba antes: aumente a altura dela")
    ponta, pe = min(livre, q.ponta / 1000) if not q.mesa_baixo else livre, min(w, 0.025)
    for k, txt in ((0, ""),) if q.nervuras == 1 else LADOS:
        nome, y = f"{NERVURA} {txt}".strip(), k * q.entre_nervuras / 2000 * Y
        em = lambda x, z: x * X + y + z * Z  # noqa: B023, E731
        pol = [em(face, z1), em(face + w, z2), em(face + w, z2 - ponta), *([em(face + pe, z1 - H)] if ponta < livre - 1e-6 else []), em(face, z1 - H)]
        g.pecas.append(Peca(nome, [np.array(pol)], q.nervura / 1000, p.aco_chapa))
        bordas = [("no pilar", no, em(face, z1 - H), em(face, z1)), ("no assento", CHAPA_DO_ASSENTO, em(face, z1), em(face + w, z2))]
        if q.mesa_baixo:
            bordas.append(("na mesa de baixo", MESA_DO_CONSOLE, em(face, z1 - H), em(face + w, z1 - H)))
        for onde, na, a, b in bordas:
            for lado, qual in ((-1, "esquerda"), (1, "direita")):
                g.soldas.append(Solda(f"{nome}, {onde}, {qual}", nome, na, a, b, lado * Y, p.solda_alma, p.fw))
    if q.mesa_baixo:
        z = (z1 - H - q.mesa_baixo / 2000) * Z
        a, b = face * X + larg[0] * Y + z, face * X + larg[1] * Y + z
        g.pecas.append(Peca(MESA_DO_CONSOLE, [lt._faixa(a, b, q.projecao / 1000 * X)], q.mesa_baixo / 1000, p.aco_chapa))
        g.soldas.append(Solda(f"{MESA_DO_CONSOLE}, no pilar, por baixo", MESA_DO_CONSOLE, no, a, b, -Z, p.solda_mesa, p.fw))


def _por_a_trava(p: lt.Parametros, g: Ligacao, face: float) -> None:
    """A cantoneira da mesa de cima: impede o tombamento da viga e, flexível, deixa-a girar no apoio."""
    q, h, t = p.assento, p.viga.secao.h / 2, p.assento.trava_t / 1000
    lt._caber_entre_as_mesas(p, q.trava_largura / 1000, "a trava")
    furo = q.trava_furo if q.trava == PARAFUSADA else q.trava_aba
    _cantoneira(p, g, TRAVA, face, 1, q.trava_aba, q.trava_aba, q.trava_t, q.trava_largura, furo, furo)
    na_viga, no_pilar, mesa = f"{NA_VIGA}, trava", f"{NO_PILAR}, trava", f"{p.viga.nome} mesa superior"
    if q.trava == PARAFUSADA:
        meio = q.trava_gabarito / 2
        f = replace(p.furos, posicoes=[(q.trava_furo, k * meio) for k in (-1, 1)])
        lt._parafusos(f, g, face * X, X, Y, Z, (mesa, na_viga))
        lt._parafusos(replace(f, posicoes=[(y, x) for x, y in f.posicoes]), g, face * X + h * Z, Y, Z, -X, (no_pilar, lt._no_apoio(p)))
        return
    aba, y = q.trava_aba / 1000, q.trava_largura / 2000 * Y
    for nome, de, na, c, lado in (("na viga", na_viga, mesa, (face + aba) * X + (h + t / 2) * Z, X), ("no pilar", no_pilar, lt._no_apoio(p), (face + t / 2) * X + (h + aba) * Z, Z)):
        g.soldas.append(Solda(f"Trava, {nome}", de, na, c - y, c + y, lado, p.solda_alma, p.fw))


def _enrijecer_a_viga(p: lt.Parametros, g: Ligacao, b: lt.Barra, r: _Rampa, x: float, sufixo: str = "", sobe: float = 0.0) -> None:
    """Duas chapas em `x`, uma de cada lado da alma, a prumo como a reação, soldadas nela e nas duas mesas."""
    s = b.secao
    comeco, fim = (f(float(c[0]) for q in g.pecas if q.barra == b.nome for a in q.poligonos for c in a) for f in (min, max))
    if not comeco + 0.010 <= x <= fim - 0.010:
        raise LigacaoInvalida("o enrijecedor da viga cai fora dela: mude a posição")
    (bs, ts), (bi, ti) = lt._mesas(s)
    for k, txt in LADOS:
        a, c = (x * X + k * s.tw / 2 * Y + r.z(x, sobe + z) * Z for z in (-s.h / 2 + ti, s.h / 2 - ts))
        nomes = [(f"{b.nome} {m}", f"na {m}") for m in ("alma", "mesa superior", "mesa inferior")]
        _por(g, lt._enrijecedor(p, f"{DA_VIGA} {txt}{sufixo}", a, c, k * (min(bs, bi) - s.tw) / 2 * Y, nomes, X, s, p.assento.enrijecedor))


def _por(g: Ligacao, chapa: tuple[Peca, list[Solda]]) -> None:
    g.pecas.append(chapa[0])
    g.soldas += chapa[1]


# ------------------------------------------------------------------------------------------------ a viga por cima do apoio
def montar_sobre(p: lt.Parametros, g: Ligacao) -> None:
    """A viga passa por cima do apoio, ou acaba em cima dele. A força desce por contato; os parafusos levam o arrancamento, o cortante e o momento que o apoio recebe."""
    q, s = _do(p), p.viga.secao
    if not p.furos.posicoes:
        raise LigacaoInvalida("a viga não tem parafusos no apoio: sem eles nada a segura no lugar")
    tan, c = _subida(q)
    if tan and p.apoio != lt.NO_TOPO:
        raise LigacaoInvalida("a viga inclinada sobre outra viga pede um calço em cunha, que a calculadora ainda não tem")
    if q.duas and not q.segue:
        raise LigacaoInvalida("duas vigas em cima do apoio pedem que a viga siga para o outro lado")
    if com_chapas(p):
        _duas_com_chapas(p, g, _Rampa(0.0, tan, c))
        return
    r, vigas = _Rampa(0.0, tan, c), [(1, p.viga)] + ([(-1, outra_viga(p))] if q.duas else [])
    alcance = max((_no_topo if p.apoio == lt.NO_TOPO else _na_outra_viga)(p, g, r, [b for _, b in vigas]), q.enrijecedor_x / 1000)
    fim = lambda b: alcance + max(1.1 * b.secao.h, 0.25)  # noqa: E731
    g.mede_rigidez = False                                  # apoio simples: a viga gira em cima dele
    de_la = {c: (*v[6:9], 0.0, 0.0, 0.0)[:3] for c, v in p.casos.items()}                   # sem eles, o outro lado está descarregado
    de_la = {c: (n, 0.0, vz, 0.0, my, 0.0) for c, (n, vz, my) in de_la.items()}
    if q.duas:
        _as_duas(p, g, r, vigas, fim, de_la)
        _deitar_os_cordoes(g)
        return
    x1 = fim(p.viga)
    x0 = -x1 if q.segue else -q.sobra / 1000
    if not q.segue and q.sobra / 1000 < max(-min(x for x, _ in p.furos.posicoes) / 1000 + lig.borda_minima(p.furos.d) / 1000, 0.0):
        raise LigacaoInvalida("a viga acaba antes dos parafusos do apoio: aumente a sobra dela")
    meio = (p.distancia or 0.0) / 1000
    _viga(g, p.viga, r, x0, x1, meio, p.casos, passa=q.segue)
    if q.segue:
        g.extremos.append(lm.Extremo(p.viga.nome, r.eixo(x0), np.array([-r.u, -Y, r.n]), False, r.eixo(meio), de_la))
    if q.enrijecedor > 0:
        for k, txt in ((0, ""),) if q.enrijecedor_x <= 0 else ((-1, ", par 1"), (1, ", par 2")):
            _enrijecer_a_viga(p, g, p.viga, r, k * q.enrijecedor_x / 1000, txt)
    _deitar_os_cordoes(g)


def _as_duas(p: lt.Parametros, g: Ligacao, r: _Rampa, vigas: list[tuple[int, lt.Barra]], fim, de_la: dict) -> None:
    """As duas vigas que se encontram em cima do apoio, com a face de baixo no mesmo plano. Cada uma descarrega no meio do contato dela."""
    q = p.assento
    ponta, onde = q.entre_vigas / 2000, (meio_do_contato(p) if p.distancia is None else p.distancia) / 1000
    for k, b in vigas:
        minha = [k * x for x, _ in p.furos.posicoes if k * x > 0]
        if not minha:
            raise LigacaoInvalida("cada uma das duas vigas precisa de parafusos no lado dela do apoio")
        if min(minha) < q.entre_vigas / 2 + p.furos.d:
            raise LigacaoInvalida("há parafusos na ponta de uma das duas vigas ou entre elas: afaste as filas do eixo do apoio")
        sobe = (b.secao.h - p.viga.secao.h) / 2
        _viga(g, b, r, k * ponta, k * fim(b), k * onde, p.casos if k > 0 else de_la, sobe)
        if q.enrijecedor > 0:
            if q.enrijecedor_x <= 0:
                raise LigacaoInvalida("com duas vigas o enrijecedor não cabe no eixo do apoio, que fica entre elas: dê a distância dele")
            _enrijecer_a_viga(p, g, b, r, k * q.enrijecedor_x / 1000, "" if k > 0 else lt.OUTRO, sobe)


def _prender_as_vigas(p: lt.Parametros, g: Ligacao, r: _Rampa, vigas: list[lt.Barra], pilha: tuple[str, ...]) -> None:
    """O contato e os parafusos de cada viga com o que está embaixo dela, `pilha`, de cima para baixo."""
    for k, b in enumerate(vigas):
        mesa = f"{b.nome} mesa inferior"
        g.contatos.append((mesa, pilha[0]))
        f = p.furos if len(vigas) == 1 else replace(p.furos, posicoes=[a for a in p.furos.posicoes if (a[0] < 0) is bool(k)])
        lt._parafusos(f, g, r.z(0.0, -p.viga.secao.h / 2) * Z, r.D, Y, -r.n, (mesa, *pilha))
    g.contatos += list(zip(pilha, pilha[1:]))


def _no_topo(p: lt.Parametros, g: Ligacao, r: _Rampa, vigas: list[lt.Barra]) -> float:
    """O pilar que acaba numa tampa soldada em volta dele, na inclinação da viga. Devolve até onde ela vai no eixo da viga, em m."""
    _pilar_com_tampa(p, g, r, -p.viga.secao.h / 2)
    _prender_as_vigas(p, g, r, vigas, (TAMPA,))
    return p.placa_x / 2000


def _pilar_com_tampa(p: lt.Parametros, g: Ligacao, r: _Rampa, h: float) -> None:
    """`h`: do eixo da rampa à face de cima da tampa, na normal."""
    q, s, t = p.assento, p.pilar.secao, p.t_chapa / 1000
    fim = r.z(0.0, h - t)
    a, b = (fim - max(2.0 * s.h, 0.35)) * Z, fim * Z
    alma, larg, mesas = (Y, X, lt.MESAS_NA_BASE) if q.girado else (X, Y, lt.MESAS_DO_PILAR)
    no_corte = lambda c: c + c[0] * r.tan * Z if abs(c[2] - fim) < 1e-9 else c  # noqa: E731
    g.pecas += _com_cada_canto(lt.perfil_i(p.pilar, a, b, larg, alma, mesas), no_corte)
    g.extremos.append(lm.Extremo(p.pilar.nome, a, np.array([-Z, -larg, np.cross(Z, larg)]), True))
    soldas = lt.soldas_de_topo(p, p.pilar, b, TAMPA, "Tampa, ", X, mesas)
    if q.girado:                                            # as soldas saem com a alma no X: um quarto de volta leva X a Y
        gira = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
        soldas = [replace(w, a=w.a @ gira, b=w.b @ gira, lado=w.lado @ gira) for w in soldas]
    g.soldas += [replace(w, a=no_corte(w.a), b=no_corte(w.b)) for w in soldas]
    _placa(p, g, TAMPA, r, h - t / 2)


@dataclass(frozen=True)
class _ComChapa:
    """Uma das duas vigas com chapa de topo: do lado `k`, com o eixo `sobe` acima do da rampa dela, na normal."""
    k: int
    barra: lt.Barra
    r: _Rampa
    sobe: float
    casos: dict

    @property
    def sufixo(self) -> str:
        return "" if self.k > 0 else lt.OUTRO

    def face(self, x: float, qual: int) -> float:
        """O z da face de cima (1) ou de baixo (−1) da viga a `x` metros do encontro."""
        return self.r.z(self.k * x, self.sobe + qual * self.barra.secao.h / 2)


def as_duas_com_chapas(p: lt.Parametros) -> tuple[_ComChapa, _ComChapa]:
    """As vigas da direita e da esquerda, com as faces de cima se encontrando no eixo do pilar."""
    q, outra = p.assento, outra_viga(p)
    tan, c = _subida(q)
    tan2, c2 = _subida(replace(q, inclinacao=q.inclinacao_outra))
    de_la = {k: (*v[6:9], 0.0, 0.0, 0.0)[:3] for k, v in p.casos.items()}
    return (_ComChapa(1, p.viga, _Rampa(0.0, tan, c), 0.0, p.casos),
            _ComChapa(-1, outra, _Rampa(0.0, -tan2, c2), p.viga.secao.h / 2 * c2 / c - outra.secao.h / 2, {k: (n, 0.0, vz, 0.0, my, 0.0) for k, (n, vz, my) in de_la.items()}))


def face_dos_pes(p: lt.Parametros) -> float:
    """m, o z da face de cima dos pés: a nervura tem `altura` junto da chapa de topo da viga que desce mais."""
    return min(v.face(p.assento.t_topo / 1000, -1) for v in as_duas_com_chapas(p)) - p.assento.altura / 1000


def _duas_com_chapas(p: lt.Parametros, g: Ligacao, r: _Rampa) -> None:
    """As duas chapas de topo encostam uma na outra no eixo do pilar. Os esforços valem nesse eixo, onde o pórtico tem o nó."""
    q, t, t_pe, larg = p.assento, p.assento.t_topo / 1000, p.assento.t_pe / 1000, p.assento.largura / 1000
    pe, raiz, z0, c = q.pe / 1000, math.sqrt(2) / 1000, face_dos_pes(p), p.chanfro / 1000
    fora = pe - PONTA_DA_NERVURA
    if not p.furos_mesa.posicoes:
        raise LigacaoInvalida("as duas chapas de topo não têm parafusos entre si")
    if q.sobra_topo < p.solda_mesa * math.sqrt(2) - 0.05:
        raise LigacaoInvalida(f"a sobra da chapa de topo acima da viga é menor que a perna de {p.solda_mesa * math.sqrt(2):.0f} mm da solda por fora da mesa: aumente-a")
    if fora < t + 2 * c + 0.020 - 1e-6 or q.altura / 1000 < 2 * c + 0.020 - 1e-6:
        raise LigacaoInvalida("a nervura do pé é pequena demais para os cantos chanfrados e a solda: aumente a altura dela, o comprimento do pé ou diminua o chanfro")
    if 2 * q.pe > p.placa_x + 1e-6 or q.largura > p.placa_y + 1e-6:
        raise LigacaoInvalida("os pés das vigas passam da tampa do pilar: aumente a tampa ou diminua-os")
    if any(v.face(fora, -1) - z0 < 0.040 - 1e-6 for v in as_duas_com_chapas(p)):
        raise LigacaoInvalida("a viga inclinada desce até junto da ponta do pé e não deixa lugar para a nervura: aumente a altura dela ou diminua o pé")
    chapa_da_nervura = q.nervura / 2 + p.solda_alma * math.sqrt(2) + 0.866 * p.furos.d
    for x, y in p.furos.posicoes:
        if abs(x) < 1000 * (t + p.solda_mesa * raiz) + 0.866 * p.furos.d or abs(y) < chapa_da_nervura:
            raise LigacaoInvalida("os parafusos do pé batem na chapa de topo ou na nervura dele: afaste as filas do eixo")
    _pilar_com_tampa(p, g, _Rampa(0.0, 0.0, 1.0), z0 - t_pe)
    g.mede_rigidez = False
    for v in as_duas_com_chapas(p):
        k, b, fim = v.k, v.barra, v.sufixo
        topo, base, nervura = CHAPA_DE_TOPO + fim, PE + fim, NERVURA_DO_PE + fim
        if max(b0 for b0, _ in lt._mesas(b.secao)) > larg + 1e-6:
            raise LigacaoInvalida(f"as chapas de topo são mais estreitas que a mesa da viga «{b.nome}»: aumente a largura delas")
        cima = v.face(t, 1) + q.sobra_topo / 1000
        em = lambda x, z, y=0.0: k * x * X + y * Y + z * Z  # noqa: B023, E731
        g.pecas += [Peca(topo, [lt._faixa(em(t / 2, z0, -larg / 2), em(t / 2, z0, larg / 2), (cima - z0) * Z)], t, p.aco_chapa),
                    Peca(base, [lt._faixa(em(0.0, z0 - t_pe / 2, -larg / 2), em(0.0, z0 - t_pe / 2, larg / 2), k * pe * X)], t_pe, p.aco_chapa),
                    Peca(nervura, [np.array([em(t + c, z0), em(fora, z0), em(fora, v.face(fora, -1)), em(t + c, v.face(t + c, -1)), em(t, v.face(t, -1) - c), em(t, z0 + c)])],
                         q.nervura / 1000, p.aco_chapa)]
        _viga(g, b, v.r, k * t, k * (max(pe, q.enrijecedor_x / 1000) + max(1.1 * b.secao.h, 0.25)), k * (p.distancia or 0.0) / 1000, v.casos, v.sobe)
        nome = "Outro lado: " if k < 0 else ""
        g.soldas += _soldas_a_prumo(p, v, t, topo, nome)
        g.soldas.append(Solda(f"{nome}{CHAPA_DE_TOPO}, no pé", topo, base, em(t / 2, z0, -larg / 2), em(t / 2, z0, larg / 2), k * X, p.solda_mesa, p.fw))
        for lado, txt in ((-1, "esquerda"), (1, "direita")):
            for onde, na, a1, a2 in (("na chapa de topo", topo, em(t, z0 + c), em(t, v.face(t, -1) - c)), ("no pé", base, em(t + c, z0), em(fora, z0)),
                                     ("na viga", f"{b.nome} mesa inferior", em(t + c, v.face(t + c, -1)), em(fora, v.face(fora, -1)))):
                g.soldas.append(Solda(f"{nome}{NERVURA_DO_PE}, {onde}, {txt}", nervura, na, a1, a2, lado * Y, p.solda_alma, p.fw))
        g.contatos.append((base, TAMPA))
        meus = replace(p.furos, posicoes=[a for a in p.furos.posicoes if a[0] * k > 0])
        if not meus.posicoes:
            raise LigacaoInvalida("cada uma das duas vigas precisa de parafusos no pé dela")
        lt._parafusos(meus, g, z0 * Z, X, Y, -Z, (base, TAMPA))
        if q.enrijecedor > 0:
            if q.enrijecedor_x <= 0:
                raise LigacaoInvalida("com duas vigas o enrijecedor não cabe no eixo do apoio, que fica entre elas: dê a distância dele")
            _enrijecer_a_viga(p, g, b, v.r, k * q.enrijecedor_x / 1000, fim, v.sobe)
    g.contatos.append((CHAPA_DE_TOPO, CHAPA_DE_TOPO + lt.OUTRO))
    lt._parafusos(p.furos_mesa, g, 0 * X, Y, Z, -X, (CHAPA_DE_TOPO, CHAPA_DE_TOPO + lt.OUTRO), "T")
    _deitar_os_cordoes(g)


def _soldas_a_prumo(p: lt.Parametros, v: _ComChapa, x: float, na: str, prefixo: str) -> list[Solda]:
    """Os cordões da viga na chapa de topo a prumo: o corte é a seção esticada na vertical de 1/cos da inclinação."""
    s, c = v.barra.secao, v.r.cos
    corte = replace(s, h=s.h / c, tf=s.tf / c, raio=s.raio / c, mesas=s.mesas and tuple((b, t / c) for b, t in s.mesas))
    return lt.soldas_de_topo(p, replace(v.barra, secao=corte), v.k * x * X + v.r.z(v.k * x, v.sobe) * Z, na, prefixo)


def _na_outra_viga(p: lt.Parametros, g: Ligacao, r: _Rampa, vigas: list[lt.Barra]) -> float:
    """A viga de apoio, atravessada embaixo, com o calço entre as duas quando ele existe."""
    q, s, z = p.assento, p.pilar.secao, -p.viga.secao.h / 2
    t = p.t_chapa / 1000 if q.calco else 0.0
    larg = max(*(lt._mesas(b.secao)[1][0] for b in vigas), p.placa_y / 1000 if q.calco else 0.0)
    H, meio = larg / 2 + 1.25 * s.h, (z - t - s.h / 2) * Z
    g.pecas += lt.perfil_i(p.pilar, -H * Y + meio, H * Y + meio, X, Z)
    eixos = np.array([Y, X, -Z])
    g.extremos += [lm.Extremo(p.pilar.nome, H * Y + meio, eixos, True), lm.Extremo(p.pilar.nome, -H * Y + meio, np.array([-Y, -X, -Z]), True)]
    para = f"{p.pilar.nome} mesa superior"
    if q.calco:
        _placa(p, g, CALCO, r, z - t / 2)
    _prender_as_vigas(p, g, r, vigas, (CALCO, para) if q.calco else (para,))
    if p.enrijecedores > 0:
        (bs, ts), (bi, ti) = lt._mesas(s)
        for k, txt in LADOS:
            a, c = (k * s.tw / 2 * X + meio + v * Z for v in (-s.h / 2 + ti, s.h / 2 - ts))
            nomes = [(f"{p.pilar.nome} {m}", f"na {m}") for m in ("alma", "mesa superior", "mesa inferior")]
            _por(g, lt._enrijecedor(p, f"{DO_APOIO} {txt}", a, c, k * (min(bs, bi) - s.tw) / 2 * X, nomes, Y, s))
    return max(max(b for b, _ in lt._mesas(s)), p.placa_x / 1000 if q.calco else 0.0) / 2


def _deitar_os_cordoes(g: Ligacao) -> None:
    """O lado de cada cordão no plano da peça em que ele assenta: as duas pernas de uma borda soldada na chapa inclinada ficam na face dela, senão o par delas perde momento."""
    for w in g.soldas:
        n = g.peca(w.na).normal
        no_plano = w.lado - (w.lado @ n) * n
        if (l := float(np.linalg.norm(no_plano))) > 0.5:
            w.lado = no_plano / l


def _placa(p: lt.Parametros, g: Ligacao, nome: str, r: _Rampa, longe: float) -> None:
    """Centrada nos furos, para poder ser montada dos dois jeitos."""
    a, b, t = p.placa_x / 2000, p.placa_y / 2000, p.t_chapa / 1000
    meio = r.z(0.0, longe + t / 2) * Z - t / 2 * r.n
    g.pecas.append(Peca(nome, [np.array([meio + x * r.D + y * Y for x, y in ((-a, -b), (a, -b), (a, b), (-a, b))])], p.t_chapa / 1000, p.aco_chapa))


# ------------------------------------------------------------------------------------------------ medidas de partida
def _acima(v: float) -> float:
    return 5.0 * math.ceil(v / 5 - 1e-9)


def _meio_gabarito(d: float, *perfis) -> float | None:
    """mm, do meio da mesa à coluna de parafusos: 0,275 da mais estreita das larguras, fora dos raios de todas as almas; nada quando não cabe."""
    larg = min(b for b, _, _ in perfis)
    y = max(5.0 * round(0.275 * larg / 5), *(_acima(tw / 2 + raio + 0.9 * d + 2) for _, tw, raio in perfis))
    return y if 2 * (y + lig.borda_minima(d)) <= larg + 1e-6 else None


def _da_mesa(s, k: int = 1) -> tuple[float, float, float]:
    """mm: largura da mesa (0 = a de cima, 1 = a de baixo), alma e raio."""
    return 1000 * lt._mesas(s)[k][0], 1000 * s.tw, 1000 * s.raio


def _diametro(d_max: float, viga, *gabaritos) -> float:
    """O maior que cabe em todas as mesas, limitado pela altura da viga como nas outras ligações."""
    teto = 15.9 if viga.h < 0.230 else 19.05 if viga.h < 0.450 else 22.2
    return next((d for d in (22.2, 19.05, 15.9, 12.7) if d <= min(d_max, teto) and all(_meio_gabarito(d, *x) is not None for x in gabaritos)), 12.7)


def sugerir(tipo: str, viga: lt.Barra, pilar: lt.Barra, modelo: Assento | None = None, apoio: str = lt.MESA, d_max: float = 22.2) -> lt.Parametros:
    """Do `modelo` valem as escolhas: o tipo do assento, as soldas, a trava, se a viga segue. As medidas são as usuais; quem decide é o cálculo."""
    p = lt.Parametros(tipo=tipo, viga=viga, pilar=pilar, apoio=apoio, assento=replace(modelo or Assento()))
    p.chanfro = max(lt.CHANFRO, *(5.0 * math.ceil(200 * b.secao.raio - 1e-9) for b in (viga, pilar)))
    p.solda_alma = max(5.0, float(round(700 * viga.secao.tw))) / math.sqrt(2)
    return (_sugerir_assento if tipo == lt.ASSENTO else _sugerir_sobre)(p, d_max)


def _torto(q: Assento, d: float, t: float) -> float:
    """mm, na horizontal: quanto a cabeça ou a porca do parafuso em esquadro com a viga inclinada sai de cima do furo."""
    return _acima((t + d) * abs(_subida(q)[0]))


def _sugerir_assento(p: lt.Parametros, d_max: float) -> lt.Parametros:
    q, v, s = p.assento, p.viga.secao, p.pilar.secao
    if q.inclinacao and q.como == CANTONEIRA:
        q.como = CONSOLE
    baixo, cima = lt._reta(s)
    no_pilar = _da_mesa(s, 0) if p.apoio == lt.MESA else (2000 * min(-baixo, cima), 0.0, 0.0)
    viga = _da_mesa(v)
    d = _diametro(d_max, v, [viga], [no_pilar])
    y, yp = (_meio_gabarito(d, x) or x[0] / 4 for x in (viga, no_pilar))
    borda, entre = _acima(1.75 * d), _acima(3 * d)
    p.furos, p.folga = lt.Furacao(d), 10.0
    pe = 6.0 if v.h < 0.45 else 8.0
    if q.como == CANTONEIRA:
        p.t_chapa = 12.5 if v.h < 0.23 else 16.0 if v.h < 0.45 else 19.0
        abas = 101.6 if v.h < 0.23 else 127.0 if v.h < 0.45 else 152.4
        # a fila do pilar abaixo da curva da cantoneira e da outra aba; a da viga depois da folga
        zf = _acima(p.t_chapa + 0.55 * (abas - p.t_chapa))
        filas = [zf]
        x = _acima(max(p.folga + borda, p.t_chapa + 0.75 * d + 10))
        q.projecao, q.altura = abas, max(abas, next((a for a in lt.ABAS_COMERCIAIS if a >= filas[-1] + borda), abas))
        q.largura = min(_acima(2 * (max(y, yp) + borda)), no_pilar[0])
        if q.soldada:
            pe = min(pe, 5.0 if p.t_chapa < 12 else 8.0)
            q.largura = 5.0 * math.floor(min(_acima(2 * (y + borda)), no_pilar[0] - 2 * (pe + 5)) / 5)
        p.furos_mesa = lt.Furacao(d, posicoes=[(k * yp, z) for z in filas for k in (-1, 1)] if not q.soldada else [])
        xs = [x]
    else:
        p.t_chapa = (12.5 if v.h < 0.35 else 16.0) if q.como == CONSOLE else 37.5
        p.folga = 10.0 if q.como == CONSOLE else max(10.0, _acima(pe + 2))
        pe = max(pe, lig.perna_minima(min(p.t_chapa, 1000 * (lt._mesas(s)[0][1] if p.apoio == lt.MESA else s.tw))))
        borda_x = borda + _torto(q, d, p.t_chapa)
        xs = [p.folga + borda_x]
        if q.como == CONSOLE and q.mesa_baixo:              # o console de perfil recebe a viga longe do pilar: duas filas
            xs.append(xs[0] + entre)
        q.projecao = xs[-1] + borda_x + (5.0 if q.como == CONSOLE else 0.0)
        if q.como == CONSOLE and q.projecao < 100:
            q.projecao = 100.0
        q.largura = min(_acima(2 * (y + borda)), 5.0 * math.floor(no_pilar[0] / 5))
        q.altura = max(100.0, 10.0 * math.ceil((1.5 if not q.mesa_baixo else 1.2) * q.projecao / 10))
        q.altura += 10.0 * math.ceil(q.projecao * max(0.0, -_subida(q)[0]) / 10)          # o que a viga que desce tira da nervura na ponta
        q.nervura = lt._chapa(max(8.0, 1000 * v.tw))
        q.entre_nervuras = 10.0 * round(0.5 * q.largura / 10)
        if q.mesa_baixo:
            q.mesa_baixo = p.t_chapa
        if q.nervuras == 2:                                 # as porcas ficam entre as nervuras ou por fora delas
            fora = 2 * (y + 0.9 * d + q.nervura / 2 + 2)
            q.entre_nervuras = _acima(fora)
            q.largura = min(max(q.largura, q.entre_nervuras + q.nervura + 4 * pe), 5.0 * math.floor(no_pilar[0] / 5))
    p.furos.posicoes = [(float(a), k * y) for a in xs for k in (-1, 1)]
    p.solda_mesa = pe / math.sqrt(2)
    p.solda_alma = max(p.solda_alma, 5.0 / math.sqrt(2))
    q.trava_aba = 76.2 if d <= 19.05 else 88.9
    q.trava_t = 6.3 if v.h < 0.45 else 8.0
    if q.trava == SOLDADA:                                  # o cordão corre pela borda dela
        q.trava_t = next(t for t in lt.CHAPAS_COMERCIAIS if t >= q.trava_t and lig.perna_maxima_na_borda(t) >= math.sqrt(2) * p.solda_alma - 0.05)
    q.trava_furo = _acima(q.trava_aba - lig.borda_minima(d) - 5)
    if q.trava_furo + lig.borda_minima(d) > q.trava_aba:
        q.trava_furo -= 5.0
    yt = max(y, _meio_gabarito(d, no_pilar) or y) if 2 * (yp + lig.borda_minima(d)) <= viga[0] else y
    q.trava_gabarito = 2 * yt
    q.trava_largura = min(_acima(2 * (yt + borda)), viga[0], no_pilar[0])
    p.enrijecedores = 0.0
    # o enrijecedor da viga perto do ponto de apoio, fora das cabeças dos parafusos
    t = lt._chapa(max(6.3, 1000 * v.tw))
    q.enrijecedor = t if q.enrijecedor > 0 else 0.0
    alvo, longe = apoio_x(p), 0.866 * d + t / 2 + 3 + _torto(q, d, 0.0)
    lugares = [float(a) for a in range(int(p.folga) + 15, int(q.projecao) + 41, 5) if all(abs(a - x) >= longe for x in (*xs, *([q.trava_furo] if q.trava == PARAFUSADA else [])))]
    q.enrijecedor_x = min(lugares, key=lambda a: abs(a - alvo), default=q.projecao)
    return p


def _sugerir_sobre(p: lt.Parametros, d_max: float) -> lt.Parametros:
    q, v, s = p.assento, p.viga.secao, p.pilar.secao
    viga, t = _da_mesa(v), lt._chapa(max(6.3, 1000 * v.tw))
    if q.duas:                                                  # os furos servem às duas: a mesa mais estreita e a alma mais grossa, com o raio maior
        outra = _da_mesa(outra_viga(p).secao)
        viga = min(viga[0], outra[0]), max(viga[1], outra[1]), max(viga[2], outra[2])
    q.enrijecedor = t if q.enrijecedor > 0 else 0.0            # a trava não entra aqui, e a escolha dela fica para a volta ao assento
    if p.apoio == lt.NO_TOPO:
        h, b = 1000 * s.h, 1000 * max(x for x, _ in lt._mesas(s))
        tf, tw, raio = 1000 * max(x for _, x in lt._mesas(s)), 1000 * s.tw, 1000 * s.raio
        # a coluna da viga tem de livrar a alma do pilar e as filas, as mesas dele
        reta = (viga, (1e4, tw, raio)) if not q.girado else (viga,)
        d = _diametro(d_max, v, reta)
        y, borda = _meio_gabarito(d, *reta) or viga[0] / 4, _acima(1.75 * d)
        pe = max(5.0, float(round(0.7 * tf)))
        torto = _torto(q, d, max(12.5, d))
        x = 5.0 * math.floor((h / 2 - tf - raio - 0.9 * d - 2 - torto) / 5) if not q.girado else max(_acima(tw / 2 + raio + 0.9 * d + 2 + torto), 5.0 * round(0.275 * b / 5))
        if x < max(1.5 * d, 0.866 * d + t / 2 + 3 if q.enrijecedor else 0.0):            # não cabe entre as mesas do pilar: vai por fora delas
            x = _acima(h / 2 + pe + 0.9 * d + 2)
        x = min(x, 100.0) if not q.girado and x < h / 2 else x
        if com_chapas(p):
            q.t_topo = q.t_pe = lt._chapa(0.8 * d)
        da_ponta = _acima(q.t_topo + pe + 0.866 * d + 2) if com_chapas(p) else _acima(q.entre_vigas / 2 + 1.75 * d)
        if q.duas and x < da_ponta:              # com a distância da ponta de cada viga, sem parar em cima da mesa do pilar
            x = da_ponta if q.girado or da_ponta <= h / 2 - tf - raio - 0.9 * d - 2 else max(_acima(h / 2 + pe + 0.9 * d + 2), da_ponta)
        comprimento, largura = (h, b) if not q.girado else (b, h)
        p.t_chapa = lt._chapa(max(12.5, 0.8 * d))
        pe = max(pe, lig.perna_minima(min(p.t_chapa, tf)))
        p.solda_mesa, p.solda_alma = pe / math.sqrt(2), max(p.solda_alma * math.sqrt(2), round(0.7 * tw), lig.perna_minima(min(p.t_chapa, tw))) / math.sqrt(2)
        p.placa_x = max(_acima((comprimento + 2 * (pe + 5)) / 2) * 2, 2 * (x + borda))
        p.placa_y = max(_acima((largura + 2 * (pe + 5)) / 2) * 2, 2 * (y + borda))
        # em cima das mesas do pilar, quando elas ficam atravessadas e os parafusos deixam; senão, um par no eixo
        q.enrijecedor_x = 0.0 if q.girado or x + 0.866 * d + t / 2 + 2 + _torto(q, d, 0.0) > (h - tf) / 2 and x < h / 2 + tf else round((h - tf) / 2, 1)
        p.enrijecedores = 0.0
    else:
        apoio = _da_mesa(s, 0)
        d = _diametro(d_max, v, [viga], [apoio])
        y, x = (_meio_gabarito(d, g) or g[0] / 4 for g in (viga, apoio))
        borda = _acima(1.75 * d)
        if q.duas:
            x = max(x, _acima(q.entre_vigas / 2 + 1.75 * d))
            if x + lig.borda_minima(d) > apoio[0] / 2 + 1e-6:
                raise LigacaoInvalida(f"a mesa da viga de apoio, de {apoio[0]:.0f} mm, é estreita para os parafusos de duas vigas: use um perfil de mesa mais larga")
        p.t_chapa = 9.5
        p.placa_x, p.placa_y = max(10.0 * math.floor(apoio[0] / 10), 2 * (x + borda)), max(10.0 * math.floor(viga[0] / 10), 2 * (y + borda))
        p.enrijecedores, q.enrijecedor_x = lt._chapa(max(6.3, 1000 * s.tw)), 0.0
        p.solda_alma = max(5.0, float(round(700 * min(v.tw, s.tw)))) / math.sqrt(2)
    p.furos = lt.Furacao(d, posicoes=[(a, k * y) for a in (-x, x) for k in (-1, 1)])
    if com_chapas(p):
        _sugerir_as_chapas(p, d, x, y, borda)
    elif q.duas:
        alvo, longe, fim = meio_do_contato(p), 0.866 * d + t / 2 + 3 + _torto(q, d, 0.0), p.placa_x / 2 + 40
        lugares = [float(a) for a in range(int(q.entre_vigas / 2) + 15, int(fim), 5) if abs(a - x) >= longe]
        q.enrijecedor_x = min(lugares, key=lambda a: abs(a - alvo), default=_acima(fim))
    q.sobra = max(5.0 * math.ceil(500 * s.h / 5), x + borda, p.placa_x / 2)
    return p


def _sugerir_as_chapas(p: lt.Parametros, d: float, x: float, y: float, borda: float) -> None:
    """Filas entre as duas chapas: junto de cada mesa da viga, por dentro, e outra na altura da nervura, que leva o puxão da mesa de baixo."""
    q, vigas = p.assento, as_duas_com_chapas(p)
    tw = max(1000 * v.barra.secao.tw for v in vigas)
    q.nervura, q.altura = lt._chapa(max(8.0, tw)), 200.0
    pe = max(math.sqrt(2) * p.solda_mesa, lig.perna_minima(min(q.t_topo, *(1000 * v.barra.secao.tf for v in vigas))), float(round(0.7 * 1000 * max(v.barra.secao.tf for v in vigas))))
    p.solda_mesa, q.sobra_topo = pe / math.sqrt(2), _acima(pe + 5)
    p.solda_alma = max(p.solda_alma * math.sqrt(2), *(lig.perna_minima(min(x, y)) for x, y in ((q.nervura, max(q.t_topo, q.t_pe, *(1000 * v.barra.secao.tf for v in vigas))), (tw, q.t_topo)))) / math.sqrt(2)
    x = max(x, _acima(q.t_topo + pe + 0.866 * d + 2))
    y = max(y, _acima(q.nervura / 2 + p.solda_alma * math.sqrt(2) + 0.866 * d + 1))
    q.largura = max(_acima(1000 * max(max(b for b, _ in lt._mesas(v.barra.secao)) for v in vigas) + 20), 2 * (y + borda))
    apoio = p.pilar.secao
    mesas = [(1000 * (apoio.h - tm) / 2, 1000 * bm / 2, 1000 * tm) for bm, tm in lt._mesas(apoio)]
    if q.girado and any(abs(y - onde) < 0.866 * d + tm / 2 + 2 and x < meia + 0.9 * d + 2 for onde, meia, tm in mesas):
        x = _acima(max(meia for _, meia, _ in mesas) + 0.9 * d + 2)              # a porca debaixo da tampa, por fora das mesas do pilar girado
    p.placa_x, p.placa_y = max(p.placa_x, 2 * (x + borda)), max(p.placa_y, q.largura)
    p.placa_x = max(p.placa_x, 2 * _acima(q.t_topo + 2 * p.chanfro + 20 + 1000 * PONTA_DA_NERVURA))          # a nervura do pé com os dois cantos chanfrados
    q.pe = p.placa_x / 2
    fora = q.pe / 1000 - PONTA_DA_NERVURA
    q.altura = max(q.altura, _acima(100 + 1000 * max(v.face(q.t_topo / 1000, -1) - v.face(fora, -1) for v in vigas)))          # na que desce, 100 mm na ponta do pé
    p.furos.posicoes = [(a, k * y) for a in (-x, x) for k in (-1, 1)]
    t = q.t_topo / 1000
    cima = 1000 * min(v.face(t, 1) - max(tm for _, tm in lt._mesas(v.barra.secao)) / v.r.cos for v in vigas) - borda
    baixo = 1000 * max(v.face(t, -1) + max(tm for _, tm in lt._mesas(v.barra.secao)) / v.r.cos for v in vigas) + borda
    no_pe = 1000 * min(v.face(t, -1) for v in vigas) - q.altura / 2
    zs = [5.0 * round(no_pe / 5), 5.0 * math.ceil(baixo / 5), 5.0 * math.floor(cima / 5)]
    if zs[2] - zs[1] < 2.7 * d:
        zs = [zs[0], 5.0 * round((zs[1] + zs[2]) / 10)]
    p.furos_mesa = lt.Furacao(d, posicoes=[(k * y, z) for z in zs for k in (-1, 1)])
    q.enrijecedor_x = q.pe - 10
