"""MET.14l2g: o detalhe das travessas que unem dois perfis afastados e o das chapas entre dois perfis encostados nelas: elevação de um trecho, corte, chapa, furação,
lista de materiais e notas. Sem Qt.

Unidades: m e mm no cálculo (`aco.travessas`), cm de papel no desenho. A seção é a real do catálogo, com os raios e a mesa inclinada do U. Hipóteses na D-4277."""
from __future__ import annotations

from shapely.geometry import LineString, Polygon

from estructo.aco import cantoneira_dupla as cd
from estructo.aco import travessas as tr
from estructo.aplicacoes import ligacao_metalica_desenho as lmd
from estructo.aplicacoes import pilar_detalhe as pd
from estructo.aplicacoes import viga_desenho as vd
from estructo.desenho import documento as dd
from estructo.modelo import perfis_metalicos as pf

ESCALAS = (10, 20, 25, 50)
LARGO = 24.0                                                # cm de papel, o maior trecho da elevação
PEDE_CUNHA = 0.05                                           # inclinação da mesa: acima de 1:20 a porca não assenta com arruela plana
DA_PROTENSAO = f"Parafusos montados com protensão. Faces em contato laminadas, limpas, sem óleo e sem pintura (coeficiente de atrito de {cd.ATRITO:.2f}).".replace("0.", "0,")
CUNHA = 25.4 * 5 / 16                                       # mm, espessura média da arruela em cunha quadrada (ASTM F436), a que o parafuso atravessa; é a mesma que a RCSC 2020, Tabela C-2.2, soma
APARA = 0.875                                               # diâmetros, do centro à borda aparada dela, no mínimo (ASTM F436)


def vaos(t: tr.Travessas | tr.Espacadoras) -> int:
    """Quantos trechos entre chapas."""
    return max(1, round(t.comprimento / t.passo))


def _perfil(t) -> pf.Perfil:
    return pf.perfil(t.perfil.nome)


def inclinacao(t: tr.Travessas) -> float:
    """Da face de dentro da mesa, onde a porca assenta; zero nas paralelas."""
    return pf.inclinacao_da_mesa(_perfil(t)) if t.perfil.forma == "U" else 0.0


def em_cunha(t: tr.Travessas) -> bool:
    return t.presa == tr.PARAFUSADA and inclinacao(t) > PEDE_CUNHA + 1e-9


def _corpos(t: tr.Travessas) -> list[Polygon]:
    """Os dois perfis na seção, em mm: x na largura, de fora a fora, e y na altura, com a origem no canto de baixo."""
    s, L = t.perfil, t.largura
    q = [(1000 * (x + s.b / 2), 1000 * (y + s.h / 2)) for x, y in pf.contorno(_perfil(t))]          # a alma do U em x = 0
    esq = q if s.forma == "I" or t.alma_por_fora else [(1000 * s.b - x, y) for x, y in q]
    return [Polygon(esq), Polygon([(L - x, y) for x, y in esq])]


def lado_da_cunha(d: float) -> float:
    """mm, da arruela em cunha quadrada (ASTM F436): 1 3/4" até o parafuso de 1", 2 1/4" daí em diante."""
    return 25.4 * (1.75 if d < 25.5 else 2.25)


def _ate_a_alma(t: tr.Travessas, x: float) -> float:
    """mm, do centro do parafuso à borda da arruela em cunha do lado da alma: o meio lado dela, ou o que cabe antes da curva. `x` a partir das costas do U."""
    p = _perfil(t)
    return min(lado_da_cunha(t.d) / 2, max(APARA * t.d, x - 1000 * (t.perfil.tw + pf.raios(p)[0])))


def aparada(t: tr.Travessas) -> bool:
    return em_cunha(t) and min(_ate_a_alma(t, 1000 * t.perfil.b - x) for x, _ in t.furos) < lado_da_cunha(t.d) / 2 - 0.5


def _arruela(t: tr.Travessas, corpo: Polygon, x: float) -> tuple[tuple[float, float], tuple[float, float], float]:
    """A arruela de um parafuso em `x`, por dentro da mesa de baixo, em mm: (x, face da mesa) nas duas bordas dela e onde a porca assenta."""
    meio = corpo.intersection(LineString([(x, 0), (x, 500 * t.perfil.h)])).bounds[3]
    if not em_cunha(t):
        return (x - t.d, meio), (x + t.d, meio), meio + lmd.ARRUELA
    alma, ponta = _ate_a_alma(t, x if t.alma_por_fora else 1000 * t.perfil.b - x), lado_da_cunha(t.d) / 2
    i = inclinacao(t)
    da_alma, da_ponta = (alma, meio + alma * i), (ponta, meio - ponta * i)                          # a mesa é mais grossa do lado da alma
    (e, ye), (d, yd) = (da_alma, da_ponta) if t.alma_por_fora else (da_ponta, da_alma)
    return (x - e, ye), (x + d, yd), meio + CUNHA


def aperto(t: tr.Travessas) -> float:
    """mm, da cabeça à porca, já com a arruela: a plana ou, na mesa inclinada, a em cunha."""
    corpo = _corpos(t)[0]
    b = 1000 * t.perfil.b
    return t.t + max(_arruela(t, corpo, b - x)[2] for x, _ in t.furos)


def parafuso(t: tr.Travessas) -> str:
    return f'{t.classe} ø {lmd.bitola(t.d)} x {lmd.comprimento_do_parafuso(aperto(t) - lmd.ARRUELA, t.d)}'


def parafuso_da_espacadora(e: tr.Espacadoras) -> str:
    return f'{e.classe} ø {lmd.bitola(e.parafuso)} x {lmd.comprimento_do_parafuso(1000 * (2 * e.perfil.tw + e.perfil.folga), e.parafuso)}'


# ------------------------------------------------------------------------------------------------ peças do papel
class _Papel(lmd._Prancha):
    def chamada(self, texto: str, em, alvo, direita: bool = True) -> None:
        """O texto em cima do traço, com a seta saindo da ponta dele."""
        l = lmd.largura(texto) + 0.05
        self.seta(em, alvo)
        self.linha(vd.N_TEXTOS, em, (em[0] + (l if direita else -l), em[1]))
        self.texto(vd.N_TEXTOS, texto, (em[0] + 0.02 if direita else em[0] - l + 0.03, em[1] + 0.06))

    def corte_a_prumo(self, x: float, baixo: float, cima: float, letra: str = "A") -> None:
        """As duas marcas de um corte vertical que olha para a direita."""
        for y, s in ((baixo, -1), (cima, 1)):
            self.linha(vd.N_TEXTOS, (x, y), (x, y + 0.6 * s))
            self.cheia([(x, y + 0.6 * s), (x, y + 0.24 * s), (x + 0.32, y + 0.42 * s)])
            self.ao_centro(letra, (x, y + 0.82 * s - 0.12), 0.25)

    def retangulo(self, x0: float, y0: float, x1: float, y1: float) -> None:
        self.poli(vd.N_TEXTOS, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fechada=True)

    def topo(self) -> float:
        return max(o.anotacao.pontos[0][1] if o.anotacao else max(p[1] + (o.primitiva.raio or 0) for p in o.primitiva.pontos) for o in self.objetos) / self.m


def _novo(escala: int) -> _Papel:
    return _Papel(escala, lmd.ESCALA_CHAPA, pd.ESTILOS[pd.MODELO_LANCE])


def _fechar(f: _Papel, nome: str, escala: int) -> dd.DocumentoDesenho:
    f.texto(vd.N_TITULO, nome, (0.0, f.topo() + 0.8), vd.T_TITULO)
    doc = dd.DocumentoDesenho(tipo="armadura_viga", nome=nome, escala=escala, niveis=[dd.NivelDesenho(n, t) for n, t in vd.NIVEIS], objetos=f.objetos)
    doc.aplicacao = {"tipo": "armadura_viga", "formato": vd.FORMATO_TQS, "escala": escala}
    return doc


def _escala(comprimento: float, altura: float) -> int:
    """A maior em que o trecho (m) cabe no papel."""
    return next((e for e in ESCALAS if 100 * comprimento / e <= LARGO and 100 * altura / e <= LARGO), ESCALAS[-1])


def _trecho(f: _Papel, t, k: float, meia: float) -> tuple[list[float], float]:
    """(os eixos de três chapas seguidas, o fim do trecho), em cm de papel, com a ruptura das barras além delas."""
    sobra = meia + max(0.7, min(0.25 * t.passo * k, 1.5))
    eixos = [sobra + i * t.passo * k for i in range(3)]
    return eixos, eixos[-1] + sobra


def _no_eixo(f: _Papel, eixos: list[float], meia: float, y: float, alto: float, por_cm: float) -> None:
    """As distâncias entre eixos, embaixo, e a largura da primeira chapa, em cima."""
    f.cadeia(eixos, y, (0, -1), 0.45, por_cm)
    f.cadeia([eixos[0] - meia, eixos[0] + meia], alto, (0, 1), 0.45, por_cm)


# ------------------------------------------------------------------------------------------------ travessas entre perfis afastados
def documento(t: tr.Travessas, nome: str, completo: bool = True) -> dd.DocumentoDesenho:
    """`completo`: com a chapa solta, a furação, a lista e as notas; sem, só a elevação e o corte, para a tela."""
    tr.conferir(t)
    nome, s, furada = nome or "Travessas", t.perfil, t.presa == tr.PARAFUSADA
    L, b = t.largura / 1000, s.b
    E = _escala(2 * t.passo + t.altura / 1000 + 0.2, L)
    f, k, por_cm = _novo(E), 100.0 / E, 10.0 * E
    meia, larga = t.altura / 2000 * k, (t.vao + 2 * t.sobrepoe) / 1000 * k
    eixos, fim = _trecho(f, t, k, meia)
    alto, mesa = L * k, b * k
    y0 = (alto - larga) / 2
    # os perfis, com a alma por trás, interrompidos sob as chapas
    alma = s.tw * k
    for base in (0.0, alto - mesa):
        embaixo = base == 0.0
        for y in (base, base + mesa):
            coberta = y0 < y < y0 + larga
            x = 0.0
            for c in (*(eixos if coberta else ()), None):
                f.linha(vd.N_TEXTOS, (x, y), (fim if c is None else c - meia, y))
                if c is not None:
                    f.oculta([(c - meia, y), (c + meia, y)])
                    x = c + meia
        ys = ([(mesa - alma) / 2, (mesa + alma) / 2] if s.forma == "I" else [alma] if t.alma_por_fora == embaixo else [mesa - alma])
        for y in ys:
            f.oculta([(0.0, base + y), (fim, base + y)])
        for x in (0.0, fim):
            lmd._zigue(f, (x, base), (x, base + mesa))
    for c in eixos:
        f.retangulo(c - meia, y0, c + meia, y0 + larga)
        for x, y in t.furos if furada else ():
            for v in ((b - x / 1000) * k, alto - (b - x / 1000) * k):
                lmd._simbolo_do_furo(f, (c + y / 1000 * k, v), (t.d + tr.FOLGA_DO_FURO) / 2000 * k, t.d + tr.FOLGA_DO_FURO)
    _no_eixo(f, eixos, meia, 0.0, alto, por_cm)
    f.cadeia([0.0, mesa, alto - mesa, alto], 0.0, (-1, 0), 0.45, por_cm)
    f.cadeia([0.0, alto], 0.0, (-1, 0), 1.05, por_cm)
    f.corte_a_prumo(eixos[1], -1.15, alto + 0.25)
    sobe = alto + 1.0
    f.chamada(lmd._curto(s.nome), ((eixos[0] + eixos[1]) / 2 - 0.5, sobe + 0.55), ((eixos[0] + eixos[1]) / 2 - 1.0, alto), direita=False)
    chapa = f"Ch {lmd._num(larga * por_cm, 0)}x{lmd._num(t.altura)}x{lmd._num(t.t)}mm"
    f.chamada(f"P1 - {chapa}", (fim + 0.5, alto / 2 + 0.3), (eixos[2] + meia, alto / 2))
    if not furada:
        cordao = lmd.Cordao("Travessa", "Mesa", t.perna, False, 2, (0, 0, 0), "", trechos=3)
        lmd._simbolo_de_solda(f, (eixos[1] + meia, y0 + larga - t.sobrepoe * k / 2000), (eixos[1] + meia + 0.7, sobe + 0.55), cordao)
    base = -2.3
    lmd._titulo(f, "ELEVAÇÃO", f"ESCALA 1:{E}", 0.0, base)
    longe = fim + 0.5 + lmd.largura(f"P1 - {chapa}")
    fundo, longe = _corte(f, t, longe + 2.6, alto / 2, base)
    if completo:
        _pecas(f, t, fundo - 1.0, longe)
    return _fechar(f, nome, E)


def _corte(f: _Papel, t: tr.Travessas, x0: float, meio: float, base: float) -> tuple[float, float]:
    """O corte A-A, na travessa. Devolve (o fundo, o canto da direita)."""
    s, E = t.perfil, 5 if t.largura <= 450 else 10
    k, h, L = 1 / (10 * E), 1000 * s.h, t.largura        # cm de papel por mm
    alto = (h + 2 * t.t) * k
    y0 = max(meio - alto / 2, base + 2.4)                                                          # a face de fora da mesa de baixo fica em y0 + t
    em = lambda q: (x0 + q[0] * k, y0 + (q[1] + t.t) * k)  # noqa: E731
    corpos = _corpos(t)
    for c in corpos:
        f.cheia([em(q) for q in list(c.exterior.coords)[:-1]], lmd.CINZA)
        f.poli(vd.N_TEXTOS, [em(q) for q in list(c.exterior.coords)[:-1]], fechada=True)
    de, ate = 1000 * s.b - t.sobrepoe, L - 1000 * s.b + t.sobrepoe
    for y in (-t.t, h):
        q = [em(v) for v in ((de, y), (ate, y), (ate, y + t.t), (de, y + t.t))]
        f.cheia(q, lmd.CINZA)
        f.poli(vd.N_TEXTOS, q, fechada=True)
    colunas = sorted({x for x, _ in t.furos}) if t.presa == tr.PARAFUSADA else []
    for x in colunas:
        xe = 1000 * s.b - x
        (e, a), (d, b), assenta = _arruela(t, corpos[0], xe)
        for lado in (1, -1):                                # o perfil da direita é o espelho
            for baixo in (True, False):
                v = lambda u, w, lado=lado, baixo=baixo: em((u if lado > 0 else L - u, w if baixo else h - w))  # noqa: E731
                r, g, cabeca, porca = t.d, t.d / 2, 0.65 * t.d, 0.9 * t.d
                f.poli(vd.N_TEXTOS, [v(e, a), v(d, b), v(d, assenta), v(e, assenta)], fechada=True)          # a arruela
                f.poli(vd.N_TEXTOS, [v(xe - 0.85 * r, assenta), v(xe + 0.85 * r, assenta), v(xe + 0.85 * r, assenta + porca), v(xe - 0.85 * r, assenta + porca)], fechada=True)
                f.poli(vd.N_TEXTOS, [v(xe - g, assenta + porca), v(xe - g, assenta + porca + 0.25 * t.d), v(xe + g, assenta + porca + 0.25 * t.d), v(xe + g, assenta + porca)])
                f.poli(vd.N_TEXTOS, [v(xe - 0.85 * r, -t.t), v(xe + 0.85 * r, -t.t), v(xe + 0.85 * r, -t.t - cabeca), v(xe - 0.85 * r, -t.t - cabeca)], fechada=True)
    fora = (0.65 * t.d * k if colunas else 0.0)
    por_cm = 1 / k
    f.cadeia([y0 + t.t * k, y0 + (t.t + h) * k], x0, (-1, 0), 0.45, por_cm)
    f.cadeia([x0, x0 + 1000 * s.b * k, x0 + (L - 1000 * s.b) * k, x0 + L * k], y0 - fora, (0, -1), 0.45, por_cm)
    f.cadeia([x0, x0 + L * k], y0 - fora, (0, -1), 1.05, por_cm)
    fim = x0 + L * k
    if colunas:
        xe = 1000 * s.b - colunas[0]
        texto = parafuso(t)
        alvo = em((L - xe - 0.85 * t.d, h + t.t + 0.3 * t.d))
        onde = (alvo[0] + 0.9, alvo[1] + 1.0)
        f.chamada(texto, onde, (alvo[0] + 1.7 * t.d * k, alvo[1]))
        fim = max(fim, onde[0] + lmd.largura(texto))
        if em_cunha(t):
            (e, a), (d, b), assenta = _arruela(t, corpos[0], xe)
            alvo = em((L - (d if a > b else e), h - (min(a, b) + assenta) / 2))             # o lado grosso dela
            l = lmd.largura("arruela em cunha")
            dentro = a > b and t.vao * k > l + 2.0                                                  # entre os perfis, sem atravessar a alma
            onde = (alvo[0] - 0.5, alvo[1] - 0.8) if dentro else (x0 + L * k + 0.6, alvo[1] - 0.9)
            f.chamada("arruela em cunha", onde, alvo, direita=not dentro)
            fim = fim if dentro else max(fim, onde[0] + l)
    pe = min(base, y0 - fora - 1.9)
    lmd._titulo(f, "CORTE A-A", f"ESCALA 1:{E}", x0, pe)
    return pe - 0.4, fim


def _folhas(t: tr.Travessas) -> tuple[lmd.Folha, lmd.Folha | None]:
    """(a travessa, a mesa furada), cada uma no plano dela, em m."""
    larga, alta, d = (t.vao + 2 * t.sobrepoe) / 1000, t.altura / 1000, (t.d + tr.FOLGA_DO_FURO) / 1000
    b, furada = t.perfil.b, t.presa == tr.PARAFUSADA
    furos = [(x0, alta / 2 + y / 1000, d) for x, y in t.furos for x0 in ((t.sobrepoe - x) / 1000, larga - (t.sobrepoe - x) / 1000)] if furada else []
    chapa = lmd.Folha([(0, 0), (larga, 0), (larga, alta), (0, alta)], furos, t.t, t.aco_chapa.nome)
    if not furada:
        return chapa, None
    c = alta + 0.06
    mesa = lmd.Folha([(0, 0), (c, 0), (c, b), (0, b)], [(c / 2 + y / 1000, b - x / 1000, d) for x, y in t.furos], 1000 * t.perfil.tf, t.aco.nome, abertas=("esq", "dir"),
                     quina="" if t.perfil.forma == "I" else "baixo" if t.alma_por_fora else "cima")
    return chapa, mesa


def quantidades(t: tr.Travessas) -> tuple[int, int]:
    """(travessas, parafusos) da barra inteira: nas duas mesas, entre as pontas e nelas."""
    n = 2 * (vaos(t) + 1)
    return n, 2 * len(t.furos) * n if t.presa == tr.PARAFUSADA else 0


def materiais(t: tr.Travessas) -> list[lmd.Linha]:
    chapa, _ = _folhas(t)
    n, m = quantidades(t)
    p = lmd.Posicao("P1", "Travessa", [chapa], n=n)
    r = [lmd.Linha("P1", n, f"Travessa {p.medidas}", t.aco_chapa.nome, n * p.peso, lmd._furos_iguais([chapa]))]
    if m:
        cunha = em_cunha(t)
        r.append(lmd.Linha("", m, f"Parafuso ø {lmd.bitola(t.d)} x {parafuso(t).split(' x ')[1]}, porca" + ("" if cunha else " e arruela"), t.classe))
        if cunha:
            r.append(lmd.Linha("", m, f"Arruela em cunha, {lmd._num(100 * inclinacao(t))} %, para parafuso ø {lmd.bitola(t.d)}", "ASTM F436"))
    return r


def notas(t: tr.Travessas) -> list[str]:
    n = vaos(t)
    r = ["Medidas em milímetros.", f"Barra de {lmd._mm(t.comprimento)}, com travessas a cada {lmd._mm(t.passo)}, de eixo a eixo. Em cada mesa, {n - 1} entre as pontas e uma em cada ponta."]
    if t.presa == tr.SOLDADA:
        eletrodo = next((e for e, fw in lmd.lig.eletrodos().items() if fw == t.fw), f"fw = {lmd._num(t.fw)} MPa")
        r += [f"Soldas em filete pela AWS A2.4, com a perna em mm; eletrodo {eletrodo}.", "Em cada mesa, cordão na ponta da travessa e nas duas bordas que cobrem a mesa."]
    else:
        r.append(DA_PROTENSAO)
        if em_cunha(t):
            r += [f"Arruela em cunha sob cada porca, na face de dentro da mesa do U, inclinada {lmd._num(100 * inclinacao(t))} %, com a parte fina do lado da alma.",
                  *(["Aparar a arruela em cunha do lado da alma, para não subir na curva do perfil."] if aparada(t) else []),
                  "Comprimento do parafuso já com a arruela em cunha."]
        else:
            r.append("Comprimento do parafuso com uma arruela, do lado da porca.")
    return r


def _pecas(f: _Papel, t: tr.Travessas, y: float, longe: float) -> None:
    """A chapa e a mesa furada, e embaixo a lista, os símbolos e as notas."""
    k = 10.0 * lmd.ESCALA_CHAPA
    chapa, mesa = _folhas(t)
    alto = max(1000 * q.altura / k for q in (chapa, mesa) if q is not None)
    x, fundo = 1.5, y
    for titulo, q in (("DET. P1", chapa), ("FURAÇÃO: mesa dos perfis", mesa)):
        if q is None:
            continue
        _e, _b, d, _c = lmd._solta(f, q, x, y - alto)
        t0 = y - alto - 1.9
        lmd._titulo(f, titulo, f"ESCALA 1:{lmd.ESCALA_CHAPA}", x - 1.3, t0)
        if q is mesa:
            f.texto(vd.N_TEXTOS, f"{lmd._furos_iguais([q])} em cada travessa, nas duas mesas de cada perfil", (x - 1.3, t0 - 0.72))
        x, fundo = max(d, x - 1.3 + lmd.largura(titulo, 0.3)) + 2.8, min(fundo, t0 - 1.04)
    _embaixo(f, materiais(t), notas(t), fundo - 0.9, t.d if mesa is not None else 0.0)


def _embaixo(f: _Papel, lista: list[lmd.Linha], textos: list[str], y: float, d: float) -> None:
    ao_lado, fim = lmd._tabela(f, lista, 0.0, y)
    if d:
        lmd._simbologia_de(f, [(d + tr.FOLGA_DO_FURO, d)], ao_lado + 0.8, y)
    for texto in textos:
        fim -= 0.42
        f.texto(vd.N_TEXTOS, texto, (0.0, fim))


# ------------------------------------------------------------------------------------------------ chapas entre dois perfis encostados nelas
def documento_espacadoras(e: tr.Espacadoras, nome: str, completo: bool = True) -> dd.DocumentoDesenho:
    """A barra vista de lado, com as chapas por trás do perfil da frente, e o corte."""
    nome, s, alto_m = nome or "Chapas espaçadoras", e.perfil, e.altura / 1000
    E = _escala(2 * e.passo + cd.CHAPA / 1000 + 0.2, alto_m)
    f, k, por_cm = _novo(E), 100.0 / E, 10.0 * E
    meia, alto, passa = cd.CHAPA / 2000 * k, s.h * k, (alto_m - s.h) / 2 * k
    eixos, fim = _trecho(f, e, k, meia)
    for y in (0.0, alto):
        f.linha(vd.N_TEXTOS, (0.0, y), (fim, y))
    for y in ([alto - s.tf * k] if s.forma == "2L" else [s.tf * k, alto - s.tf * k]):                # a aba ou as mesas, que vêm para a frente
        f.linha(vd.N_TEXTOS, (0.0, y), (fim, y))
    for x in (0.0, fim):
        lmd._zigue(f, (x, 0.0), (x, alto))
    for c in eixos:
        f.oculta([(c - meia, 0.0), (c - meia, alto)])
        f.oculta([(c + meia, 0.0), (c + meia, alto)])
        if passa > 1e-6:
            f.poli(vd.N_TEXTOS, [(c - meia, 0.0), (c - meia, -passa), (c + meia, -passa), (c + meia, 0.0)])
            f.poli(vd.N_TEXTOS, [(c - meia, alto), (c - meia, alto + passa), (c + meia, alto + passa), (c + meia, alto)])
        if e.parafuso:
            furo = e.parafuso + tr.FOLGA_DO_FURO
            lmd._simbolo_do_furo(f, (c, alto / 2), furo / 2000 * k, furo)
    _no_eixo(f, eixos, meia, -passa, alto + passa, por_cm)
    f.cadeia([0.0, alto], 0.0, (-1, 0), 0.45, por_cm)
    f.corte_a_prumo(eixos[1], -passa - 1.15, alto + passa + 0.25)
    sobe = alto + passa + 1.5
    x = (eixos[0] + eixos[1]) / 2
    f.chamada(lmd._curto(s.nome.split(" (")[0]), (x - 0.5, sobe), (x - 1.0, alto), direita=False)
    chapa = f"P1 - Ch {lmd._num(max(e.altura, cd.CHAPA))}x{lmd._num(min(e.altura, cd.CHAPA))}x{lmd._num(1000 * s.folga)}mm"
    onde = (eixos[2] + meia + 0.9, sobe)
    f.chamada(chapa, onde, (eixos[2] + meia, alto + passa if passa > 1e-6 else alto * 0.8))
    if not e.parafuso:
        lmd._simbolo_de_solda(f, (eixos[1] + 0.5 * meia, alto), (eixos[1] + meia + 0.7, sobe), lmd.Cordao("Chapa", "Perfil", e.perna, True, 2, (0, 0, 0), ""))
    base = -passa - 2.3
    lmd._titulo(f, "ELEVAÇÃO", f"ESCALA 1:{E}", 0.0, base)
    fundo, _ = _corte_da_espacadora(f, e, max(fim, onde[0] + lmd.largura(chapa)) + 2.6, alto / 2, base)
    if completo:
        k5, folha = 10.0 * lmd.ESCALA_CHAPA, _folha_da_espacadora(e)
        y = fundo - 1.0 - 1000 * folha.altura / k5
        lmd._solta(f, folha, 1.5, y)
        lmd._titulo(f, "DET. P1", f"ESCALA 1:{lmd.ESCALA_CHAPA}", 0.2, y - 1.9)
        _embaixo(f, materiais_das_espacadoras(e), notas_das_espacadoras(e), y - 3.85, e.parafuso)
    return _fechar(f, nome, E)


def _corte_da_espacadora(f: _Papel, e: tr.Espacadoras, x0: float, meio: float, base: float) -> tuple[float, float]:
    s, E = e.perfil, 5
    k = 1 / (10 * E)
    h, b, folga = 1000 * s.h, 1000 * s.b, 1000 * s.folga
    y0 = max(meio - h * k / 2, base + 2.6 + (e.altura - h) / 2 * k)
    em = lambda q: (x0 + (q[0] + b / 2) * k, y0 + (q[1] + h / 2) * k)  # noqa: E731
    for corpo in pf.contornos(pf.perfil(s.nome)):
        q = [em((1000 * x, 1000 * y)) for x, y in corpo.contorno]
        f.cheia(q, lmd.CINZA)
        f.poli(vd.N_TEXTOS, q, fechada=True)
    q = [em(v) for v in ((-folga / 2, -e.altura / 2), (folga / 2, -e.altura / 2), (folga / 2, e.altura / 2), (-folga / 2, e.altura / 2))]
    f.poli(vd.N_TEXTOS, q, fechada=True)
    fim = x0 + b * k
    if e.parafuso:
        d, fora = e.parafuso, folga / 2 + 1000 * s.tw
        for lado, trechos in ((-1, ((0.0, 0.65 * d, 0.85 * d),)), (1, ((0.0, lmd.ARRUELA, d), (lmd.ARRUELA, lmd.ARRUELA + 0.9 * d, 0.85 * d), (lmd.ARRUELA + 0.9 * d, lmd.ARRUELA + 1.15 * d, d / 2)))):
            for de, ate, r in trechos:
                f.poli(vd.N_TEXTOS, [em(v) for v in ((lado * (fora + de), -r), (lado * (fora + ate), -r), (lado * (fora + ate), r), (lado * (fora + de), r))], fechada=True)
        texto = parafuso_da_espacadora(e)
        alvo = em((fora + lmd.ARRUELA + 0.9 * d, -0.5 * d))
        onde = (max(fim, alvo[0]) + 0.5, alvo[1] - 0.8)
        f.chamada(texto, onde, alvo)
        fim = onde[0] + lmd.largura(texto)
    y1 = y0 - (e.altura - h) / 2 * k
    f.cadeia([y0, y0 + h * k], x0, (-1, 0), 0.45, 1 / k)
    m = x0 + b * k / 2
    f.cadeia([m - folga / 2 * k, m + folga / 2 * k], y1, (0, -1), 0.45, 1 / k)
    f.cadeia([x0, x0 + b * k], y1, (0, -1), 1.05, 1 / k)
    pe = min(base, y1 - 2.1)
    lmd._titulo(f, "CORTE A-A", f"ESCALA 1:{E}", x0, pe)
    return pe - 0.4, fim


def _folha_da_espacadora(e: tr.Espacadoras) -> lmd.Folha:
    a, c = e.altura / 1000, cd.CHAPA / 1000
    return lmd.Folha([(0, 0), (c, 0), (c, a), (0, a)], [(c / 2, a / 2, (e.parafuso + tr.FOLGA_DO_FURO) / 1000)] if e.parafuso else [], 1000 * e.perfil.folga, tr.A36.nome)


def materiais_das_espacadoras(e: tr.Espacadoras) -> list[lmd.Linha]:
    """Só as chapas entre as pontas: as das pontas são da ligação de lá."""
    n, folha = vaos(e) - 1, _folha_da_espacadora(e)
    p = lmd.Posicao("P1", "Chapa", [folha], n=n)
    r = [lmd.Linha("P1", n, f"Chapa {p.medidas}", tr.A36.nome, n * p.peso, lmd._furos_iguais([folha]))]
    if e.parafuso:
        r.append(lmd.Linha("", n, f"Parafuso ø {lmd.bitola(e.parafuso)} x {parafuso_da_espacadora(e).split(' x ')[1]}, porca e arruela", e.classe))
    return r


def notas_das_espacadoras(e: tr.Espacadoras) -> list[str]:
    r = ["Medidas em milímetros.", f"Barra de {lmd._mm(e.comprimento)}, com chapas a cada {lmd._mm(e.passo)}, de eixo a eixo: {vaos(e) - 1} entre as pontas.",
         "As pontas da barra são outra ligação e não estão neste detalhe."]
    if not e.parafuso:
        r.append(f"Soldas em filete pela AWS A2.4, com a perna em mm; eletrodo {e.eletrodo}, nas duas bordas de cada perfil.")
    elif e.protendido:
        r.append(DA_PROTENSAO)
    if e.parafuso:
        r.append("Comprimento do parafuso com uma arruela, do lado da porca.")
    return r
