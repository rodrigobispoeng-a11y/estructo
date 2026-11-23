"""P.6g1: arranjo da armação da escada lisa (lance reto entre dois apoios). Sem Qt.

Armação proposta por arranjo, sem esforços (D-266, validado em 13/11/2026: «a lisa primeiro, por arranjo, com a
prancha de escada do escritório como referência»); a verificação só entra com esforços validados (G04, K.9d). As
famílias e o desenho seguem a prancha de escada do escritório (privado/REF-ESCADAS, fora do repositório):

- N1, longitudinal inferior: paralela ao fundo da laje, de ponta a ponta do lance (cobrimento c nas pontas), com um
  gancho a 90° em cada ponta subindo até a face de cima (h − 2c; na referência, «11» na laje de 15 cm com c = 2);
- N2, negativa nas duas pontas (apoios): paralela à face de cima, em 1/4 do vão em projeção a partir de cada ponta,
  com ganchos a 90° descendo h − 2c (hipótese D-352: o lance apoiado nas vigas, sem patamar; a referência tem as
  barras dobradas na quebra lance–patamar);
- N3, distribuição transversal: reta, na largura menos 2c, sob a N1 em todo o lance e sob a N2 nas duas pontas.
  Padrão ø 6.3 C/20, que atende à armadura de distribuição de laje armada em uma direção (NBR 6118, 20.1: ao menos
  20 % da principal e 0,9 cm²/m, espaçamento até 33 cm) com a N1 de ø 8 C/15.

Geometria (`modelo.escadas`): tg α = espelho / piso, 1/cos α = `um_sobre_cos`; comprimentos inclinados = projeção ×
1/cos α. Quantidades: n = ⌊trecho / s⌋ + 1. Comprimentos em cm inteiros arredondados para cima (D-352). Só o lance
reto sem patamar e sem ajuste de piso; o resto fica fora (aviso).

Com os apoios do corte A-A (`escada_apoios.ApoioNoCorte`), as regras da rotina de escadas do Eng. Rodrigo para o
AutoCAD (lisa.lsp, escolhidas por ele em 23/11/2026, D-541), no lugar das de cima nas pontas apoiadas:

- N1: entra na viga até a face de fora menos o cobrimento, reta na inclinação do lance (dobra para a horizontal se
  passaria do topo da viga menos a), com gancho VERTICAL de h − 2c, para baixo nos dois apoios (no pé, pedido de 23/11/2026: a dobra entra no apoio);
- N2, negativa do pé («superior do patamar inferior»): da face de fora da viga (gancho vertical para baixo) na
  horizontal a a do topo do apoio até encontrar a linha da armadura de baixo do lance, sobe ℓb ao longo do lance e
  termina com gancho perpendicular para cima;
- N4, da chegada («inferior do patamar superior»): da face de fora da viga de cima (gancho vertical para cima) na
  horizontal a h − a abaixo do topo do apoio até a linha da armadura de cima do lance, desce ℓb ao longo dele e termina
  com gancho perpendicular para baixo;
- N5, reforço do canto superior («empuxo ao vazio»): a a + (Ø1 + Ør)/2 do topo do apoio de cima, da horizontal de
  comprimento ℓr (até a face de fora da viga) ao canto do lance, desce ℓr ao longo dele, ganchos para baixo;
- ℓb da NBR 6118:2023, 9.4.2.4 (boa aderência, sem redução por gancho, ≥ 25Ø), para cima em cm, como a rotina;
- C pela soma dos trechos, cada um para cima em cm (padrão TQS da rotina).

Ponta sem apoio no corte fica com o arranjo de partida (não há onde ancorar).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.modelo import escadas as es


class ForaDoArranjo(ValueError):
    pass


@dataclass(frozen=True)
class ParametrosEscada:
    bitola_principal: float = 8.0          # mm, N1
    espacamento_principal: float = 0.15    # m
    bitola_negativa: float = 8.0           # mm, N2
    espacamento_negativa: float = 0.15
    fracao_negativa: float = 0.25          # do vão em projeção, a partir de cada ponta (D-352)
    bitola_distribuicao: float = 6.3       # mm, N3
    espacamento_distribuicao: float = 0.20
    # reforço do canto superior (rotina de escadas do Eng. Rodrigo, padrão ligado, Ø8 C/15 e perna de 60 cm; D-541)
    reforco: bool = True
    bitola_reforco: float = 8.0
    espacamento_reforco: float = 0.15
    perna_reforco: float = 0.60            # m, ℓr de cada lado do canto


@dataclass(frozen=True)
class PecaEscada:
    marca: int
    familia: str                   # "inferior", "negativa", "distribuicao"
    bitola: float                  # mm
    espacamento: float             # m
    quantidade: int
    reto_cm: float                 # trecho reto (inclinado na N1 e na N2)
    gancho_cm: float               # cada gancho a 90° (0 na reta)
    comprimento_cm: int
    # D-541: a barra no corte A-A, (s, z) em m (s em projeção a partir do pé, z do perfil da lisa), e os trechos (cm)
    pontos: tuple = ()
    trechos_cm: tuple = ()


@dataclass
class ArmacaoEscada:
    nome: str
    largura: float                 # m
    espessura: float               # m
    cobrimento: float              # m
    vao: float                     # m, projeção horizontal do lance
    subida: float                  # m
    um_sobre_cos: float
    pecas: list = field(default_factory=list)

    def peca(self, familia: str) -> PecaEscada:
        return next(p for p in self.pecas if p.familia == familia)


def _n(trecho: float, s: float) -> int:
    return int(math.floor(trecho / s + 1e-9)) + 1


def _cm(v_m: float) -> float:
    return round(v_m * 100.0, 1)


def _comprimento(reto_cm: float, gancho_cm: float, ganchos: int) -> int:
    return int(math.ceil(round(reto_cm + ganchos * gancho_cm, 1) - 1e-9))


def _trechos(pts) -> tuple:
    """Cada trecho da polilinha para cima em cm (rotina do Eng. Rodrigo, esc:compr-tqs)."""
    return tuple(int(math.ceil(round(math.dist(a, b) * 100.0, 6) - 1e-9)) for a, b in zip(pts, pts[1:]))


def _peca_pontos(marca, familia, bitola, s, quantidade, pts, gancho_cm, reto_cm=None) -> PecaEscada:
    tr = _trechos(pts)
    reto = reto_cm if reto_cm is not None else float(max(tr))
    return PecaEscada(marca, familia, bitola, s, quantidade, reto, gancho_cm, sum(tr),
                      tuple((round(x, 6), round(z, 6)) for x, z in pts), tr)


def lb_cm(fck: float, phi_mm: float) -> float:
    """ℓb (cm, para cima): NBR 6118:2023, 9.4.2.4, boa aderência, CA-50 (CA-60 até Ø5), ≥ 25Ø."""
    from estructo.concreto.ancoragem import lb
    return float(math.ceil(lb(fck, phi_mm, "CA-60" if phi_mm <= 5.0 else "CA-50") / 10.0 - 1e-9))


def _apoios_da_ponta(apoios, extremo):
    na = [a for a in apoios if a.extremo == extremo]
    viga = next((a for a in na if a.tipo in ("Viga", "Pilar")), None)
    topo = max((a.z_topo for a in na), default=None)
    return viga, topo, na


def armar(escada, cobrimento: float, par: ParametrosEscada = ParametrosEscada(), apoios=(),
          fck: float | None = None) -> ArmacaoEscada:
    """Armação de partida da escada lisa `escada` (`modelo.Escada`) com o cobrimento `cobrimento` (m); com `apoios`
    (corte A-A), as regras da rotina de escadas nas pontas apoiadas (D-541). `fck` (MPa) para o ℓb; None = 20 MPa
    (hipótese conservadora da D-541: o menor fck dá o maior ℓb)."""
    if apoios:
        return _armar_com_apoios(escada, cobrimento, par, tuple(apoios), 20.0 if fck is None else float(fck))
    return _armar_partida(escada, cobrimento, par)


def _armar_com_apoios(escada, cobrimento, par, apoios, fck) -> ArmacaoEscada:
    """As regras da rotina de escadas do Eng. Rodrigo (lisa.lsp, D-541) no lance reto entre os apoios."""
    base = _armar_partida(escada, cobrimento, par)
    h, b, c, L, u = base.espessura, base.largura, base.cobrimento, base.vao, base.um_sobre_cos
    z0 = es.perfil_da_lisa(escada)[0][1]                # fundo no pé (s = 0)
    tg = math.sqrt(max(u * u - 1.0, 0.0))
    d = (1.0 / u, tg / u)                               # ao longo do lance, subindo
    n = (-d[1], d[0])                                   # normal para cima
    hk = h - 2 * c
    gancho = _cm(hk)
    vi, topo_i, ap_i = _apoios_da_ponta(apoios, "Início")
    vf, topo_f, ap_f = _apoios_da_ponta(apoios, "Fim")

    def z_linha(s, prof):
        """Linha paralela ao fundo a `prof` (m, na normal) acima dele."""
        return z0 + s * tg + prof * u

    def s_linha(z, prof):
        return (z - z0 - prof * u) / tg

    def soma(p, v, k):
        return (p[0] + v[0] * k, p[1] + v[1] * k)

    f1, fn, fr = par.bitola_principal / 1000, par.bitola_negativa / 1000, par.bitola_reforco / 1000
    a1, an = c + f1 / 2, c + fn / 2
    n_larg = lambda s: _n(b - 2 * c, s)
    pecas = []
    # N1: entra nas vigas até a face de fora menos c, ganchos verticais (para cima no pé, para baixo no topo)
    if vi is not None:
        sa = vi.s0 + c
        A = (sa, z_linha(sa, a1))
        pts = [(sa, A[1] - hk), A]          # a dobra entra para baixo no apoio (pedido do Eng. Rodrigo, 23/11/2026)
    else:
        A = (c, z_linha(c, a1))
        pts = [soma(A, n, hk), A]
    if vf is not None:
        sb = vf.s1 - c
        y4 = (topo_f if topo_f is not None else vf.z_topo) - a1
        if z_linha(sb, a1) > y4:
            pts += [(s_linha(y4, a1), y4), (sb, y4)]
        else:
            pts.append((sb, z_linha(sb, a1)))
        pts.append((sb, pts[-1][1] - hk))
    else:
        E = (L - c, z_linha(L - c, a1))
        pts += [E, soma(E, n, hk)]
    trecho_lance = (min(pts[-2][0], L) - max(pts[1][0], 0.0)) * u
    n1 = _peca_pontos(1, "inferior", par.bitola_principal, par.espacamento_principal, n_larg(par.espacamento_principal),
                      pts, gancho)
    pecas.append(n1)
    # N2: negativa do pé
    lbn = lb_cm(fck, par.bitola_negativa) / 100
    if topo_i is not None:
        y1 = topo_i - an
        s_ini = (vi.s0 if vi is not None else min(a.s0 for a in ap_i)) + c
        P = (s_linha(y1, an), y1)
        Q = soma(P, d, lbn)
        pts2 = [(s_ini, y1 - hk), (s_ini, y1), P, Q, soma(Q, n, hk)]
        tr_n2 = lbn
    else:
        r2 = base.peca("negativa").reto_cm / 100 / u
        A2, B2 = (c, z_linha(c, h - an)), (c + r2, z_linha(c + r2, h - an))
        pts2 = [soma(A2, n, -hk), A2, B2, soma(B2, n, -hk)]
        tr_n2 = r2 * u
    pecas.append(_peca_pontos(2, "negativa", par.bitola_negativa, par.espacamento_negativa,
                              n_larg(par.espacamento_negativa), pts2, gancho))
    # N4 (chegada) e N5 (reforço do canto) no topo
    l1 = lb_cm(fck, par.bitola_principal) / 100
    topo_pecas, tr_topo = [], 0.0
    if topo_f is not None:
        s_fim = (vf.s1 if vf is not None else max(a.s1 for a in ap_f)) - c
        y2 = topo_f - h + a1
        P = (s_linha(y2, h - a1), y2)
        Q = soma(P, d, -l1)
        pts4 = [(s_fim, y2 + hk), (s_fim, y2), P, Q, soma(Q, n, -hk)]
        topo_pecas.append(("chegada", par.bitola_principal, par.espacamento_principal, pts4))
        tr_topo = l1
        if par.reforco:
            ar = c + (f1 + fr) / 2
            yr = topo_f - ar
            pt = (s_linha(yr, h - ar), yr)
            lr = par.perna_reforco
            xr = min(pt[0] + lr, s_fim)
            Qr = soma(pt, d, -lr)
            pts5 = [(xr, yr - hk), (xr, yr), pt, Qr, soma(Qr, n, -hk)]
            topo_pecas.append(("reforco", par.bitola_reforco, par.espacamento_reforco, pts5))
            tr_topo = max(tr_topo, lr)
    else:
        r2 = base.peca("negativa").reto_cm / 100 / u
        A4, B4 = (L - c - r2, z_linha(L - c - r2, h - an)), (L - c, z_linha(L - c, h - an))
        topo_pecas.append(("negativa topo", par.bitola_negativa, par.espacamento_negativa,
                           [soma(A4, n, -hk), A4, B4, soma(B4, n, -hk)]))
        tr_topo = r2 * u
    sd = par.espacamento_distribuicao
    n_dist = _n(trecho_lance, sd) + _n(tr_n2, sd) + _n(tr_topo, sd)
    reto3 = _cm(b - 2 * c)
    pecas.append(PecaEscada(3, "distribuicao", par.bitola_distribuicao, sd, n_dist, reto3, 0.0,
                            _comprimento(reto3, 0.0, 0)))
    for k, (fam, phi, s_, pts_) in enumerate(topo_pecas):
        pecas.append(_peca_pontos(4 + k, fam, phi, s_, n_larg(s_), pts_, gancho))
    return ArmacaoEscada(base.nome, b, h, c, L, base.subida, u, pecas)


def _armar_partida(escada, cobrimento: float, par: ParametrosEscada = ParametrosEscada()) -> ArmacaoEscada:
    """Armação de partida da escada lisa `escada` (`modelo.Escada`) com o cobrimento `cobrimento` (m)."""
    if es.tipo(escada) != "Lisa":
        raise ForaDoArranjo(f"{escada.nome}: só a escada lisa tem arranjo (D-266)")
    if es.indice_do_patamar(escada) is not None or len(es.trechos_da_linha(escada)) != 1:
        raise ForaDoArranjo(f"{escada.nome}: lance com patamar ou pisos diferentes ainda não tem arranjo (P.6g4)")
    h, b, c = float(escada.espessura), float(escada.largura), float(cobrimento)
    if h - 2 * c <= 0 or b - 2 * c <= 0:
        raise ForaDoArranjo(f"{escada.nome}: espessura ou largura menor que dois cobrimentos")
    L, u = es.comprimento(escada), es.um_sobre_cos(escada)
    gancho = _cm(h - 2 * c)
    n_larg = _n(b - 2 * c, par.espacamento_principal)
    reto1 = _cm((L - 2 * c) * u)
    n1 = PecaEscada(1, "inferior", par.bitola_principal, par.espacamento_principal, n_larg, reto1, gancho,
                    _comprimento(reto1, gancho, 2))
    reto2 = _cm(par.fracao_negativa * L * u)
    n2 = PecaEscada(2, "negativa", par.bitola_negativa, par.espacamento_negativa,
                    2 * _n(b - 2 * c, par.espacamento_negativa), reto2, gancho, _comprimento(reto2, gancho, 2))
    sd = par.espacamento_distribuicao
    n_dist = _n(reto1 / 100.0, sd) + 2 * _n(reto2 / 100.0, sd)
    reto3 = _cm(b - 2 * c)
    n3 = PecaEscada(3, "distribuicao", par.bitola_distribuicao, sd, n_dist, reto3, 0.0, _comprimento(reto3, 0.0, 0))
    return ArmacaoEscada(escada.nome, b, h, c, L, es.subida(escada), u, [n1, n2, n3])


def cobrimento_da_escada(edificio) -> float:
    """m: o do usuário no edifício para "laje"; senão o nominal da Tabela 7.2 (linha laje) pela CAA e pela edição do
    edifício, como o `pilares.dimensionamento.cobrimento_do_pilar` (a escada lisa é uma laje inclinada)."""
    usuario = getattr(edificio, "cobrimentos_usuario", {}).get("laje")
    if usuario is not None:
        return float(usuario) / 1000.0
    from estructo.normas.durabilidade_6118 import cobrimento_nominal
    c = cobrimento_nominal(edificio.caa_projeto, "laje", edificio.norma, controle_rigoroso=edificio.controle_rigoroso)
    return c.valor / 1000.0


def documentos(edificio, pavimento) -> tuple[list, list[str]]:
    """Os documentos de armação das escadas lisas do pavimento, com o multiplicador das repetições do pavimento (a
    prancha de escada do escritório escreve «(X14)» no pavimento tipo de 14 andares); as que estão fora do arranjo
    vão para os avisos."""
    from estructo.aplicacoes import escada_aplicacao as ea
    docs, avisos = [], []
    for e in getattr(pavimento, "escadas", []):
        try:
            # P.6g3: pela aplicação, com os dados gravados no detalhe para a reconciliação; «6X» ao lado do nome (P.7q)
            doc = ea.novo(ea.dados_da_escada(edificio, pavimento, e))
        except ForaDoArranjo as erro:
            avisos.append(str(erro))
            continue
        docs.append(doc)
    return docs, avisos
