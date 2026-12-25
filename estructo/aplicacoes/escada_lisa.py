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
  passaria do topo da viga menos a), com gancho VERTICAL de h − 2c, para baixo nos dois apoios (no pé, pedidos de
  23/11/2026 e 29/11/2026: a dobra entra na viga; a rotina dobra para cima; com o pé só em laje, para cima);
- N2, negativa do pé («superior do patamar inferior»): da face de fora da viga (gancho vertical para baixo) na
  horizontal a a do topo do apoio até encontrar a linha da armadura de baixo do lance, sobe ℓb ao longo do lance e
  termina com gancho perpendicular para cima;
- N4, da chegada («inferior do patamar superior»): da face de fora da viga de cima (gancho vertical para cima) na
  horizontal a h − a abaixo do topo do apoio até a linha da armadura de cima do lance, desce ℓb ao longo dele e termina
  com gancho perpendicular para baixo;
- N5, reforço do canto superior («empuxo ao vazio»): a a + (Ø1 + Ør)/2 do topo do apoio de cima, da horizontal de
  comprimento ℓr (até a face de fora da viga) ao canto do lance, desce ℓr ao longo dele, ganchos para baixo de
  hk − (Ø1 + Ør)/2, terminando na altura da perna da principal (D-554 item 7, 27/11/2026);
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
    # P.12c-escada4 (D-891 item 9): extensão da negativa da armação de partida pelo cálculo, ao longo da barra (m);
    # 0 = a fração do vão acima. `calculado` = bitolas e espaçamentos do motor (`escada_lisa_dimensionamento`), refeitos
    # a cada atualização do modelo; False = arranjo ajustado à mão, mantido
    extensao_negativa: float = 0.0
    calculado: bool = False
    bitola_distribuicao: float = 6.3       # mm, N3
    espacamento_distribuicao: float = 0.20
    # reforço do canto superior (rotina de escadas do Eng. Rodrigo, padrão ligado, Ø8 C/15 e perna de 60 cm; D-541)
    reforco: bool = True
    bitola_reforco: float = 8.0
    espacamento_reforco: float = 0.15
    perna_reforco: float = 0.60            # m, ℓr de cada lado do canto
    # plissada (rotina de escadas, plissada.lsp, D-542): estribos = principal (fe, se), pontas = negativa (fa, sa)
    bitola_transversal: float = 8.0        # mm, 3 barras em cada dobra (ft)
    bitola_patamar: float = 8.0            # mm, transversais dos patamares (fp)
    espacamento_patamar: float = 0.15      # m (sp)
    ancoragem_laje: float = 0.50           # m, ancoragem na laje de piso (la)
    perna_viga: float = 0.15               # m, perna das pontas dentro da viga (lg)
    # espinha de peixe e balanço (D-543, as regras da lisa e da plissada estendidas): a viga inclinada leva a principal,
    # a negativa e a chegada da lisa (fi, si), porta-estribos e estribos fechados; os degraus, a negativa (fn, sn) por
    # cima e a distribuição (fd, sd) embaixo dela
    bitola_estribo: float = 6.3            # mm
    espacamento_estribo: float = 0.15      # m
    bitola_porta_estribo: float = 6.3      # mm, 2 barras no topo da viga
    bitola_pele: float = 8.0               # mm, pele e torção nas faces da viga inclinada (D-575; padrão do VigaCalc)
    espacamento_minimo_estribo: float = 0.07   # m: abaixo disso o estribo da viga inclinada sobe de bitola (D-575)
    bitola_maxima_viga: float = 10.0       # mm, a maior bitola da principal da viga inclinada na troca automática (D-575)
    bitola_ligacao: float = 6.3            # mm, os U que ligam o degrau à viga da espinha de peixe sem espelho (D-2722)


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
    rotina: dict = field(default_factory=dict)     # D-541: grandezas da rotina de escadas para o desenho do corte

    def peca(self, familia: str) -> PecaEscada:
        return next(p for p in self.pecas if p.familia == familia)


def _n(trecho: float, s: float) -> int:
    return int(math.floor(trecho / s + 1e-9)) + 1


def _cm(v_m: float) -> float:
    return round(v_m * 100.0, 1)


def _comprimento(reto_cm: float, gancho_cm: float, ganchos: int) -> int:
    return int(math.ceil(round(reto_cm + ganchos * gancho_cm, 1) - 1e-9))


def _ceil_rotina(x_cm: float) -> int:
    """esc:ceil da rotina: inteiro para cima, com 0,001 de tolerância (cm)."""
    k = math.trunc(x_cm)
    return int(math.trunc(x_cm + 1e-3)) if abs(x_cm - k) <= 1e-3 else k + 1


def _trechos(pts) -> tuple:
    """Cada trecho da polilinha para cima em cm, os de até 0,01 cm fora (rotina do Eng. Rodrigo, esc:compr-tqs)."""
    return tuple(_ceil_rotina(math.dist(a, b) * 100.0) for a, b in zip(pts, pts[1:])
                 if math.dist(a, b) * 100.0 > 0.01)


def _qtd_rotina(larg_m: float, s_m: float) -> int:
    """q = 1 + ⌈larg / s⌉ (rotina: qS, qN, qR), larg = b − 2c."""
    return 1 + _ceil_rotina(larg_m * 100.0 / (s_m * 100.0))


def _n_pontos(comp_m: float, s_m: float) -> int:
    """Círculos da distribuição num trecho: máx(1, ⌊ℓ / s⌋) (rotina: esc:pontos)."""
    return max(1, int(math.trunc(comp_m * 100.0 / (s_m * 100.0)))) if comp_m > 0 else 0


def _peca_pontos(marca, familia, bitola, s, quantidade, pts, gancho_cm, reto_cm=None) -> PecaEscada:
    tr = _trechos(pts)
    reto = reto_cm if reto_cm is not None else float(max(tr))
    return PecaEscada(marca, familia, bitola, s, quantidade, reto, gancho_cm, sum(tr),
                      tuple((round(x, 6), round(z, 6)) for x, z in pts), tr)


def lb_cm(fck: float, phi_mm: float) -> float:
    """ℓb (cm, para cima): NBR 6118:2023, 9.4.2.4, boa aderência, CA-50 (CA-60 até Ø5), ≥ 25Ø; fck ≥ 15 (esc:fck)."""
    from estructo.concreto.ancoragem import lb
    return float(_ceil_rotina(lb(max(15.0, fck), phi_mm, "CA-60" if phi_mm <= 5.0 else "CA-50") / 10.0))


def _apoios_da_ponta(apoios, extremo):
    na = [a for a in apoios if a.extremo == extremo]
    viga = next((a for a in na if a.tipo in ("Viga", "Pilar")), None)
    lajes = [a for a in na if a.tipo == "Laje"]
    topo = viga.z_topo if viga is not None else max((a.z_topo for a in lajes), default=None)
    return viga, topo, lajes


def armar(escada, cobrimento: float, par: ParametrosEscada = ParametrosEscada(), apoios=(),
          fck: float | None = None) -> ArmacaoEscada:
    """Armação de partida da escada lisa `escada` (`modelo.Escada`) com o cobrimento `cobrimento` (m); com `apoios`
    (corte A-A) nas duas pontas, a rotina de escadas do Eng. Rodrigo (D-541). `fck` (MPa) para o ℓb; None = 20 MPa
    (hipótese conservadora da D-541: o menor fck dá o maior ℓb)."""
    if es.tipo(escada) == "Plissada":                    # rotina de escadas, plissada.lsp (D-542)
        from estructo.aplicacoes import escada_plissada as ep
        return ep.armar(escada, cobrimento, par, tuple(apoios))
    if es.tipo(escada) in ("Espinha de peixe", "Balanço"):    # as regras da rotina estendidas (D-543)
        from estructo.aplicacoes import escada_viga as ev
        return ev.armar(escada, cobrimento, par, tuple(apoios), 20.0 if fck is None else float(fck))
    if apoios:
        vi, ti, _li = _apoios_da_ponta(apoios, "Início")
        vf, tf, _lf = _apoios_da_ponta(apoios, "Fim")
        if ti is not None and tf is not None:
            return _armar_com_apoios(escada, cobrimento, par, tuple(apoios), 20.0 if fck is None else float(fck))
    return _armar_partida(escada, cobrimento, par)


def _armar_com_apoios(escada, cobrimento, par, apoios, fck, delta: float = 0.0) -> ArmacaoEscada:
    """A rotina de escadas do Eng. Rodrigo (lisa.lsp 1.9, esc:lisa-geom e esc:lisa-desenha, D-541), em (s, z) do corte
    A-A: s em projeção a partir do pé, z = 0 no piso do pé; a linha dos cantos internos dos degraus é z = s·tg α.

    Patamar da rotina = laje do piso entre o lance e a viga (ou sem viga) na ponta; o de cima só quando cabe pela
    conferência da rotina (xs + c + 5 cm ≤ fim), senão o lance vai direto à viga.

    `delta` (m): a face de cima do lance em z = s·tg α + delta (0 na lisa; a viga inclinada da espinha de peixe e do
    balanço, `escada_viga`, D-543, tem o topo deslocado da linha dos cantos)."""
    base = _armar_partida(escada, cobrimento, par)
    h, b, c, L, u = base.espessura, base.largura, base.cobrimento, base.vao, base.um_sobre_cos
    tg = math.sqrt(max(u * u - 1.0, 0.0))
    al = math.atan(tg)
    vi, topo_i, li = _apoios_da_ponta(apoios, "Início")
    vf, ne, lf = _apoios_da_ponta(apoios, "Fim")
    f1, fn, fr = par.bitola_principal, par.bitola_negativa, par.bitola_reforco      # mm
    a = c + f1 / 2000.0                                 # eixo da barra a partir da face (rotina: a = c + f1/20 cm)
    hk = h - 2 * c                                      # gancho (espessura − 2 cobrimentos)
    larg = b - 2 * c
    # patamares (rotina: temPI/temPS, L1/L2)
    L1 = 0.0
    if li and (vi is None or vi.s1 < -1e-6):
        L1 = -(vi.s1 if vi is not None else min(x.s0 for x in li))
    temPI = L1 > 1e-6
    L2 = 0.0
    if lf and (vf is None or vf.s0 > L + 1e-6):
        L2 = (vf.s0 if vf is not None else max(x.s1 for x in lf)) - L
    xs = (ne - h + h * u - delta) / tg                          # quebra superior (face inferior)
    temPS = L2 > 1e-6 and (vf is None or xs + c + 0.05 <= L + L2 + 1e-9)
    if not temPS:
        L2 = 0.0
    x0 = -L1                                            # x = 0 da rotina
    Xe = L + L2 if temPS else max(L, vf.s0 if vf is not None else L)
    xi = (topo_i - h + h * u - delta) / tg                      # quebra inferior (face inferior)

    def yI(s):                                          # eixo da armadura inferior
        return s * tg + delta - (h - a) * u

    def xI(y):
        return (y - delta + (h - a) * u) / tg

    def xT(y, prof=a):                                  # eixo da armadura superior (a `prof` da face de cima)
        return (y - delta + prof * u) / tg

    def polar(p, ang, dist):
        return (p[0] + dist * math.cos(ang), p[1] + dist * math.sin(ang))

    yb, y1 = topo_i - h + a, topo_i - a
    y2, y4 = ne - h + a, ne - a
    xa = vi.s0 + a if vi is not None else x0 + a
    xb = vf.s1 - a if vf is not None else Xe - a
    # principal: gancho no pé (para baixo na viga, pedido de 29/11/2026), inferior do patamar inferior + lance, topo do patamar superior, gancho para baixo
    # o fundo do lance passa acima de yb já na ponta (balanço com viga sob o 1º degrau, topo deslocado δ): a barra
    # começa na linha do fundo, sem o trecho horizontal (pedido do Eng. Rodrigo, 24/11/2026, D-554 item 15)
    # gancho do pé: a rotina dobra para cima; o Eng. Rodrigo pediu em 29/11/2026 (thread «Detalhar escada com negativo
    # calculado») a dobra PARA BAIXO, para dentro da viga do pé, numa ÚNICA dobra: sem patamar inferior a barra segue
    # inclinada até a ponta na viga, sem o trecho horizontal, e desce dali. Só com viga ou pilar no pé que tenha altura
    # para o gancho (fundo do apoio abaixo da ponta mais o cobrimento); apoiado só em laje, continua para cima
    def _cabe(y):
        return vi is not None and (vi.z_topo - vi.altura) <= y - hk - c + 1e-9
    if not temPI and _cabe(yI(xa)):
        mP, desce = [(xa, yI(xa))], True
    else:
        mP = [(xa, yb), (xI(yb), yb)] if xI(yb) > xa + 1e-9 else [(xa, yI(xa))]
        desce = _cabe(mP[0][1])
    if xI(y4) <= xb:
        mP += [(xI(y4), y4), (xb, y4)]
    else:
        mP += [(xb, yI(xb))]
    nP = [(mP[0][0], mP[0][1] + (-hk if desce else hk))] + mP + [(mP[-1][0], mP[-1][1] - hk)]
    # inferior do patamar superior: da viga até o topo do lance, desce ℓb e gancho para o fundo
    nS = None
    if temPS:
        pt = (xT(y2), y2)
        mS = [(xb, y2), pt, polar(pt, al + math.pi, lb_cm(fck, f1) / 100.0)]
        nS = [(xb, y2 + hk)] + mS + [polar(mS[-1], al - math.pi / 2, hk)]
    # superior do patamar inferior: da viga até o fundo do lance, sobe ℓb e gancho para o topo
    pt = (xI(y1), y1)
    mN = [(xa, y1), pt, polar(pt, al, lb_cm(fck, fn) / 100.0)]
    nN = [(xa, y1 - hk)] + mN + [polar(mN[-1], al + math.pi / 2, hk)]
    # reforço do canto superior (empuxo ao vazio), só com patamar superior
    nR = None
    if temPS and par.reforco:
        ar = a + (f1 + fr) / 2000.0
        yr = ne - ar
        pt = (xT(yr, ar), yr)
        xr = min(pt[0] + par.perna_reforco, xb)
        mR = [(xr, yr), pt, polar(pt, al + math.pi, par.perna_reforco)]
        # ganchos que terminam na altura da ponta da perna da principal (eixo a `a` + hk do topo): o reforço corre
        # (Ø1 + Ør)/2 abaixo dela, então o gancho é hk − (Ø1 + Ør)/2 (= h − 2c − Ø com bitolas iguais); com hk a ponta
        # ficava a menos que o cobrimento da face de baixo (Eng. Rodrigo, 27/11/2026, D-554 item 7: «faça isso»)
        hkr = hk - (f1 + fr) / 2000.0
        nR = [(xr, yr - hkr)] + mR + [polar(mR[-1], al - math.pi / 2, hkr)]
    # distribuição: círculos na inferior em toda a laje e na superior dos patamares; quantidade = soma dos trechos
    sd = par.espacamento_distribuicao
    lst = ([(x0, yb), (xI(yb), yb)] if temPI else [(x0, yI(x0))]) + \
          ([(xI(y2), y2), (Xe, y2)] if temPS else [(Xe, yI(Xe))])
    kD = _n_pontos(sum(math.dist(p, q) for p, q in zip(lst, lst[1:])), sd)
    if temPI:
        kD += _n_pontos(xi - x0, sd)
    if temPS:
        kD += _n_pontos(Xe - xs, sd)
    hkd = max(0.05, hk - 0.02)                          # gancho da distribuição
    nD = [(0.0, hkd), (0.0, 0.0), (larg, 0.0), (larg, hkd)]
    gancho = _cm(hk)
    lista = []
    if nS is not None:
        lista.append(("chegada", f1, par.espacamento_principal, nS))
    lista += [("inferior", f1, par.espacamento_principal, nP), ("distribuicao", par.bitola_distribuicao, sd, nD),
              ("negativa", fn, par.espacamento_negativa, nN)]
    if nR is not None:
        lista.append(("reforco", fr, par.espacamento_reforco, nR))
    pecas = []
    for k, (fam, phi, s_, pts) in enumerate(lista, start=1):
        if fam == "distribuicao":
            pecas.append(_peca_pontos(k, fam, phi, s_, kD, pts, _cm(hkd)))
        else:
            g = _cm(hk - (f1 + fr) / 2000.0) if fam == "reforco" else gancho
            pecas.append(_peca_pontos(k, fam, phi, s_, _qtd_rotina(larg, s_), pts, g))
    arm = ArmacaoEscada(base.nome, b, h, c, L, base.subida, u, pecas)
    arm.rotina = {"temPI": temPI, "temPS": temPS, "x0": x0, "Xe": Xe, "xi": xi, "xs": xs, "ne": ne,
                  "topo_i": topo_i, "a": a, "linha_distribuicao": lst}
    return arm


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
    reto2 = _cm(par.extensao_negativa if par.extensao_negativa > 0 else par.fracao_negativa * L * u)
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


def documentos(edificio, pavimento, inclinada: bool = False, conjuntos=None) -> tuple[list, list[str]]:
    """Os documentos de armação das escadas lisas do pavimento, com o multiplicador das repetições do pavimento (a
    prancha de escada do escritório escreve «(X14)» no pavimento tipo de 14 andares); as que estão fora do arranjo
    vão para os avisos. As em L, em U e helicoidais vão pelo cálculo em cascas (K.9d5); `inclinada`: a carga delas vale na
    área inclinada dos lances (D-1676). VI.10e8: os lances que sustentam um patamar solto saem com ele, num detalhe só, no
    pavimento do patamar; `conjuntos`: o que `escada_com_patamar.detalhados` já fez no edifício."""
    from estructo.aplicacoes import escada_aplicacao as ea
    from estructo.aplicacoes import escada_com_patamar as ecp
    docs, avisos = [], []
    feitos, sem, prontos = ecp.detalhados(edificio, inclinada) if conjuntos is None else conjuntos
    for c in feitos:
        if c.pavimento is pavimento:
            doc, dele = prontos[c.laje.id]
            docs.append(doc)
            avisos += dele
    avisos += [f"{laje.nome}: patamar sustentado só pelos lances, sem armadura no detalhe da escada: {motivo}"
               for pav, laje, motivo in sem if pav is pavimento]
    com_patamar = {i for c in feitos for i in c.ids}
    # a escada de piscina são degraus maciços sobre o fundo, carga da piscina sem rigidez (D-819): não é lance de
    # escada lisa e não se detalha aqui (revisão PS.3b, B9: a escada era contada duas vezes)
    da_piscina = {i for pis in getattr(pavimento, "piscinas", None) or [] for i in pis.escadas}
    for e in getattr(pavimento, "escadas", []):
        if e.id in da_piscina or e.id in com_patamar:
            continue
        if es.muda_de_direcao(e):       # K.9d5 (D-2802)
            from estructo.aplicacoes import escada_especial_modelo as em
            doc, dela = em.documento(edificio, pavimento, e, inclinada)
            docs += [doc] if doc is not None else []
            avisos += dela
            continue
        motivo = recusa_da_escada(edificio, pavimento, e)
        if motivo is not None:          # «IMPOSSÍVEL DIMENSIONAR» (ID.2, D-1291): a planta e o corte com a tarja
            from estructo.aplicacoes import impossivel_dimensionar as imp
            avisos.append(f"{e.nome}: impossível dimensionar ({motivo})")
            docs.append(imp.de_escada(e, motivo, pavimento.id, getattr(pavimento, "repeticoes", 1) or 1))
            continue
        try:
            # P.6g3: pela aplicação, com os dados gravados no detalhe para a reconciliação; «6X» ao lado do nome (P.7q)
            doc = ea.novo(ea.dados_da_escada(edificio, pavimento, e))
        except ForaDoArranjo as erro:
            avisos.append(str(erro))
            continue
        docs.append(doc)
        avisos += ea.avisos_do_calculo(edificio, pavimento, e)       # P.12c-escada4
    return docs, avisos


def recusa_da_escada(edificio, pavimento, escada) -> str | None:
    """O motivo da escada lisa reta que o cálculo (`escada_lisa_dimensionamento`) não dimensiona no ELU
    (`impossivel_dimensionar.recusa_escada`); None para as que dimensionam ou não têm cálculo."""
    from estructo.aplicacoes import escada_apoios as eap
    from estructo.aplicacoes import escada_lisa_dimensionamento as edim
    from estructo.aplicacoes import impossivel_dimensionar as imp
    apoios, _avisos = eap.apoios_no_corte(edificio, pavimento, escada)
    dim = edim.dimensionar(escada, apoios, cobrimento_da_escada(edificio), float(edificio.fck_do_pavimento(pavimento)))
    return imp.recusa_escada(dim)
