"""MET.14l2c: as travessas que unem dois perfis iguais numa barra só (componentes S85 e 1046 do Tekla). Sem Qt; barra em m e kN, chapas em mm, aços em MPa.

Dois perfis U ou I, afastados e no mesmo plano, com chapas nas mesas, na frente e atrás. A NBR 8800:2024 (5.3.6.4) manda tirar a força de flambagem da barra composta de
análise de estabilidade ou de procedimento aceito; é o da EN 1993-1-1:2005, 6.4, que o pilar treliçado já usa (D-3144). Dele saem a força em cada perfil e o cortante que
as travessas passam de um ao outro (D-4277). Encostados numa chapa espaçadora, os dois perfis são os de 5.3.6.3, e a ligação de cada chapa é a de `cantoneira_dupla` (D-3440)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.aco import barras as ba
from estructo.aco import cantoneira_dupla as cd
from estructo.aco import chapa_de_no as cn
from estructo.aco import ligacoes as lig
from estructo.aco import monossimetricas as mono
from estructo.aco import pilar_trelicado as pt
from estructo.aco.escada_central import chapa_em_pe
from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.aco.materiais import GAMA_A2, Aco, E
from estructo.aco.secoes import SecaoAco

SOLDADA, PARAFUSADA = "soldada", "parafusada"
A36 = Aco("ASTM A36", 250.0, 400.0)
FOLGA_DO_FURO = 1.5                                         # mm, furo-padrão
ALEM_DO_CORDAO = 3.0                                        # mm, da chapa espaçadora além da perna


@dataclass(frozen=True)
class Forcas:
    """De cálculo, na barra inteira: `n` positivo é compressão (kN); `m` e `v`, no plano das travessas (kN·m, kN)."""
    n: float = 0.0
    m: float = 0.0
    v: float = 0.0


@dataclass
class Travessas:
    perfil: SecaoAco
    aco: Aco
    largura: float                                          # mm, de fora a fora dos dois perfis
    comprimento: float                                      # m
    passo: float                                            # m, de eixo a eixo das travessas
    altura: float                                           # mm, da chapa, ao longo da barra
    t: float                                                # mm
    sobrepoe: float                                         # mm, da chapa em cada mesa
    alma_por_fora: bool = True                              # no U: mesas viradas uma para a outra; senão, as costas
    aco_chapa: Aco = A36
    presa: str = SOLDADA
    perna: float = 5.0                                      # mm, na ponta da chapa e nas duas bordas que cobrem a mesa
    fw: float = 485.0
    furos: tuple[tuple[float, float], ...] = ()             # em cada ponta: (mm da borda da mesa junto do vão, para fora; mm do meio da altura)
    d: float = 15.9
    classe: str = "ASTM A325"
    k: float = 1.0                                          # flambagem no plano das travessas
    outro_plano: float | None = None                        # m, comprimento de flambagem no plano da alma; nada = o da barra
    casos: dict[str, Forcas] = field(default_factory=dict)

    @property
    def vao(self) -> float:
        """mm, entre as mesas dos dois perfis: o trecho da chapa que nenhum deles apoia."""
        return self.largura - 2000 * self.perfil.b

    @property
    def furo(self) -> float:
        """mm, o que cada furo desconta (5.2.4.1)."""
        return self.d + FOLGA_DO_FURO + cn.ALEM_DO_FURO

    @property
    def h0(self) -> float:
        """m, entre os centros de gravidade."""
        s, fora = self.perfil, self.largura / 1000
        if s.forma == "I":
            return fora - s.b
        return fora - 2 * s.xg if self.alma_por_fora else fora - 2 * (s.b - s.xg)


@dataclass(frozen=True)
class NoCaso:
    """O que as travessas e os perfis levam num caso."""
    nome: str
    forcas: Forcas
    m: float                                                # kN·m, com a curvatura inicial e a 2ª ordem
    v: float                                                # kN, na barra
    banzo: float                                            # kN, no perfil mais comprimido
    m_banzo: float                                          # kN·m, em cada perfil, na travessa
    travessa: float                                         # kN, o cortante de cada chapa
    fora: bool                                              # passou da força crítica


@dataclass(frozen=True)
class Resultado:
    ief: float                                              # m⁴
    sv: float                                               # kN
    ncr: float                                              # kN
    casos: tuple[NoCaso, ...]
    verificacoes: tuple[tuple[str, str, lig.Conferencia], ...]              # (onde, caso, conta)

    @property
    def ok(self) -> bool:
        return all(c.ok for _, _, c in self.verificacoes)


def _livre_da_alma(s: SecaoAco, alma_por_fora: bool, d: float) -> tuple[tuple[float, float], ...]:
    """mm da borda da mesa junto do vão: onde cabe o centro do parafuso, com a porca (um diâmetro para cada lado) fora da alma e, no I, do raio de concordância. No U, a mesa
    inclinada leva arruela em cunha (D-4277)."""
    b, tw, folga = 1000 * s.b, 1000 * s.tw, d + 1000 * s.raio
    if s.forma == "I":
        return (0.0, (b - tw) / 2 - folga), ((b + tw) / 2 + folga, b)
    return ((0.0, b - tw - folga),) if alma_por_fora else ((tw + folga, b),)


def conferir(t: Travessas) -> None:
    s = t.perfil
    if s.forma not in ("U", "I") or s.mesas:
        raise LigacaoInvalida("as travessas unem dois perfis U ou dois perfis I de mesas iguais")
    if s.forma == "U" and s.raio:
        raise LigacaoInvalida("perfil formado a frio segue a NBR 14762, que esta conta não cobre: use um U laminado")
    if min(t.comprimento, t.passo, t.altura, t.t, t.sobrepoe, t.k) <= 0:
        raise LigacaoInvalida("comprimento, passo, chapa e trecho sobre a mesa têm de ser positivos")
    if t.vao < 10:
        raise LigacaoInvalida("os dois perfis quase se encostam: use uma chapa espaçadora entre eles, não travessas")
    if t.passo > t.comprimento / 3 + 1e-9:
        raise LigacaoInvalida("faltam travessas: a barra composta pede pelo menos duas no vão, além das pontas (NBR 8800, 5.3.6.1)")
    if 1000 * t.passo < t.altura:
        raise LigacaoInvalida("as travessas ficam umas sobre as outras: aumente o passo ou diminua a altura delas")
    if t.sobrepoe > 1000 * s.b:
        raise LigacaoInvalida(f"a chapa passa da mesa, de {1000 * s.b:.0f} mm")
    if t.presa == SOLDADA:
        if t.sobrepoe < max(40.0, 4 * t.perna) - 1e-6:
            raise LigacaoInvalida("a solda de cada borda tem de ter pelo menos 40 mm e quatro pernas (NBR 8800, 6.2.6.2.3)")
        if t.sobrepoe < 5 * min(t.t, 1000 * s.tf) - 1e-6:
            raise LigacaoInvalida("a chapa soldada tem de cobrir a mesa em pelo menos cinco vezes a menor das duas espessuras (NBR 8800, 6.2.6.2.5)")
        if 1000 * s.b - t.sobrepoe < t.perna + 2:
            raise LigacaoInvalida("não cabe o cordão da ponta da chapa: ela tem de acabar antes da borda da mesa")
    elif t.presa == PARAFUSADA:
        if len({y for _, y in t.furos}) < 2:
            raise LigacaoInvalida("cada ponta da travessa pede pelo menos dois parafusos ao longo da barra: com um só ela gira")
        if any(not 0 < x < t.sobrepoe or abs(y) >= t.altura / 2 for x, y in t.furos):
            raise LigacaoInvalida("há furo fora da parte da chapa que cobre a mesa")
        if any(not any(a <= x <= b for a, b in _livre_da_alma(s, t.alma_por_fora, t.d)) for x, _ in t.furos):
            raise LigacaoInvalida("a porca bate na alma do perfil: afaste os furos dela")
        if t.d not in lig.PROTENSAO or not lig.protensao_de(lig.classe(t.classe)):
            raise LigacaoInvalida("as travessas parafusadas pedem parafuso protendido, ASTM A325 ou A490: com folga no furo a barra composta fica mais mole do que a conta supõe")
    else:
        raise LigacaoInvalida("escolha se as travessas são soldadas ou parafusadas")
    if not t.casos:
        raise LigacaoInvalida("informe ao menos um caso de carga")


def _trecho(t: Travessas) -> tuple[pt.Trecho, float]:
    """A barra composta (Ief, Ne e Sv) e a inércia efetiva."""
    s, kl = t.perfil, t.k * t.comprimento
    ief = pt.inercia_efetiva(s.area, t.h0, s.iy, kl)
    sv = pt.rigidez_com_travessas(s.iy, t.t * t.altura ** 3 / 12e12, t.passo, t.h0, 2)
    return pt.Trecho(0, 0.0, t.comprimento, kl, math.pi ** 2 * E * pt.KN * ief / kl ** 2, sv), ief


def esforcos(t: Travessas) -> tuple[pt.Trecho, float, tuple[NoCaso, ...]]:
    """EN 1993-1-1, 6.4.1(6) e (7) e 6.4.3.1(1). Ao momento do pórtico em cada perfil se junta a parte que ele leva do momento da barra, I/Ief, que a EN deixa de fora e o
    equilíbrio pede."""
    barra, ief = _trecho(t)
    r = []
    for nome, f in t.casos.items():
        n, m1 = max(f.n, 0.0), abs(f.m)
        fora = n >= 0.999 * barra.ncr
        curva, mais = (0.0, 0.0) if fora else barra.segunda_ordem(n, m1)
        m = m1 + curva + mais
        v = max(abs(f.v) + barra.cortante(curva + mais), barra.cortante(m))              # o do pórtico com o da 2ª ordem, e nunca menos que o de 6.4.1(7)
        r.append(NoCaso(nome, f, m, v, f.n / 2 + m * t.h0 * t.perfil.area / (2 * ief), v * t.passo / 4 + m * t.perfil.iy / ief, v * t.passo / t.h0 / 2, fora))
    return barra, ief, tuple(r)


def verificar(t: Travessas) -> Resultado:
    conferir(t)
    barra, ief, casos = esforcos(t)
    s, r, p = t.perfil, [], lig.Passo
    curto = mono.compressao_sem_flambagem(s, t.aco).rd
    comprime = ba.compressao(s, t.aco, t.outro_plano or t.comprimento, t.passo, t.passo)
    colunas = len({x for x, _ in t.furos}) if t.presa == PARAFUSADA else 0
    puxa = ba.tracao(s, t.aco, s.area - 2 * colunas * t.furo / 1000 * s.tf)                    # as duas mesas furadas na mesma seção
    my, vy = ba.flexao_y(s, t.aco), ba.cortante_x(s, t.aco)
    lam0 = math.sqrt(2 * s.area * t.aco.fy * pt.KN / barra.ncr)
    chi = ba.fator_chi(lam0)
    comuns = (p("Ief", ief * 1e8, "cm⁴", "EN 1993-1-1, 6.4.3.1"), p("Sv", barra.sv, "kN", "EN 1993-1-1, 6.4.3.1"), p("Ne", barra.ncr, "kN", "5.3.6.4"))
    for c in casos:
        n = c.forcas.n
        if n > 0:
            r.append(("Barra", c.nome, lig.Conferencia("Compressão da barra composta", "5.3.6.4", n, chi * 2 * curto, passos=(*comuns, p("λ0", lam0, "", "5.3.3.2"), p("χ", chi, "", "5.3.3.1")))))
        tracionado = c.banzo - n                            # no outro perfil
        for axial, rd, nome in ((c.banzo, comprime.rd, "Perfil entre travessas, comprimido"), (tracionado, puxa.rd, "Perfil entre travessas, tracionado")):
            if axial > 1e-9 or nome.endswith("comprimido") and tracionado <= 1e-9:
                uso = math.inf if c.fora else ba.interacao(max(axial, 0.0), rd, c.m_banzo, my.rd)
                r.append(("Perfis", c.nome, lig.Conferencia(nome, "5.5.1.2", uso, 1.0, "", passos=(
                    p("M da barra", c.m, "kN·m", "EN 1993-1-1, 6.4.1"), p("N no perfil", axial, "kN"), p("NRd", rd, "kN"), p("M no perfil", c.m_banzo, "kN·m"), p("MRd", my.rd, "kN·m")))))
        r.append(("Perfis", c.nome, lig.Conferencia("Cortante no perfil", "5.4.3", c.v / 2, vy.rd)))
        r += [("Travessa", c.nome, x) for x in _da_chapa(t, c.travessa)]
        r += [("Soldas" if t.presa == SOLDADA else "Parafusos", c.nome, x) for x in (_da_solda if t.presa == SOLDADA else _dos_parafusos)(t, c.travessa)]
    return Resultado(ief, barra.sv, barra.ncr, casos, tuple(r + [(onde, "", x) for onde, x in _disposicoes(t, barra)]))


# ------------------------------------------------------------------------------------------------ a chapa e a ligação dela
def _na_coluna(t: Travessas) -> tuple[float, list[float]]:
    """(x, alturas) dos furos da coluna mais perto do vão."""
    perto = min(x for x, _ in t.furos)
    return perto, [y for x, y in t.furos if x == perto]


def _da_chapa(t: Travessas, v: float) -> list[lig.Conferencia]:
    """O cortante é o mesmo em toda a chapa, e o momento cresce do meio dela, onde é nulo, para as pontas."""
    bruta, furada = t.altura * t.t, t.presa == PARAFUSADA
    x, ys = _na_coluna(t) if furada else (0.0, [])
    corte = cn.cisalhamento("Cortante na travessa", v, bruta, bruta - len(ys) * t.furo * t.t, t.aco_chapa)
    livre = t.vao + 2 * x                                   # até a solda, ou até a primeira coluna de parafusos
    _i, rd, passos = chapa_em_pe(t.altura, t.t, livre, t.aco_chapa)
    m = v * livre / 2000
    r = [corte, lig.Conferencia("Flexão da travessa junto do perfil", "Tabela D.1", m, rd, "kN·m", passos=tuple(passos)),
         lig.Conferencia("Flexão com cortante na travessa", "Drucker, 1956", m / rd + (v / corte.rd) ** 4, 1.0, "", passos=(lig.Passo("M/MRd", m / rd), lig.Passo("V/VRd", v / corte.rd)))]
    if furada:
        z = t.t * t.altura ** 2 / 4 - sum(t.furo * t.t * max(abs(y), t.furo / 4) for y in ys)
        r.append(lig.Conferencia("Flexão da travessa nos furos", "Z líquido, fu/γa2", m, z * t.aco_chapa.fu / GAMA_A2 / 1e6, "kN·m", passos=(lig.Passo("Z líquido", z / 1e3, "cm³"), lig.Passo("fu", t.aco_chapa.fu, "MPa"))))
    return r


def _da_solda(t: Travessas, v: float) -> list[lig.Conferencia]:
    """Três cordões em cada ponta: um em pé, na borda da chapa, e dois deitados, em cima e embaixo. Análise elástica no ponto mais carregado, em kN/m, sem o ganho com o
    ângulo da força."""
    a, h = t.sobrepoe, t.altura
    lw = 2 * a + h
    da_ponta = a * a / lw                                   # do cordão em pé ao centro do grupo
    polar = h ** 3 / 12 + 2 * a * (h / 2) ** 2 + h * da_ponta ** 2 + 2 * (a ** 3 / 12 + a * (a / 2 - da_ponta) ** 2)
    braco = t.vao / 2 + a - da_ponta
    m = v * braco                                           # kN·mm
    pior = 1000 * math.hypot(m * h / 2 / polar, v / lw + m * (a - da_ponta) / polar)        # no começo dos cordões deitados, do lado do vão, onde os dois se somam
    passos = (lig.Passo("Lw", lw, "mm"), lig.Passo("braço", braco, "mm"), lig.Passo("M na solda", m / 1000, "kN·m"), lig.Passo("Ip", polar / 1e3, "cm³"))
    f = lig.filete(pior, 1000.0, t.perna / math.sqrt(2), 0.0, t.fw)
    r = [replace(f, unidade="kN/m", passos=(*passos, *f.passos))]
    for nome, esp, aco in (("Travessa junto da solda", t.t, t.aco_chapa), ("Mesa junto da solda", 1000 * t.perfil.tf, t.aco)):
        r.append(replace(cn.cisalhamento(nome, pior, 1000 * esp, 1000 * esp, aco), unidade="kN/m"))
    return r


def _dos_parafusos(t: Travessas, v: float) -> list[lig.Conferencia]:
    n, c, mesa, b = len(t.furos), lig.classe(t.classe), 1000 * t.perfil.tf, 1000 * t.perfil.b
    xc, yc = (sum(q[i] for q in t.furos) / n for i in (0, 1))
    polar = sum((x - xc) ** 2 + (y - yc) ** 2 for x, y in t.furos)
    braco = t.vao / 2 + xc
    m = v * braco                                           # kN·mm
    pior = max(math.hypot(m * (y - yc) / polar, v / n + m * abs(x - xc) / polar) for x, y in t.furos)
    furo = t.d + FOLGA_DO_FURO
    borda = min(min(x, b - x, t.sobrepoe - x, t.altura / 2 - abs(y)) for x, y in t.furos)
    livre = min([borda - furo / 2] + [math.dist(p, q) - furo for i, p in enumerate(t.furos) for q in t.furos[:i]])
    corte = lig.corte(pior, t.d, c)
    r = [replace(corte, passos=(lig.Passo("braço", braco, "mm"), lig.Passo("M nos parafusos", m / 1000, "kN·m"), *corte.passos)),
         replace(lig.contato(pior, livre, t.d, t.t, t.aco_chapa.fu), titulo="Pressão de contato na travessa"),
         replace(lig.contato(pior, livre, t.d, mesa, t.aco.fu), titulo="Pressão de contato na mesa")]
    r.append(lig.deslizamento(pior, 0.0, t.d, c, cd.ATRITO))
    x, ys = _na_coluna(t)
    lgv, lgt, colunas = t.altura / 2 + max(ys), t.sobrepoe - x, len({q for q, _ in t.furos})
    r.append(replace(lig.rasgamento_em_bloco(v, lgv * t.t, (lgv - (len(ys) - 0.5) * t.furo) * t.t, max(0.0, lgt - (colunas - 0.5) * t.furo) * t.t, t.aco_chapa.fy, t.aco_chapa.fu,
                                             1.0 if colunas == 1 else 0.5), titulo="Rasgamento em bloco da travessa"))
    return r


def _esbeltez(t: Travessas, barra: pt.Trecho) -> float:
    """A maior da barra composta: a equivalente, no plano das travessas, ou a do outro plano."""
    return max(math.pi * math.sqrt(E * pt.KN * 2 * t.perfil.area / barra.ncr), (t.outro_plano or t.comprimento) / t.perfil.rx)


def _disposicoes(t: Travessas, barra: pt.Trecho) -> list[tuple[str, lig.Conferencia]]:
    s, p = t.perfil, lig.Passo
    comprimida = any(f.n > 0 for f in t.casos.values())
    maior = _esbeltez(t, barra)
    entre = t.passo / s.rmin
    r = [("Barra", lig.Conferencia("Esbeltez da barra composta", "5.3.7" if comprimida else "5.2.8", maior, 200.0 if comprimida else 300.0, "")),
         ("Perfis", lig.Conferencia("Esbeltez do perfil entre travessas", "5.3.6.1" if comprimida else "5.2.8.2", entre, 0.75 * maior if comprimida else 300.0, "", passos=(
             p("ℓ", t.passo, "m"), p("rmín", 100 * s.rmin, "cm"), p("L/r da barra", maior))))]
    if t.presa == SOLDADA:
        r += [("Soldas", lig.conferir_perna(t.perna, min(t.t, 1000 * s.tf))), ("Soldas", lig.perna_maxima(t.perna, t.t))]
        return r
    b = 1000 * s.b
    borda = min(min(x, b - x, t.sobrepoe - x, t.altura / 2 - abs(y)) for x, y in t.furos)
    perto = min(math.dist(q, w) for i, q in enumerate(t.furos) for w in t.furos[:i])
    return [*r, ("Parafusos", lig.distancia_a_borda(borda, t.d)), ("Parafusos", lig.espacamento_minimo(perto, t.d)),
            ("Parafusos", lig.espacamento_maximo(max(min(math.dist(q, w) for w in t.furos if w != q) for q in t.furos), min(t.t, 1000 * s.tf))),
            ("Parafusos", lig.distancia_maxima_a_borda(max(t.sobrepoe - max(x for x, _ in t.furos), t.altura / 2 - max(abs(y) for _, y in t.furos)), t.t))]


# ------------------------------------------------------------------------------------------------ medidas usuais
def sugerir(perfil: SecaoAco, aco: Aco, largura: float, comprimento: float, presa: str = SOLDADA, alma_por_fora: bool = True, casos: dict[str, Forcas] | None = None) -> Travessas:
    """Medidas de partida; quem decide é o cálculo. Chapa tão alta quanto a distância entre os eixos dos perfis. O passo deixa a esbeltez de cada um até 40 e até 3/4 da
    esbeltez da barra; se nenhum passo de 0,20 m ou mais chega lá, fica o primeiro."""
    vaos = max(3, math.ceil(comprimento / (40 * perfil.rmin) - 1e-9))
    primeira = None
    for n in range(vaos, max(vaos, int(comprimento / 0.2)) + 1):
        t = _com_passo(Travessas(perfil, aco, largura, comprimento, comprimento / n, 100.0, 9.5, 50.0, alma_por_fora, presa=presa, casos=casos or {}))
        primeira = primeira or t
        if t.passo / perfil.rmin <= 0.75 * _esbeltez(t, _trecho(t)[0]) and 1000 * t.passo > t.altura:
            return t
    return primeira


def _com_passo(t: Travessas) -> Travessas:
    s, b, tf = t.perfil, 1000 * t.perfil.b, 1000 * t.perfil.tf
    t.altura = 10.0 * math.ceil(max(100.0, min(1000 * t.h0, 400 * t.passo)) / 10 - 1e-9)
    t.t = next((c for c in (8.0, 9.5, 12.5, 16.0, 19.0, 22.4, 25.0) if c >= max(1000 * t.h0 / 40, 0.8 * tf)), 25.0)
    if t.presa == SOLDADA:
        t.perna = lig.perna_minima(min(t.t, tf))
        t.sobrepoe = 5.0 * math.floor((b - t.perna - 2) / 5)
        if t.sobrepoe < max(40.0, 5 * min(t.t, tf)):
            raise LigacaoInvalida(f"a mesa, de {b:.0f} mm, é estreita demais para a solda da travessa: use um perfil maior")
        return t
    for d in (22.2, 19.05, 15.9, 12.7):
        de, ate = _livre_da_alma(s, t.alma_por_fora, d)[0]
        borda = lig.borda_minima(d)
        x = 5.0 * round((max(de, borda) + min(ate, b - borda)) / 2 / 5)
        if max(de, borda) <= x <= min(ate, b - borda):
            break
    else:
        raise LigacaoInvalida(f"a mesa, de {b:.0f} mm, é estreita demais para o parafuso da travessa: use um perfil maior")
    filas = max(2, min(int((t.altura - 4 * d) // (3.5 * d)) + 1, 3), math.ceil((t.altura - 4 * d) / min(24 * min(t.t, tf), 300.0)) + 1)
    entre = 5 * math.floor((t.altura - 4 * d) / (filas - 1) / 5)
    if entre < 3 * d:
        entre = 5.0 * math.ceil(3 * d / 5)
        t.altura = 10.0 * math.ceil((entre * (filas - 1) + 4 * d) / 10)
    t.d, t.sobrepoe = d, min(b, x + 5.0 * math.ceil(1.75 * d / 5))
    t.furos = tuple((x, entre * (i - (filas - 1) / 2)) for i in range(filas))
    return t


# ------------------------------------------------------------------------------------------------ a chapa entre os dois perfis (componente 1046)
def na_espacadora(s: SecaoAco, aco: Aco, comprimento: float, passo: float, n: float, v: float = 0.0, parafuso: float = 0.0, classe: str = "ASTM A325", perna: float = 5.0,
                  eletrodo: str = "E70", protendido: bool = True) -> tuple[float, tuple[lig.Conferencia, ...]]:
    """(força de cálculo em kN, contas) da ligação de cada chapa entre as costas de duas cantoneiras em T ou de dois U em I, com um parafuso ou dois filetes. A força, ao longo da
    barra, é a do cortante da barra torta de L/500 (EN 1993-1-1, 6.4.1), com a flambagem de 5.3.6.3, mais o `v` do pórtico, juntado num passo: V·Q/I.
    Só a ligação: a resistência da barra é a de `monossimetricas`, e as pontas dela são outra ligação."""
    if s.forma not in mono.KI or s.folga <= 0:
        raise LigacaoInvalida("a chapa espaçadora é de duas cantoneiras em T ou de dois U pelas costas")
    if passo > comprimento / 3 + 1e-9:
        raise LigacaoInvalida("faltam chapas: a barra composta pede pelo menos duas no vão, além das pontas (NBR 8800, 5.3.6.1)")
    f = forca_na_espacadora(s, comprimento, passo, n, v, bool(parafuso) and not protendido)
    return f, contas_da_espacadora(s, aco, f, parafuso, classe, perna, eletrodo, protendido)


def forca_na_espacadora(s: SecaoAco, comprimento: float, passo: float, n: float, v: float, aperto_normal: bool) -> float:
    """kN em cada chapa, ao longo da barra. `comprimento`: o de flambagem em torno de y, m."""
    esbeltez, entre = comprimento / s.ry, passo / s.rmin_componente
    reduz = 1.0 if not aperto_normal else esbeltez ** 2 / (esbeltez ** 2 + entre ** 2)
    if reduz == 1.0 and entre > 40:
        reduz = esbeltez ** 2 / (esbeltez ** 2 + (mono.KI[s.forma] * entre) ** 2)
    ne = reduz * math.pi ** 2 * E * pt.KN * s.iy / comprimento ** 2
    if n >= 0.999 * ne:
        raise LigacaoInvalida(f"a barra flamba antes: Ne = {ne:.0f} kN".replace(".", ","))
    q = s.area / 2 * math.sqrt(max(s.iy / s.area - _raio_de_um(s) ** 2, 0.0))
    corta = abs(v) + math.pi / comprimento * max(n, 0.0) * comprimento * pt.CURVATURA / (1 - max(n, 0.0) / ne)
    return corta * q / s.iy * passo


def contas_da_espacadora(s: SecaoAco, aco: Aco, f: float, parafuso: float = 0.0, classe: str = "ASTM A325", perna: float = 5.0, eletrodo: str = "E70", protendido: bool = True,
                         chapa: float = cd.CHAPA) -> tuple[lig.Conferencia, ...]:
    """Com a força `f` (kN) em cada uma. `chapa`: mm ao longo da barra, só para o parafuso."""
    alto, t, folga = 1000 * s.h, 1000 * s.tw, 1000 * s.folga
    x = cd.Forcas(f, 0.0, 0.0, mz=f * (s.folga + s.tw) / 2)
    return cd.conferir_parafuso(x, parafuso, classe, alto, t, folga, aco, protendido, chapa) if parafuso else cd.conferir_solda(x, perna, eletrodo, alto, t, folga, aco)


@dataclass
class Espacadoras:
    """As chapas entre as costas de dois perfis que se encostam nelas, para `na_espacadora`."""
    perfil: SecaoAco
    aco: Aco
    comprimento: float                                      # m
    passo: float                                            # m, de eixo a eixo das chapas
    parafuso: float = 0.0                                   # mm; 0 = dois filetes
    classe: str = "ASTM A325"
    protendido: bool = True
    perna: float = 5.0                                      # mm
    eletrodo: str = "E70"
    casos: dict[str, Forcas] = field(default_factory=dict)  # só `n` e `v`

    @property
    def altura(self) -> float:
        """mm, da chapa. Soldada, ela passa da aba o que os dois cordões pedem para se apoiar (D-4277)."""
        alto = 1000 * self.perfil.h
        return alto if self.parafuso else alto + 2 * (self.perna + ALEM_DO_CORDAO)


@dataclass(frozen=True)
class DasEspacadoras:
    forcas: tuple[tuple[str, float], ...]                   # (caso, kN de cálculo em cada chapa)
    verificacoes: tuple[tuple[str, str, lig.Conferencia], ...]

    @property
    def ok(self) -> bool:
        return all(c.ok for _, _, c in self.verificacoes)


def verificar_espacadoras(e: Espacadoras) -> DasEspacadoras:
    if not e.casos:
        raise LigacaoInvalida("informe ao menos um caso de carga")
    forcas, r, medidas = [], [], {}
    for nome, c in e.casos.items():
        f, contas = na_espacadora(e.perfil, e.aco, e.comprimento, e.passo, c.n, c.v, e.parafuso, e.classe, e.perna, e.eletrodo, e.protendido)
        forcas.append((nome, f))
        for x in contas:
            if x.disposicao:
                medidas[x.titulo] = ("Chapa", "", x)
            else:
                r.append(("Chapa", nome, x))
    return DasEspacadoras(tuple(forcas), (*r, *medidas.values()))


@dataclass
class Espacadoras:
    """As chapas entre as costas de dois perfis que se encostam nelas, para `na_espacadora`."""
    perfil: SecaoAco
    aco: Aco
    comprimento: float                                      # m
    passo: float                                            # m, de eixo a eixo das chapas
    parafuso: float = 0.0                                   # mm; 0 = dois filetes
    classe: str = "ASTM A325"
    protendido: bool = True
    perna: float = 5.0                                      # mm
    eletrodo: str = "E70"
    casos: dict[str, Forcas] = field(default_factory=dict)  # só `n` e `v`

    @property
    def altura(self) -> float:
        """mm, da chapa. Soldada, ela passa da aba o que os dois cordões pedem para se apoiar (D-4277)."""
        alto = 1000 * self.perfil.h
        return alto if self.parafuso else alto + 2 * (self.perna + ALEM_DO_CORDAO)


@dataclass(frozen=True)
class DasEspacadoras:
    forcas: tuple[tuple[str, float], ...]                   # (caso, kN de cálculo em cada chapa)
    verificacoes: tuple[tuple[str, str, lig.Conferencia], ...]

    @property
    def ok(self) -> bool:
        return all(c.ok for _, _, c in self.verificacoes)


def verificar_espacadoras(e: Espacadoras) -> DasEspacadoras:
    if not e.casos:
        raise LigacaoInvalida("informe ao menos um caso de carga")
    forcas, r, medidas = [], [], {}
    for nome, c in e.casos.items():
        f, contas = na_espacadora(e.perfil, e.aco, e.comprimento, e.passo, c.n, c.v, e.parafuso, e.classe, e.perna, e.eletrodo, e.protendido)
        forcas.append((nome, f))
        for x in contas:
            if x.disposicao:
                medidas[x.titulo] = ("Chapa", "", x)
            else:
                r.append(("Chapa", nome, x))
    return DasEspacadoras(tuple(forcas), (*r, *medidas.values()))


def _raio_de_um(s: SecaoAco) -> float:
    """m, o raio de giração de um dos perfis no eixo paralelo ao plano da chapa."""
    from estructo.aco.secoes import secao_l
    um = s.componente or secao_l(s.h, (s.b - s.folga) / 2, s.tf)
    return math.sqrt(um.iy / um.area)
