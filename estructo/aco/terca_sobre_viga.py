"""MET.9y: a terça de perfil I apoiada na viga pela mesa de baixo, com quatro parafusos por ela e pela mesa de cima da viga (D-4073). Sem Qt.

A ligação é a «viga sobre o apoio» da calculadora (MET.14k), com as medidas de `ligacao_assento.sugerir`: a que se verifica é a que vai ao 3D. A terça que passa
pelo apoio, ou que acaba nele sozinha, leva duas filas de parafusos, uma de cada lado da alma da viga; das duas terças que se encontram ali, cada uma leva uma.
A força ao longo da viga entra pela telha, na mesa de cima da terça, e a tomba: quem resiste é a alma da terça dobrada para fora do plano ou, com enrijecedor, ele.
O momento da calha do beiral, em torno do eixo da terça, soma-se a esse tombamento (D-4075).

Forças em kN como em `suporte_terca`: `p` perpendicular à viga, para baixo positiva; `t` ao longo da viga; `a` ao longo da terça. As contas são em mm e MPa.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import ligacao_assento as ass
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lg
from estructo.aco.barra_carregada import Verificacao, _Pior
from estructo.aco.barras import NaoPrevisto, Passo
from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.aco.materiais import GAMA_A1, GAMA_A2, Aco, E
from estructo.aco.secoes import SecaoAco
from estructo.aco.suporte_terca import NA_TERCA

PARAFUSOS = "Parafusos do suporte da terça"
FURO_NA_TERCA, FURO_NA_VIGA = "Furos da mesa da terça", "Furos da mesa da viga"
MESA_DA_TERCA, MESA_DA_VIGA = "Mesa da terça puxada pelos parafusos", "Mesa da viga puxada pelos parafusos"
ALMA_DA_TERCA, TOMBA = "Alma da terça no apoio", "Tombamento da terça"
ALMA_DA_VIGA, TOMBA_A_VIGA = "Alma da viga embaixo da terça", "Alma da viga dobrada pela terça"
ENRIJECEDOR, SOLDA = "Enrijecedor da terça no apoio", "Solda do enrijecedor da terça"
TERCA_FURADA, VIGA_FURADA = "Terça na seção dos furos", "Viga na seção dos furos"
FORCA_NA_TERCA = "Terça com a força ao longo dela"         # o momento dela até a mesa de baixo
SEM, NA_DE_CIMA, NAS_DUAS = "sem enrijecedor", "na terça", "na terça e na viga"      # os enrijecedores, na ordem em que se tentam
RS = 0.85                                                   # Anexo C, C.2.3: tudo o que desce passa pela alma que balança
NOCIONAL = 0.003                                            # da força para baixo, atravessada, pela alma fora do prumo (4.10.7.1.1)
FOLGA_DO_FURO = 2.0                                         # mm a mais que o furo-padrão na área líquida (5.2.4.1)


@dataclass(frozen=True)
class Apoiada:
    """A ligação montada, com as medidas da calculadora."""
    parametros: lt.Parametros
    enrijecida: str

    @property
    def duas(self) -> bool:
        return self.parametros.assento.duas

    @property
    def x(self) -> float:
        """mm, do eixo da viga à fila de parafusos."""
        return max(x for x, _y in self.parametros.furos.posicoes)

    @property
    def y(self) -> float:
        """mm, da alma da terça à coluna."""
        return max(y for _x, y in self.parametros.furos.posicoes)

    @property
    def filas(self) -> int:
        """Em cada terça."""
        return 1 if self.duas else 2


def montar(terca: lt.Barra, viga: lt.Barra, diametro: float, classe: str, duas: bool, segue: bool, enrijecida: str = SEM, aco_da_chapa: Aco | None = None,
           furo: float = 0.0, alem: float = 0.0) -> Apoiada:
    """`diametro` e `furo`: mm; zero no furo: o padrão. `segue`: a terça passa pelo apoio; senão, tem ao menos `alem` mm depois do eixo da viga."""
    if terca.secao.forma != "I" or viga.secao.forma != "I":
        raise NaoPrevisto("a terça se apoia pela mesa de baixo na mesa de cima de uma viga em perfil I")
    q = ass.Assento(enrijecedor=0.0 if enrijecida == SEM else 1.0, duas=duas, segue=segue or duas)
    try:
        p = lt.sugerir(lt.SOBRE, terca, viga, apoio=lt.NA_MESA_DA_VIGA, assento=q, d_max=diametro)
    except LigacaoInvalida as motivo:
        raise NaoPrevisto(str(motivo)) from None
    if enrijecida != NAS_DUAS:
        p.enrijecedores = 0.0
    if aco_da_chapa is not None:
        p.aco_chapa = aco_da_chapa
    p.assento.sobra = max(p.assento.sobra, alem)
    s = Apoiada(p, enrijecida)
    p.furos.d, p.furos.classe, p.furos.folga = diametro, classe, (furo or diametro + 1.5) - diametro
    borda = lg.borda_minima(diametro)
    for quem, meia in (("terça", 500 * lt._mesas(terca.secao)[1][0] - s.y), ("viga", 500 * lt._mesas(viga.secao)[0][0] - s.x)):  # noqa: SLF001
        if meia < borda - 1e-6:
            raise NaoPrevisto(f"a mesa da {quem} é estreita para o parafuso: ele pede {borda:.0f} mm até a borda. Use um parafuso menor ou um perfil de mesa mais larga")
    return s


# --- resistências ----------------------------------------------------------------------------------------------------
def tracao_na_mesa(t: float, fy: float, b: float, a: float, p: float, d: float, furo: float, resistente):
    """kN: quanto o parafuso puxa a mesa sem a alavanca, no limite da 6.3.5.4 resolvida para a força. `resistente`: o que o parafuso aguenta à tração, já com o
    corte; `b` e `a`: do meio da alma ao parafuso e dele à borda; `p`: a largura tributária. Com fy no lugar de fu, como na casca elastoplástica (D-4073)."""
    b1, a1, delta = b - d / 2, min(a, 1.25 * b) + d / 2, 1 - furo / p
    rho = b1 / a1
    um = p * fy * t * t / (4 * b1 * GAMA_A1) / 1e3                                    # α = 0: uma charneira só, na alma
    resistente = np.asarray(resistente, float)
    # β = (B/T − 1)/ρ e T = um·(1 + δα), com δα = β/(1 − β)
    com_alavanca = (um + resistente / rho) / (1 + 1 / rho)
    return np.minimum(resistente, np.where(resistente <= um, resistente, np.minimum(com_alavanca, um * (1 + delta))))


def alma_ao_tombar(s: SecaoAco, aco: Aco, contato: float, lados: Sequence[float]) -> tuple[float, float]:
    """(kN·mm, mm): o momento que dobra a alma para fora do plano no pé dela e a largura que trabalha. A força que entra pela mesa de cima se espalha a 45° até o
    apoio, sem passar da ponta da terça. `contato`: mm que ela se apoia; `lados`: mm de terça além dele, para cada lado (D-4073)."""
    largura = contato + sum(min(x, 1000 * s.h) for x in lados)
    return largura * (1000 * s.tw) ** 2 / 4 * aco.fy / GAMA_A1 / 1e3, largura


def _torcao_da_mesa(b: float, t: float, aco: Aco) -> float:
    """kN·mm: a torção plástica da mesa de `b` × `t` mm, que leva para o apoio o momento do pé da alma ao lado dele."""
    return aco.fy / math.sqrt(3) * b * t * t / 2 / GAMA_A1 / 1e3


def alma_da_terca_ao_tombar(s: SecaoAco, aco: Aco, apoiada: float, lados: Sequence[float]) -> tuple[float, float]:
    """(kN·mm, mm): como `alma_ao_tombar`, mas fora do apoio a mesa de baixo está solta, e a alma de cada lado só trabalha até o que essa mesa aguenta torcida.
    O momento pode chegar todo por um lado do apoio, e dali entra nele a 45°. Sem esses limites a conta passava do colapso da casca (D-4075)."""
    por_mm = alma_ao_tombar(s, aco, 1.0, ())[0]
    b, t = (1000 * x for x in lt._mesas(s)[1])  # noqa: SLF001
    cabe = _torcao_da_mesa(b, t, aco) / por_mm
    return alma_ao_tombar(s, aco, min(apoiada, 1000 * s.h), [min(x, cabe) for x in lados])


def alma_da_viga_ao_dobrar(s: SecaoAco, aco: Aco, largura: float, ate_a_ponta: float, vizinhas: tuple[float, float] = (math.inf, math.inf)) -> float:
    """kN·mm que a mesa da viga recebe em torno do eixo dela, com a terça de `largura` mm. A alma embaixo da terça se dobra e a mesa, torcida, leva o resto para
    os dois lados, ou para um só perto da ponta; a alma toda não passa da largura a 45°, nem do meio do caminho às terças vizinhas,
    a `vizinhas` mm desta (D-4074). As vigas esbeltas da casca chegaram a essa soma (D-4073)."""
    b, t = (1000 * x for x in lt._mesas(s)[0])  # noqa: SLF001
    ponta, h = max(0.0, ate_a_ponta - largura / 2), 1000 * s.h
    da_mesa = _torcao_da_mesa(b, t, aco)
    embaixo, alma = alma_ao_tombar(s, aco, largura, ())[0], alma_ao_tombar(s, aco, 1.0, ())[0]
    v, w = (max(0.0, x - largura / 2) for x in vizinhas)

    def soma(um: float, outro: float) -> float:                     # `um`: até a vizinha do lado sem ponta; `outro`: do lado dela
        lados = min(h, um), min(ponta, outro)
        return min(alma_ao_tombar(s, aco, largura, lados)[0], embaixo + min(da_mesa, alma * lados[0]) + (min(da_mesa, alma * lados[1]) if ponta >= h else 0.0))
    return min(soma(v, w), soma(w, v))                              # não se sabe de que lado está a ponta: vale a pior das duas arrumações


def alma_apertada(s: SecaoAco, aco: Aco, ln, na_ponta: bool):
    """kN: o menor entre o escoamento local (5.7.3) e o enrugamento da alma (5.7.4), com a força em `ln` mm."""
    h, tw, tf = 1000 * s.h, 1000 * s.tw, 1000 * s.tf
    k, ln = tf + 1000 * s.raio, np.asarray(ln, float)
    escoa = 1.10 * ((2.5 if na_ponta else 5.0) * k + ln) * aco.fy * tw / GAMA_A1 / 1e3
    raiz, r, x = math.sqrt(E * aco.fy * tf / tw), (tw / tf) ** 1.5, ln / h
    forma = np.where(x <= 0.2, 1 + 3 * x * r, 1 + (4 * x - 0.2) * r) if na_ponta else 1 + 3 * x * r
    return np.minimum(escoa, (0.33 if na_ponta else 0.66) * tw * tw * forma * raiz / GAMA_A1 / 1e3)


def contato(m: float, forca, tw: float, meia: float, comeco: float = 0.0, um_lado: bool = False):
    """mm, da face da alma da viga até onde a mesa dela, que aguenta `m` (kN·mm) de cada lado, leva a `forca` (kN). `meia`: da face da alma à borda da mesa;
    `comeco`: a terça só começa ali; `um_lado`: a que acaba no apoio."""
    f = np.maximum(np.asarray(forca, float), 1e-9)
    # força uniforme em c: de um lado F·c/2 = m; dos dois, F·c²/(2c + tw)/2 = m
    c = 2 * m / f if um_lado else (2 * m + np.sqrt(4 * m * m + 2 * f * m * tw)) / f
    return np.clip(c, comeco, meia)


def secao_furada(s: SecaoAco, aco: Aco, mesa: int, furo: float, n, m) -> tuple[np.ndarray, float, float]:
    """(aproveitamento, Mrd em kN·m, Nrd em kN) da seção com dois furos na mesa (0: a de cima), pela 5.4.2.6 e pela 5.2.2; `n`: tração positiva;
    `m`: kN·m, positivo quando puxa a mesa furada."""
    b, t = lt._mesas(s)[mesa]  # noqa: SLF001
    afg, tira = 1e6 * b * t, 2 * (furo + FOLGA_DO_FURO) * 1000 * t
    afn, area = afg - tira, 1e6 * s.area
    nrd = min(area * aco.fy / GAMA_A1, (area - tira) * aco.fu / GAMA_A2) / 1e3
    yt = 1.0 if aco.fy / aco.fu <= 0.8 else 1.1
    mrd = aco.fu * afn / afg * 1e9 * s.wx / GAMA_A1 / 1e6 if aco.fu * afn < yt * aco.fy * afg else math.inf
    return np.maximum(n, 0.0) / nrd + np.maximum(m, 0.0) / mrd, mrd, nrd


# --- verificação -----------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class NoApoio:
    """O que o modelo diz do apoio; m e kN·m."""
    reservas: tuple[tuple[float, float, float] | None, ...]          # de cada terça: aproveitamento, Mrd e vão; None: não recebe momento do apoio
    na_ponta: bool = False                                  # a viga acaba perto
    na_terca: bool = True                                   # o momento em torno do eixo da viga fica na terça que passa; senão torce a viga
    a_forca_fica: bool = True                               # quando torce: o momento da força `a` até a mesa de baixo fica na terça; senão, passa pelos parafusos
    ate_a_ponta: float = math.inf                           # mm, do eixo da terça à ponta mais próxima da viga
    vizinhas: tuple[float, float] = (math.inf, math.inf)    # mm, do eixo da terça ao meio do caminho até as vizinhas na mesma viga


def torque(s: Apoiada, p, a) -> np.ndarray:
    """kN·m em torno do eixo da viga, por combinação, com a segunda das duas terças do lado de `x`: a força ao longo da terça, que chega no meio dela, e a diferença entre as duas terças."""
    viga, terca = s.parametros.pilar.secao, s.parametros.viga.secao
    p, a = np.asarray(p, float), np.asarray(a, float)
    m = a.sum(axis=1) * (terca.h + viga.h) / 2
    if s.duas:
        m = m + (_onde_apoia(s, p[:, 1]) * p[:, 1] - _onde_apoia(s, p[:, 0]) * p[:, 0]) / 1e3
    return m


def _par(s: Apoiada, m):
    """kN: o que o momento `m` (kN·mm) em torno do eixo da viga puxa numa fila de parafusos e aperta do outro lado. De uma fila à outra ou, na terça que só tem
    uma, dela à ponta da terça ou à borda da mesa da viga, o que for mais perto, menos a espessura da mesa com o raio, que é onde a alma se apoia (D-4073)."""
    if not s.duas:
        return m / (2 * s.x)
    viga, terca = s.parametros.pilar.secao, s.parametros.viga.secao
    braco = min(s.x - max(s.parametros.assento.entre_vigas, 1000 * viga.tw) / 2, 500 * viga.b - s.x) - 1000 * (terca.tf + terca.raio)
    if braco <= 0:
        raise NaoPrevisto("a fila de parafusos fica perto demais da borda para passar a força ao longo da terça: use uma viga de mesa mais larga")
    return m / braco


def _onde_apoia(s: Apoiada, p) -> np.ndarray:
    """mm do eixo da viga à reação de cada uma das duas terças: no meio do contato ou, puxada para cima, na fila de parafusos."""
    viga = s.parametros.pilar.secao
    meia = 500 * viga.tw
    return np.where(p > 0, meia + _contato(s, p) / 2, s.x)


def _contato(s: Apoiada, p):
    """mm da face da alma da viga ao fim do contato da terça na mesa dela."""
    q, terca, viga = s.parametros, s.parametros.viga.secao, s.parametros.pilar.secao
    b, t = (1000 * x for x in lt._mesas(viga)[0])  # noqa: SLF001
    if s.enrijecida == NAS_DUAS:                            # a mesa apoia no enrijecedor
        return np.full(np.shape(p), (b - 1000 * viga.tw) / 2)
    faixa = min(1000 * (terca.tw + 5 * terca.tf), 1000 * terca.b)
    m = faixa * t * t / 4 * q.pilar.aco.fy / GAMA_A1 / 1e3
    tw = 1000 * viga.tw
    return contato(m, p, tw, (b - tw) / 2, max(0.0, (q.assento.entre_vigas - tw) / 2) if s.duas else 0.0, s.duas)


def verificar(s: Apoiada, p, t, a, nomes: Sequence[str], no: NoApoio, da_calha=None) -> dict[str, Verificacao]:
    """O pior caso de cada verificação. `p`, `t`, `a`: combinação × terça, uma ou duas. `da_calha`: idem, kN·m em torno do eixo da terça, do peso da calha presa ao lado dela (D-4075)."""
    q, pior = s.parametros, _Pior()
    terca, viga, d, furo = q.viga.secao, q.pilar.secao, q.furos.d, q.furos.d + q.furos.folga
    pontas = 2 if s.duas else 1
    p, t, a, calha = (np.asarray(v, float).reshape(len(nomes), pontas) for v in (p, t, a, np.zeros((len(nomes), pontas)) if da_calha is None else da_calha))
    calha = np.abs(calha) * 1e3                                                                      # kN·mm

    def anotar(nome: str, sd, rd, unidade: str, item: str, modo: str = "", passos=lambda k: ()) -> None:
        sd = np.asarray(sd, float)
        rd = np.broadcast_to(np.asarray(rd, float), sd.shape)
        uso = sd / rd
        k = int(uso.argmax())
        if sd[k] > 1e-9:
            pior(Verificacao(nome, float(sd[k]), float(rd[k]), unidade, float(uso[k]), nomes[k], modo, None, item, tuple(passos(k))))

    na_terca = no.na_terca and not s.duas and no.reservas[0] is not None
    em_torno = np.abs(torque(s, p, a)) * 1e3 if na_terca else np.zeros(len(nomes))                   # kN·mm
    pares = np.zeros((len(nomes), pontas))
    # o que chega à mesa da viga e dobra a alma dela para fora do plano: a diferença entre as duas terças e o que passa pelos parafusos
    na_viga = em_torno if na_terca else torque(s, p, 0 * a) * 1e3
    for j in range(pontas):
        ate_a_mesa = np.abs(a[:, j]) * 500 * terca.h                                                 # a força `a` chega no meio da altura da terça
        if na_terca:
            pares[:, j] = _par(s, em_torno)
        elif not no.a_forca_fica or no.reservas[j] is None:
            pares[:, j] = _par(s, ate_a_mesa)
            na_viga = na_viga + a[:, j] * 500 * terca.h
        elif ate_a_mesa.max() > 1e-3:
            usado, mrd, _vao = no.reservas[j]
            anotar(FORCA_NA_TERCA, usado + ate_a_mesa / 1e3 / mrd, 1.0, "", "D-4073", "Momento da força no apoio somado ao da terça",
                   lambda k, usado=usado, mrd=mrd, m=ate_a_mesa, j=j: (
                       Passo("Força ao longo da terça", float(a[k, j]), "kN"), Passo("M até a mesa de baixo", float(m[k]) / 1e3, "kN·m"),
                       Passo("Aproveitamento da terça", usado, ""), Passo("Mrd da terça", mrd, "kN·m")))
        _uma(s, no, np.abs(t[:, j]), p[:, j], np.abs(a[:, j]), pares[:, j], calha[:, j], anotar)
    # a viga recebe a soma das terças e o que os parafusos puxados apertam do outro lado
    aperta = np.maximum(p, 0.0).sum(axis=1) + (np.abs(t) * 1000 * terca.h + calha).sum(axis=1) / s.y + pares.sum(axis=1)
    na_viga = np.abs(na_viga)
    if s.enrijecida != NAS_DUAS:
        ln = min(1000 * (terca.tw + 5 * terca.tf), 1000 * terca.b)
        rd = float(alma_apertada(viga, q.pilar.aco, ln, no.na_ponta))
        anotar(ALMA_DA_VIGA, aperta, rd, "kN", "8800, 5.7.3 e 5.7.4", "Escoamento ou enrugamento da alma", lambda k: (
            Passo("Força perpendicular à viga", float(p[k].sum()), "kN"), Passo("Largura do contato", ln, "mm")))
        mrd = alma_da_viga_ao_dobrar(viga, q.pilar.aco, 1000 * terca.b, no.ate_a_ponta, no.vizinhas)
        governa = mrd < alma_da_viga_ao_dobrar(viga, q.pilar.aco, 1000 * terca.b, no.ate_a_ponta) - 1e-6
        perto = (Passo("Da terça ao meio do caminho até a vizinha mais próxima", min(no.vizinhas), "mm"),) if governa else ()
        anotar(TOMBA_A_VIGA, np.where(na_viga > 1.0, na_viga / mrd + aperta / rd, 0.0), 1.0, "", "D-4073", "Flexão da alma para fora do plano", lambda k: (
            Passo("M que a terça põe na mesa da viga", float(na_viga[k]) / 1e3, "kN·m"),
            Passo("Mrd da alma com a torção da mesa", mrd / 1e3, "kN·m"), Passo("Força na alma", float(aperta[k]), "kN"), Passo("Frd da alma apertada", rd, "kN"), *perto))
    else:
        t_en, larg = q.enrijecedores, 500 * (viga.b - viga.tw)
        rd = _coluna(viga, q.pilar.aco, t_en, larg, q.aco_chapa, 12 if no.na_ponta else 25)
        anotar(ALMA_DA_VIGA, aperta, rd, "kN", "8800, 5.7.9.4", "Enrijecedores comprimidos com a faixa de alma")
        mrd = t_en * (1000 * viga.b) ** 2 / 6 * q.aco_chapa.fy / GAMA_A1 / 1e3
        anotar(TOMBA_A_VIGA, np.where(na_viga > 1.0, na_viga / mrd + aperta / rd, 0.0), 1.0, "", "8800, 5.7.9.4 e 5.4.2", "Flexão e compressão dos enrijecedores", lambda k: (
            Passo("M que a terça põe na mesa da viga", float(na_viga[k]) / 1e3, "kN·m"), Passo("Mrd dos enrijecedores", mrd / 1e3, "kN·m")))
    if na_terca and em_torno.max() > 1e-3:
        usado, mrd, _vao = no.reservas[0]
        anotar(NA_TERCA, usado + em_torno / 1e3 / mrd, 1.0, "", "D-3777", "Momento do apoio somado ao da terça", lambda k: (
            Passo("Aproveitamento da terça", usado, ""), Passo("M do apoio na terça", float(em_torno[k]) / 1e3, "kN·m"), Passo("Mrd da terça", mrd, "kN·m")))
    return pior.itens


def _uma(s: Apoiada, no: NoApoio, t, p, a, par, calha, anotar) -> None:
    """As contas de cada terça. `par`: kN, de `_par`; `calha`: kN·mm."""
    q = s.parametros
    terca, viga, d, furo, filas = q.viga.secao, q.pilar.secao, q.furos.d, q.furos.d + q.furos.folga, s.filas
    aco_t, aco_v, classe = q.viga.aco, q.pilar.aco, lg.classe(q.furos.classe)
    h, n = 1000 * terca.h, 2 * filas
    (bt, tt), (bv, tv) = (tuple(1000 * x for x in lt._mesas(z)[k]) for z, k in ((terca, 1), (viga, 0)))  # noqa: SLF001
    twt, twv = 1000 * terca.tw, 1000 * viga.tw
    acaba = s.duas or not q.assento.segue
    ponta = (s.x - q.assento.entre_vigas / 2 if s.duas else q.assento.sobra - s.x) if acaba else math.inf          # da fila à ponta da terça
    # o torque da calha chega ao apoio como um par de forças de lado nas mesas: a de cima desce pela alma, a de baixo a equilibra, e os parafusos não levam corte (D-4075)
    da_calha = lambda k: (Passo("M da calha", float(calha[k]) / 1e3, "kN·m"),) if calha[k] > 1e-3 else ()  # noqa: E731
    # parafusos: a reação de quem tomba fica perto da alma, e o braço é da coluna puxada até ela (D-4073)
    tomba, sobe = t * h + calha, np.maximum(-p, 0.0)
    puxa = sobe / n + tomba / s.y / filas + par / 2
    corta = np.hypot(t, a) / n
    uma = lambda f: (lg.tracao(1.0, d, classe) if f else lg.corte(1.0, d, classe, pega=tt + tv)).rd  # noqa: E731
    ftrd, fvrd = uma(True), uma(False)
    sobra = ftrd * np.sqrt(np.maximum(1 - (corta / fvrd) ** 2, 1e-12))                                   # 6.3.3.4
    anotar(PARAFUSOS, np.sqrt((puxa / ftrd) ** 2 + (corta / fvrd) ** 2), 1.0, "", "8800, 6.3.3.4", "Tração e corte no parafuso", lambda k: (
        Passo("Tração em cada parafuso", float(puxa[k]), "kN"), Passo("Ft,rd", ftrd, "kN"), Passo("Corte em cada parafuso", float(corta[k]), "kN"),
        Passo("Fv,rd", fvrd, "kN"), Passo("Braço dos parafusos", s.y, "mm"), *da_calha(k)))
    # as mesas, com a alavanca
    entre = 2 * s.x if filas == 2 else math.inf
    for nome, esp, aco, b, borda, fora, dentro in (
            (MESA_DA_TERCA, tt, aco_t, s.y, bt / 2 - s.y, ponta, entre),
            (MESA_DA_VIGA, tv, aco_v, s.x, bv / 2 - s.x, no.ate_a_ponta - s.y, 2 * s.y)):
        largura = min(fora, 1.75 * b) + min(dentro / 2, 1.75 * b)
        rd = tracao_na_mesa(esp, aco.fy, b, borda, largura, d, furo, sobra)
        anotar(nome, puxa, rd, "kN", "8800, 6.3.5.4", "Flexão da mesa com a alavanca", lambda k, b=b, largura=largura, borda=borda: (
            Passo("b", b, "mm"), Passo("a", borda, "mm"), Passo("Largura tributária", largura, "mm"), Passo("Tração em cada parafuso", float(puxa[k]), "kN"), *da_calha(k)))
    # contato dos furos: a menor distância livre, em qualquer direção da força
    livre_t = min(bt / 2 - s.y, ponta, 2 * s.y - furo / 2, entre - furo / 2) - furo / 2
    livre_v = min(bv / 2 - s.x, no.ate_a_ponta - s.y, 2 * s.x - furo / 2, 2 * s.y - furo / 2) - furo / 2
    for nome, esp, aco, livre in ((FURO_NA_TERCA, tt, aco_t, livre_t), (FURO_NA_VIGA, tv, aco_v, livre_v)):
        r = lg.contato(1.0, livre, d, esp, aco.fu)
        anotar(nome, corta, r.rd, "kN", "8800, 6.3.3.3", "Pressão de contato no furo", lambda k, r=r: r.passos)
    # a alma da terça
    desce = np.maximum(p, 0.0) + par
    c = _contato(s, desce)
    ln = np.maximum(c - max(0.0, (q.assento.entre_vigas - twv) / 2), 0.0) if s.duas else 2 * c + twv
    na_ponta = s.duas or acaba and q.assento.sobra < h
    rd = alma_apertada(terca, aco_t, ln, na_ponta)
    if s.enrijecida == SEM:
        anotar(ALMA_DA_TERCA, desce, rd, "kN", "8800, 5.7.3 e 5.7.4", "Escoamento ou enrugamento da alma", lambda k: (
            Passo("Largura do contato", float(ln[k]), "mm"),))
        apoiada = (bv - q.assento.entre_vigas) / 2 if s.duas else bv
        lados = (0.0, h) if s.duas else (h, h) if q.assento.segue else (0.0, h)          # o toco além do apoio, sem carga, não conta
        mrd, largura = alma_da_terca_ao_tombar(terca, aco_t, apoiada, lados)
        # quem empurra para baixo sai do prumo com a mesa de cima (Anexo C, C.2.3), mesmo sem força atravessada
        empurra = np.maximum(p, 0.0)
        tomba = np.maximum(t, NOCIONAL * empurra) * h + calha
        rigidez = 3 * E * largura * twt ** 3 / 12 / h ** 3 / 1e3                          # kN/mm, da alma em balanço
        critica = RS * rigidez * h
        b2 = 1 / np.maximum(1 - empurra / critica, 1e-9)
        uso = np.where(empurra < critica, desce / rd + b2 * tomba / mrd, math.inf)
        anotar(TOMBA, np.where(tomba > 1e-9, uso, 0.0), 1.0, "", "D-4073 e 8800, C.2.3", "Flexão da alma para fora do plano", lambda k: (
            Passo("Força ao longo da viga", float(t[k]), "kN"), Passo("M no pé da alma", float(tomba[k]) / 1e3, "kN·m"), Passo("B2", float(b2[k]), ""),
            Passo("Largura da alma que trabalha", largura, "mm"), Passo("Mrd da alma", mrd / 1e3, "kN·m"),
            Passo("Força perpendicular à viga", float(p[k]), "kN"), Passo("Frd da alma apertada", float(rd[k]), "kN"), *da_calha(k)))
        return
    esp, larg = q.assento.enrijecedor, 500 * (min(b for b, _ in lt._mesas(terca)) - terca.tw)  # noqa: SLF001
    nrd = _coluna(terca, aco_t, esp, larg, q.aco_chapa, 12 if na_ponta else 25)
    z = twt / 2 + larg
    w = esp * (2 * z) ** 3 / 12 / z
    mrd = w * q.aco_chapa.fy / GAMA_A1 / 1e3
    if esp < max(tt / 2, larg / 16) or larg / esp > 0.56 * math.sqrt(E / q.aco_chapa.fy):
        raise NaoPrevisto("o enrijecedor da terça é fino demais (NBR 8800, 5.7.9.5)")
    anotar(ENRIJECEDOR, desce / nrd + tomba / mrd, 1.0, "", "8800, 5.7.9.4 e 5.4.2", "Compressão e flexão dos dois enrijecedores", lambda k: (
        Passo("Espessura", esp, "mm"), Passo("Força perpendicular à viga", float(p[k]), "kN"), Passo("Nrd", nrd, "kN"),
        Passo("M do tombamento", float(tomba[k]) / 1e3, "kN·m"), Passo("Mrd", mrd / 1e3, "kN·m"), *da_calha(k)))
    # na mesa de baixo, quatro cordões do chanfro à borda, com o tombamento e o que a alma não leva sozinha (5.7.9.3); na alma, quatro em toda a altura
    reto = larg - q.chanfro
    meio = z - reto / 2
    na_mesa = tomba * z / (4 * (reto ** 3 / 12 + reto * meio ** 2)) + np.hypot(np.maximum(desce - rd, 0.0), t) / (4 * reto)
    na_alma = tomba / (2 * meio) / (2 * (h - 2 * tt - 2 * q.chanfro))
    metal, chapa = 0.6 * q.fw * q.solda_alma / lg.GAMA_W2 / 1e3, 0.6 * q.aco_chapa.fy * esp / GAMA_A1 / 2 / 1e3
    anotar(SOLDA, 1e3 * np.maximum(na_mesa, na_alma), 1e3 * min(metal, chapa), "kN/m", "8800, 6.2.5", "Metal da solda" if metal <= chapa else "Chapa junto da solda", lambda k: (
        Passo("Garganta", q.solda_alma, "mm"), Passo("Cordão na mesa", reto, "mm"), Passo("Na mesa de baixo", 1e3 * float(na_mesa[k]), "kN/m"), Passo("Na alma", 1e3 * float(na_alma[k]), "kN/m"), *da_calha(k)))


def _coluna(s: SecaoAco, aco: Aco, t: float, larg: float, chapa: Aco, quantas: int) -> float:
    """kN: 5.7.9.4, os dois enrijecedores de `t` × `larg` mm com `quantas` espessuras de alma, no comprimento de 0,75 da altura."""
    tw, h, fy = 1000 * s.tw, 1000 * (s.h - 2 * s.tf), min(aco.fy, chapa.fy)
    area, inercia = 2 * t * larg + quantas * tw * tw, t * (2 * larg + tw) ** 3 / 12
    ne = math.pi ** 2 * E * inercia / (0.75 * h) ** 2
    return float(ba.fator_chi(math.sqrt(area * fy / ne)) * area * fy / GAMA_A1 / 1e3)
