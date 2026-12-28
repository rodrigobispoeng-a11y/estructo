"""AS.11d: as contas da escada de longarina central (D-4347). Sem Qt.

O degrau é um balanço para cada lado do tubo, com a carga distribuída ou com a força de 2,5 kN na ponta, na borda da frente (NBR 6120:2019, Tabela 10, nota t). A carga de um
lado só torce o tubo, que tem o giro preso no pé e no topo. A flexão e a força cortante do tubo vêm do pórtico, com a carga toda; a torção se soma a elas aqui (NBR 8800:2024, 5.5.2.2)."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import degraus_da_escada as dc
from estructo.aco import guarda_corpo_na_central as gc
from estructo.aco import ligacoes as lg
from estructo.aco import ligacoes_escada as le
from estructo.aco import monossimetricas as ms
from estructo.aco import pe_topo_escada as pt
from estructo.aco.barras import Passo
from estructo.aco.ligacoes import Conferencia
from estructo.aco.materiais import E, G, GAMA_A1, Aco
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import secao
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import degraus_da_escada as dg
from estructo.modelo import macros_escada_central as mc
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.guarda_corpo_na_central import guarda_corpos_da

CONCENTRADA = 2.5                        # kN
DA_FRENTE = 125.0                        # mm: a faixa do piso que trabalha com a chapa da frente, como em D-3632
SUPORTE, TUBO = "Suporte do degrau de escada", "Longarina central de escada"
CONCENTRADO, UM_LADO, TODA = "Concentrada de 2,5 kN na ponta", "Distribuída de um lado", "Distribuída"


# ------------------------------------------------------------------------------------------------ degrau
def borda_do_degrau(alto: float, t: float, faixa: float, aco: Aco) -> tuple[float, float, list[Passo]]:
    """(I em mm⁴, W em mm³) de uma chapa em pé de `alto` mm com a `faixa` de piso soldada em cima dela, tracionada. A borda de baixo, livre, é a comprimida: largura efetiva da
    alma do T (NBR 8800:2024, 5.3.4)."""
    b = ba.Elemento("frente", alto, t, 1, 0.75 * math.sqrt(E / aco.fy), *ba._AL).largura_efetiva(1.0, aco.fy)  # noqa: SLF001
    mesa, alma = max(faixa - t, 0.0) * t, b * t
    y = (mesa * t / 2 + alma * b / 2) / (mesa + alma)
    i = max(faixa - t, 0.0) * t ** 3 / 12 + mesa * (y - t / 2) ** 2 + t * b ** 3 / 12 + alma * (b / 2 - y) ** 2
    return i, i / max(y, b - y), [Passo("altura efetiva", b, "mm", "5.3.4.2"), Passo("faixa do piso", faixa, "mm"), Passo("I", i / 1e4, "cm⁴")]


def chapa_em_pe(alto: float, t: float, livre: float, aco: Aco) -> tuple[float, float, list[Passo]]:
    """(I em mm⁴, MRd em kN·m) da chapa sozinha, em balanço de `livre` mm: a flambagem lateral da seção sólida retangular (NBR 8800:2024, Tabela D.1), com Cb = 1."""
    area, i = alto * t, t * alto ** 3 / 12
    w, z, j, ry = t * alto ** 2 / 6, t * alto ** 2 / 4, alto * t ** 3 / 3, t / math.sqrt(12)
    mpl, mr, raiz, lam = min(z, 1.5 * w) * aco.fy, w * aco.fy, math.sqrt(j * area), livre / ry
    mn = ba._patamares(lam, 0.13 * E * raiz / mpl, 2 * E * raiz / mr, mpl, mr, 2 * E * raiz / lam)  # noqa: SLF001
    return i, mn / GAMA_A1 / 1e6, [Passo("λ", lam, "", "Tabela D.1"), Passo("Mpl", mpl / 1e6, "kN·m"), Passo("I", i / 1e4, "cm⁴")]


def do_balanco(v: dict, balanco: float, largura: float, proprio: float, gamas: dict) -> list[tuple[str, Conferencia]]:
    """O degrau de aço, com `balanco` e `largura` em mm e `proprio` em kN por metro dele. Cada borda leva a metade da carga distribuída, ou a força concentrada inteira."""
    aco, t, alto, a, saida = buscar_aco(v["aco"]), v["espessura"], mc.frente(v), balanco / 1000, []
    fixa, q = v["permanente"] * largura / 1000, v["variavel"] * largura / 1000
    grade = v["degrau"] == cj.DE_GRADE
    if grade:
        i, rd, passos = chapa_em_pe(alto, t, balanco, aco)
    else:
        i, w, passos = borda_do_degrau(alto, t, min(DA_FRENTE, largura / 2), aco)
        rd = w * aco.fy / GAMA_A1 / 1e6
    for nome, q_, p in ((TODA, q, 0.0), (CONCENTRADO, 0.0, CONCENTRADA)):
        md = (gamas["gama_peso_proprio"] * proprio + gamas["gama_permanente"] * fixa + gamas["gama_variavel"] * q_) / 2 * a ** 2 / 2 + gamas["gama_variavel"] * p * a
        flecha = 1e12 * ((proprio + fixa + q_) / 2 * a ** 4 / 8 + p * a ** 3 / 3) / (E * i)
        item = "Tabela D.1" if grade else "5.4.2"
        saida.append((nome, Conferencia("Flexão do degrau", item, md, rd, "kN·m", passos=(Passo("balanço", balanco, "mm"), *passos))))
        saida.append((nome, Conferencia("Flecha do degrau", "Tabela B.1", flecha, 2 * balanco / gamas["flecha_viga"], "mm", passos=(Passo("balanço", balanco, "mm"), Passo("I", i / 1e4, "cm⁴")))))
    if grade:                                                # as portantes, de uma borda à outra
        h, tb, passo, _malha = ps.medidas_da_grade(v["grade"])
        n, vao = math.floor(DA_FRENTE / passo + 1e-6), (largura - 2 * t) / 1000
        md, rd = gamas["gama_variavel"] * CONCENTRADA * vao / 4, n * tb * h ** 2 / 6 * aco.fy / GAMA_A1 / 1e6
        saida.append((CONCENTRADO, Conferencia("Flexão da grade", "5.4.2", md, rd, "kN·m", passos=(Passo("barras portantes", n), Passo("vão", vao, "m")))))
    return saida


def da_prancha(v: dict, balanco: float, largura: float, proprio: float, gamas: dict) -> list[tuple[str, Conferencia]]:
    """A prancha de madeira: o balanço `a` com a força P na ponta tem a flexão e a flecha do vão 2a com 2P no meio, e a força cortante e a torção de P."""
    m, saida = dc.Madeira(v["madeira"], v["umidade"]), []
    fixa, q = v["permanente"] * largura / 1000, v["variavel"] * largura / 1000
    for nome, q_, p in ((TODA, q, 0.0), (CONCENTRADO, 0.0, CONCENTRADA)):
        for x, quais in ((2 * p, ("Flexão", "Flecha")), (p, ("Cisalhamento",))):
            saida += [(nome, c) for c in dc.prancha(m, largura, v["prancha"], 2 * balanco, 1.0, proprio, fixa, q_, x, gamas, balanco=True) if c.titulo.startswith(quais)]
    return saida


def prancha_com_corrimao(v: dict, balanco: float, largura: float, proprio: float, gamas: dict, tomba: float) -> list[Conferencia]:
    """A flexão da prancha com o momento `tomba` (kN·m) do montante, na largura da placa dele, e a sobrecarga distribuída, na largura toda."""
    from estructo.modelo.guarda_corpo_na_central import MEIA_NA_MADEIRA
    m, t = dc.Madeira(v["madeira"], v["umidade"]), v["prancha"]
    fixa = gamas["gama_peso_proprio"] * proprio + (gamas["gama_permanente"] * v["permanente"] + gamas["gama_variavel"] * v["variavel"]) * largura / 1000
    da_carga, faixa = fixa * (balanco / 1000) ** 2 / 2, min(2 * MEIA_NA_MADEIRA, largura)
    return [Conferencia("Flexão da prancha", "NBR 7190-1, 6.3", 6e6 * (da_carga / largura + tomba / faixa) / t ** 2, m.fmd(), "MPa", passos=(
        Passo("M do montante", tomba, "kN·m"), Passo("largura que o leva", faixa, "mm"), Passo("M da carga", da_carga, "kN·m"), Passo("t", t, "mm")))]


# ------------------------------------------------------------------------------------------------ suporte
def no_tubo(titulo: str, q: float, perna: float, fw: float, parede: tuple[float, float], *passos: Passo) -> Conferencia:
    """O filete na `parede` = (mm, fy) do tubo: o metal da solda ou a parede ao cisalhamento, o menor (NBR 8800:2024, 6.2.5)."""
    x = le.cordao(titulo, q, perna, fw, *passos, Passo("parede", parede[0], "mm"))
    return replace(x, rd=min(x.rd, 0.6 * parede[1] * parede[0] / GAMA_A1))


def do_suporte(v: dict, r: mc.Central, cargas: tuple[float, float, float], perna: float, parede: tuple[float, float], traves: float = 0.0) -> list[Conferencia]:
    """`cargas`: (para baixo, kN; tombando de lado e ao longo da escada, kN·m) no meio do suporte; `parede`: (mm, fy) do tubo; `traves`: kN de través, da força no corrimão. Os parafusos levam os
    dois momentos em binário, sem o alívio da carga."""
    from estructo.aco.fabricacao import PARAFUSOS
    aco, (d, furo, _porca), t = buscar_aco(v["aco"]), PARAFUSOS[v["diametro"]], v["t_suporte"]
    baixo, de_lado, ao_longo = cargas
    fila, passo, comp, b = 2000 * r.fila, 2000 * r.furo, 1000 * r.comp, 1000 * r.b
    ft = 1000 * (de_lado / (2 * fila) + ao_longo / (2 * passo))
    madeira, fw = v["degrau"] == cj.DE_MADEIRA, le.eletrodo("E70XX")
    c = lg.combinados(ft, traves / 4, d, lg.classe(dg.classe_do_parafuso(v)))
    comuns = (Passo("V", baixo, "kN"), Passo("M de lado", de_lado, "kN·m"), Passo("M ao longo", ao_longo, "kN·m"), *((Passo("de través", traves, "kN"),) if traves else ()))
    saida = [Conferencia("Parafusos do degrau", "6.3.3.1", ft, ft / math.sqrt(c.sd) if c.sd else 1.0, passos=(*comuns, Passo("entre as filas", fila, "mm"), Passo("entre eles, ao longo", passo, "mm")))]
    # as chapas deitadas: a do suporte sai da chapa em pé; a do assento, das frentes do degrau
    da_chapa, da_borda = fila / 2 - b / 2 - t, 1000 * mc.BORDA
    leva = min(1.75 * da_chapa, da_borda) + min(1.75 * da_chapa, passo / 2)
    saida.append(le.placa_rigida("Flexão da chapa do suporte", t, da_chapa, leva, d, ft, aco.fu))
    aperta = baixo / 2 + 1000 * de_lado / fila + 1000 * ao_longo / passo
    saida.append(Conferencia("Flexão da chapa do suporte", "5.4.2", aperta * da_chapa / 1000, comp / 2 * t * t / 4 * aco.fy / GAMA_A1 / 1e6, "kN·m", passos=(
        *comuns, Passo("força numa fila", aperta, "kN"), Passo("balanço", da_chapa, "mm"), Passo("largura", comp / 2, "mm"))))
    if madeira:
        m = dc.Madeira(v["madeira"], v["umidade"])
        saida.append(Conferencia("Arruela do parafuso na prancha", "EN 1995-1-1, 8.5.2", ft, dc.no_piso_de_madeira(m, d, furo), passos=comuns))
        area = 2000 * mc.DE_LADO * comp / 2
        saida.append(Conferencia("Apoio da prancha no suporte", "NBR 7190-1, 6.2", 1000 * aperta / area, m.fc90d, "MPa", passos=(*comuns, Passo("área", area, "mm²"))))
    else:
        da_frente = 1000 * mc.JUNTO_DA_FRENTE + da_borda
        leva = min(1.75 * da_frente, 1000 * mc.DE_LADO) + min(1.75 * da_frente, fila / 2)
        saida.append(le.placa_rigida("Flexão do assento do degrau", t, da_frente, leva, d, ft, aco.fu))
        # o filete do assento na frente do degrau: a força concentrada fica quase toda nela
        q = 1000 * baixo / (1000 * r.larg) + 6e6 * de_lado / (1000 * r.larg) ** 2
        saida.append(le.cordao("Solda do assento", q, lg.perna_minima(min(t, v["espessura"])), fw, *comuns, Passo("comprimento", 1000 * r.larg, "mm")))
    return [*saida, *_em_pe(v, r, cargas, comuns, perna, parede, aco, fw, traves)]


def _em_pe(v: dict, r: mc.Central, cargas, comuns, perna: float, parede, aco: Aco, fw: float, traves: float = 0.0) -> list[Conferencia]:
    """Uma das duas chapas em pé, com a metade da carga e o binário de lado, e as soldas dela em cima e no tubo. A força `traves` tomba o suporte até o tubo e dobra as duas chapas."""
    baixo, de_lado, ao_longo = cargas
    t, comp = v["t_suporte"], 1000 * r.comp
    g = r.s.degraus[1]
    livre = 1000 * (g.z - r.sob - r.ts - r.alto(r.meio(g) - r.comp / 2))          # do tubo à chapa deitada, na frente
    n, m = baixo / 2 + (1000 * de_lado + traves * livre) / (1000 * r.b + t), ao_longo / 2
    chi = ba.fator_chi(livre / (t / math.sqrt(12)) / math.pi * math.sqrt(aco.fy / E))
    fd = aco.fy / GAMA_A1
    razao = 1000 * n / (chi * t * comp * fd) + 6e6 * m / (t * comp ** 2 * fd) + 1000 * traves / 2 * livre / 2 / (comp * t * t / 4 * fd)
    passos = (*comuns, Passo("N", n, "kN"), Passo("altura livre", livre, "mm"), Passo("χ", chi))
    # o cordão mais curto: perto do pé a chapa é cortada em cima da placa
    embaixo = 1000 * min(math.dist(c[0], c[3]) for c in map(r.chapa_em_pe, r.s.degraus[1:]))
    # na solda do tubo a carga desce ao meio do cordão; a componente ao longo dele entra pela resultante
    # de través, o cordão puxa a chapa contra a parede: a força e o momento da chapa, em binário na altura em que elas se encostam
    na_parede = 1000 * n / embaixo + 6e6 * m / embaixo ** 2 + 500 * traves * (1 + livre / 2 / (1000 * mc.SOBREPOE)) / embaixo
    em_cima = (1000 * n / comp + 6e6 * m / comp ** 2) / 2
    return [Conferencia("Chapa em pé do suporte", "5.5.1.2", razao, 1.0, "", passos=passos),
            no_tubo("Solda do suporte no tubo", na_parede, perna, fw, parede, *comuns, Passo("N", n, "kN"), Passo("comprimento", embaixo, "mm")),
            le.cordao("Solda da chapa do suporte", em_cima, lg.perna_minima(t), fw, *comuns, Passo("N", n, "kN"), Passo("comprimento", comp, "mm"))]


def do_primeiro(v: dict, r: mc.Central, p: float, largura: float, fundo: float, da_frente: float, placa: tuple[float, float], furo: float, perna: float, fck: float,
                tomba: float | None = None) -> list[Conferencia]:
    """O primeiro degrau, que se apoia na placa do pé e não no tubo: a força `p`, kN, na ponta puxa uma chapa em pé para cima e aperta a outra. A metade da `placa` = (largura, t) em mm
    leva a puxada em balanço até os chumbadores da frente, a `da_frente` mm do meio do suporte; `furo`: deles, que desconta da seção; `fundo`: do degrau, em mm. A força pode estar na borda da
    frente ou na de trás, a pior para a placa. `tomba`: em vez dela, kN·m da força no corrimão e da carga de um lado, com `p` no meio da largura do degrau."""
    aco, comp, t = buscar_aco(v["aco"]), 1000 * r.comp, v["t_suporte"]
    binario, m = (p * largura / 2 if tomba is None else tomba) / (r.b + r.ts), p * fundo / 4000 if tomba is None else 0.0           # kN; kN·m ao longo da escada, em cada chapa
    puxa, aperta = max(binario - p / 2, 0.0), binario + p / 2
    passos = (Passo("P", p, "kN"), Passo("binário", binario, "kN"), Passo("puxa", puxa, "kN"))
    sigma = pt.bp.pressao_resistente(fck, 1.0)
    c = min(placa[1] * math.sqrt(aco.fy / GAMA_A1 / (3 * sigma)), 500 * r.b)      # EN 1993-1-8:2005, 6.2.5(4)
    w = (placa[0] / 2 - furo) * placa[1] ** 2 / 4
    return [Conferencia("Flexão da placa do pé no primeiro degrau", "5.4.2", puxa * da_frente / 1000 + m, w * aco.fy / GAMA_A1 / 1e6, "kN·m", passos=(
                *passos, Passo("até os chumbadores", da_frente, "mm"), Passo("meia placa", placa[0] / 2, "mm"), Passo("t", placa[1], "mm"))),
            le.cordao("Solda do primeiro degrau na placa", 1000 * aperta / comp + 6e6 * m / comp ** 2, perna, le.eletrodo("E70XX"), *passos, Passo("comprimento", comp, "mm")),
            Conferencia("Pressão no concreto no primeiro degrau", "6.6.5", 1000 * aperta / ((t + 2 * c) * comp) + 6e6 * m / ((t + 2 * c) * comp ** 2), sigma, "MPa", passos=(
                *passos, Passo("balanço", c, "mm"), Passo("comprimento", comp, "mm")))]


# ------------------------------------------------------------------------------------------------ tubo
def torcao_no_tubo(r: mc.Central, largura: float, q: float, p: float) -> dict[str, tuple[float, float]]:
    """caso → (kN·m no pé, no resto do tubo e no topo), em torno do eixo da escada em planta, com `q` kN/m² de um lado só ou `p` kN na ponta de um degrau. Os degraus que ficam à frente do
    pé descem nele."""
    s = r.s
    comeco, fim = s.degraus[0].x, s.degraus[-1].x + s.degraus[-1].comprimento
    por_m, pe = q * largura ** 2 / 8, r.pe
    topo = por_m * (fim - pe) ** 2 / 2 / (s.nos[-1][0] - pe)
    return {UM_LADO: (por_m * (fim - comeco) - topo, max(topo, por_m * (fim - pe) - topo)), CONCENTRADO: (p * largura / 2,) * 2}


def do_tubo(s, aco: Aco, comprimento: float, esforcos: np.ndarray, nomes: list[str], torcoes: dict, seno: float, de_traves: dict | None = None) -> list[tuple[str, Conferencia]]:
    """`esforcos`: combinação × estação × (N, Vy, Vz, T, My, Mz) do pórtico; `torcoes`: caso → kN·m em torno do eixo da escada em planta; a parte dela fora do eixo do tubo, com o
    `seno` da inclinação, o dobra de lado. `de_traves`: caso → (kN·m, kN) da força no corrimão, que o dobra de lado."""
    trd = ms.torcao(s, aco, comprimento)
    nrd, mx, my = ba.compressao(s, aco, comprimento, comprimento).rd, ba.flexao_x(s, aco, comprimento).rd, ba.flexao_y(s, aco).rd
    vrd, saida = ba.cortante_y(s, aco).rd, []
    f = np.abs(esforcos)
    for caso, t in torcoes.items():
        m_lado, v_lado = (de_traves or {}).get(caso, (0.0, 0.0))
        no_eixo, de_lado = t * math.sqrt(1 - seno ** 2), t * seno + m_lado
        saida.append((caso, Conferencia("Torção da longarina", "5.5.2.1", no_eixo, trd.rd, "kN·m", passos=trd.passos)))
        axial, momento, corte = f[..., 0] / nrd, f[..., 4] / mx + (f[..., 5] + de_lado) / my, np.hypot(f[..., 1] + v_lado, f[..., 2]) / vrd
        razao = np.array([[ms.interacao_com_torcao(a, m, c, no_eixo / trd.rd) for a, m, c in zip(*x)] for x in zip(axial, momento, corte)])
        k, e = np.unravel_index(razao.argmax(), razao.shape)
        saida.append((f"{nomes[k]}, {caso[0].lower()}{caso[1:]}", Conferencia("Flexão com torção da longarina", "5.5.2.2", float(razao[k, e]), 1.0, "", passos=(
            Passo("N/NRd", axial[k, e]), Passo("ΣM/MRd", momento[k, e]), Passo("V/VRd", corte[k, e]), Passo("T/TRd", no_eixo / trd.rd)))))
    return saida


def giro_no_meio(r: mc.Central, s, comprimento: float, largura: float, q: float, p: float) -> dict[str, float]:
    """caso → rad no meio do vão do tubo, em serviço: t·L²/(8·G·J) com a carga de um lado e T·L/(4·G·J) com a força na ponta de um degrau."""
    gj, cos = 1000 * G * s.j, 1 / r.inclina
    total = q * largura ** 2 / 8 * sum(g.comprimento for g in r.s.degraus) * cos
    return {UM_LADO: total * comprimento / (8 * gj), CONCENTRADO: p * largura / 2 * cos * comprimento / (4 * gj)}


# ------------------------------------------------------------------------------------------------ topo na viga de aço
def solda_no_topo(fz: float, fx: float, contorno, furo: float, perna: float, parede: tuple[float, float], t: float, aco: Aco, fw: float, fy: float = 0.0) -> list[Conferencia]:
    """A chapa em pé do último degrau, que segue até os parafusos do topo: o cordão dela no tubo, na borda de baixo, e a flexão na ponta do tubo. `contorno`: (x, z) em mm; `furo`: x dos
    parafusos; `fy`: kN de través, que a dobra no lado fraco e puxa o cordão para fora da parede."""
    (xa, za), (xb, zb) = contorno[1], contorno[2]
    comp, ao_furo = math.dist((xa, za), (xb, zb)), furo - (xa + xb) / 2
    forca, m = math.hypot(fx, fz), abs(fz) * ao_furo / 1000 + abs(fx) * abs(zb - contorno[0][1]) / 2000
    q = math.hypot(1000 * forca / comp + 6e6 * m / comp ** 2, 1000 * abs(fy) / comp * (1 + abs(ao_furo) / (1000 * mc.SOBREPOE)))
    # além da borda de trás do degrau a chapa só vai até a altura da ligação
    cima = contorno[-2][1] if len(contorno) > 4 and xb > contorno[-2][0] else contorno[0][1]
    alto, na_ponta = cima - zb, abs(fz) * (furo - xb) / 1000
    passos = (Passo("V", abs(fz), "kN"), Passo("H", abs(fx), "kN"), Passo("M", m, "kN·m"))
    return [no_tubo("Solda da chapa em pé no topo", q, perna, fw, parede, *passos, Passo("comprimento", comp, "mm")),
            Conferencia("Chapa em pé no topo", "5.5.1.2", na_ponta / (t * alto ** 2 / 6 * aco.fy / GAMA_A1 / 1e6) + abs(fx) / (t * alto * aco.fy / GAMA_A1 / 1e3)
                        + abs(fy) * (furo - xb) / 1000 / (t ** 2 * alto / 6 * aco.fy / GAMA_A1 / 1e6), 1.0, "", passos=(*passos, Passo("altura", alto, "mm"), Passo("t", t, "mm")))]


# ------------------------------------------------------------------------------------------------ no edifício
def verificar(edificio, c, pecas: dict, barras: dict, aco_do_perfil, v_: dict, faltas: dict, portico) -> list:
    from estructo.aco.escadas import DEGRAU, PE_E_TOPO, _conferidas, _descricao, _material_do_piso, _piores, _solda
    from estructo.aco.verificacao_edificio import PerfilVerificado
    v = cj.conferir(cj.ESCADA_CENTRAL, c.parametros)

    def falta(texto):
        faltas.setdefault(("Escada de longarina central", texto), []).append(c.nome)
    try:
        r = mc.resolver(c, v, edificio)
    except cj.ConjuntoInvalido:
        falta("escada; aplique a macro de novo")
        return []
    madeira, tubo, s = v["degrau"] == cj.DE_MADEIRA, barras.get(c.barras.get("LC1")), r.s
    de_cada = ("DG{}", "SU{}", "CL{}E", "CL{}D", "SS{}", "SL{}", "PI{}", *(() if madeira else ("DG{}F", "DG{}T", "DG{}E", "DG{}D", "AS{}", "SA{}", "SDG{}")))
    if tubo is None or any(c.criadas.get(k.format(g.k)) not in pecas for g in s.degraus for k in de_cada if k != "SL{}" or r.encosta(g)):
        falta("escada; há chapa, parafuso, solda ou a longarina fora do modelo")
        return []
    q, aco = secao(tubo.perfil), buscar_aco(v["aco"])
    piso, gv, larg = pecas[c.criadas["DG2"]], v_["gama_variavel"], v["largura"]
    # --- o degrau
    from estructo.modelo.macros_escada import peso
    chapas = {k: pecas[i] for k, i in c.criadas.items() if i in pecas and hasattr(pecas[i], "contorno")}
    x0, x1 = r.bordas(s.degraus[0])
    fundo, balanco = 1000 * (x1 - x0), 1000 * (larg / 2 - r.b / 2 - r.ts)
    proprio = peso([chapas[k.format(2)] for k in de_cada if k.startswith(("DG", "AS")) and k.format(2) in chapas])
    corrimaos = gc.na_escada(edificio, c, r, barras, gv, v_["gama_peso_proprio"])
    casos = (da_prancha if madeira else do_balanco)(v, balanco, fundo, proprio / larg, v_)
    if madeira:
        casos += [(gc.FORCA, x) for y in corrimaos for x in prancha_com_corrimao(v, balanco, fundo, proprio / larg, v_, y.momento(v["prancha"] / 1000)[0])]
    if portico is not None:                                  # a ponta do degrau também desce com o giro do tubo
        giro = giro_no_meio(r, q, tubo.comprimento, larg, v["variavel"], CONCENTRADA)
        for nome, da_carga in ((CONCENTRADO, CONCENTRADO), (UM_LADO, TODA)):
            do_degrau = max(x.sd for n, x in casos if n == da_carga and x.titulo in ("Flecha do degrau", "Flecha instantânea da prancha"))
            casos.append((nome, Conferencia("Flecha da ponta do degrau, com o giro da longarina", "Tabela B.1", do_degrau + 500 * larg * giro[nome], 1000 * larg / v_["flecha_viga"], "mm", passos=(
                Passo("do degrau", do_degrau, "mm"), Passo("giro", 1000 * giro[nome], "mrad"), Passo("largura", 1000 * larg, "mm")))))

    def linha(peca, nome, tipo, casos, comprimento=0.0):
        return PerfilVerificado(peca.id, f"{c.nome}-{nome}", tipo, peca.perfil if peca is tubo else _descricao(peca), (aco_do_perfil(tubo.perfil).nome if peca is tubo else _material_do_piso(peca, aco)),
                                comprimento, (0.0, 0.0), 0.0, (), verificacoes=_piores([x for n, y in casos for x in _conferidas([y], n)]))
    saida = [linha(piso, "DG2", DEGRAU, casos, larg)]
    # --- o suporte, com o peso do degrau e o dele
    area = s.p * larg
    fixo = v_["gama_peso_proprio"] * (proprio + peso([chapas[k] for k in ("SU2", "CL2E", "CL2D")])) + v_["gama_permanente"] * v["permanente"] * area
    parede = (1000 * q.tw, aco_do_perfil(tubo.perfil).fy)
    perna = min(_solda(edificio, pecas, c.criadas[f"SL{g.k}"])[0] for g in s.degraus[1:])
    casos, p, dist = [], gv * CONCENTRADA, gv * v["variavel"]
    for x in corrimaos:                                      # com a sobrecarga inteira, dos dois lados ou só no da força (D-4445)
        tomba, h = x.momento(r.sob)
        for baixo, de_lado in ((dist * area, 0.0), (dist * area / 2, dist * area * larg / 8)):
            casos += [(gc.FORCA, y) for y in do_suporte(v, r, (fixo + baixo, de_lado + tomba, 0.0), perna, parede, h)]
    for nome, cargas in ((CONCENTRADO, (fixo + p, p * larg / 2, p * fundo / 2000)), (UM_LADO, (fixo + dist * area / 2, dist * area * larg / 8, 0.0)), (TODA, (fixo + dist * area, 0.0, 0.0))):
        casos += [(nome, x) for x in do_suporte(v, r, cargas, perna, parede)]
    saida.append(linha(chapas["SU2"], "suporte", SUPORTE, casos))
    if portico is None:
        return saida
    ks = portico.da_peca(tubo.id)
    if not ks:
        falta("torção da longarina, do pé e do topo; ela não está no pórtico")
        return saida
    if len(guarda_corpos_da(c, edificio.conjuntos_metalicos)) > 1:                            # só chega aqui o copiado sem a escada dele
        falta("escada com dois guarda-corpos presos nela; apague o copiado ou lance-o na escada dele")
    # --- o tubo
    torcoes, seno = torcao_no_tubo(r, larg, dist, p), s.rampa / r.inclina
    do_corrimao = {f"{gc.FORCA}{'' if k == 0 else f' ({k + 1})'}": x.no_tubo(r) for k, x in enumerate(corrimaos)}
    de_traves = {n: (x.momento, max(x.traves_no_pe, x.traves_no_topo)) for n, x in do_corrimao.items()}
    no_tubo_ = {**{n: t[1] for n, t in torcoes.items()}, **{n: gc.ao_longo_do_tubo(gc.nas_pontas(x, torcoes[UM_LADO], seno, tubo.comprimento, _torcao_sobre_flexao(q)), seno) for n, x in do_corrimao.items()}}
    casos = [x for k in ks for x in do_tubo(q, aco_do_perfil(tubo.perfil), tubo.comprimento, portico._esforcos(k), portico._nomes_da(k), no_tubo_, seno, de_traves)]  # noqa: SLF001
    saida.append(linha(tubo, "longarina", TUBO, casos, tubo.comprimento))
    # --- o pé e o topo, com a pior das torções
    if (feito := _pe(edificio, c, v, r, pecas, tubo, q, portico, *({n: t[k] for n, t in torcoes.items()} for k in (0, 1)), p, fundo, seno, falta, corrimaos)):
        saida.append(linha(pecas[c.criadas["PB"]], "pé", PE_E_TOPO, feito))
    if (feito := _topo(edificio, c, v, r, pecas, barras, tubo, q, portico, torcoes, seno, aco_do_perfil, falta, corrimaos)):
        saida.append(linha(pecas[c.criadas.get("CTE") or c.criadas["CT"]], "topo", PE_E_TOPO, feito))
    return saida


def _pe(edificio, c, v, r, pecas, tubo, q, portico, torcoes: dict, no_topo: dict, p: float, fundo: float, seno: float, falta, corrimaos=()) -> list:
    from estructo.aco.escadas import _extremas, _lados, _solda
    placa, grupo, solda, d = *(pecas.get(c.criadas.get(k)) for k in ("PB", "CB")), _solda(edificio, pecas, c.criadas.get("SB")), pt.CHUMBADORES[v["chumbador"]]
    do_degrau = _solda(edificio, pecas, c.criadas.get("SP"))
    if placa is None or grupo is None or solda is None or do_degrau is None or len(grupo.lugares) not in (4, 6):
        return falta("placa do pé; a chapa, os chumbadores ou a solda não estão no modelo") or []
    s, meio = r.s, np.mean(grupo.lugares, axis=0)
    furos = [(1000 * float((np.asarray(x) - meio) @ s.d), 1000 * float((np.asarray(x) - meio) @ s.w)) for x in grupo.lugares]
    # a placa vai mais longe para a frente, embaixo do primeiro degrau; conta a parte igual dos dois lados dos chumbadores
    lados = (2 * max(abs(x) for x, _y in furos) + 70.0, _lados(placa)[1])
    fck = edificio.fck_do_pavimento(min(edificio.pavimentos, key=lambda x: abs(x.cota - float(s.O[2]))))
    corte = (1000 * r.h * r.inclina / r.rampa, 1000 * r.b)
    eixos, extremas = np.array([s.d, s.w, (0.0, 0.0, 1.0)]), portico.no_apoio(tubo.id, False)
    pior, no_primeiro, filas = max(torcoes.values()), torcoes[CONCENTRADO], len(furos) // 2
    casos = [(x, pior, pior * seno, False) for x in _extremas(*extremas, eixos, (0.0, 0.0))]
    casos += [(x, no_primeiro, no_primeiro * seno, True) for x, *_t in casos]
    for x in corrimaos:                                      # o primeiro degrau entrega o dele aos chumbadores da frente, com a parte deles do que vem pelo tubo
        y = x.no_tubo(r)
        direto = gc.juntas(y.na_placa, 0.0)
        for (no_plano, de_pe, traves), _topo_ in gc.nas_pontas(y, (torcoes[UM_LADO], no_topo[UM_LADO]), seno, tubo.comprimento, _torcao_sobre_flexao(q)):
            casos += [(z, t, de_pe, na_frente) for z in _com_corrimao(extremas, eixos, traves) for t, na_frente in ((direto + no_plano, False), (direto + no_plano / filas, True))]
    saida = [(nome, x) for (nome, f), torcao, de_pe, na_frente in casos
             for x in pt.pe_da_central(f, torcao, de_pe, furos, lados, placa.espessura, corte, 1000 * q.tw, *solda, d, grupo.embutimento, grupo.graute, fck, buscar_aco(v["aco"]), na_frente)]
    ate = 1000 * (min(float((np.asarray(x) - s.O) @ s.d) for x in grupo.lugares) - r.meio(s.degraus[0]))
    da_placa = v["largura"], fundo, ate, (lados[1], placa.espessura), pt.anc.PARABOLTS[d].furo, do_degrau[0], fck
    saida += [(CONCENTRADO, x) for x in do_primeiro(v, r, p, *da_placa)]
    meia = p / CONCENTRADA * v["variavel"] * fundo / 1000 * v["largura"] / 2      # kN, a sobrecarga de um lado do degrau
    for x in corrimaos:
        saida += [(gc.FORCA, y) for y in do_primeiro(v, r, meia, *da_placa, x.postes[0][1] * (x.postes[0][2] - r.da_placa) + x.peso + meia * v["largura"] / 4)]
    return saida


def _torcao_sobre_flexao(q) -> float:
    """G·J/(E·I) do tubo, dobrado de lado."""
    return G / E * q.j / q.iy


def _com_corrimao(extremas, eixos, traves: float) -> list:
    from estructo.aco.escadas import _extremas
    return [(nome if nome.endswith("corrimão") else f"{nome} e corrimão", f) for nome, f in _extremas(*extremas, eixos, (traves, 0.0)) if nome.endswith("corrimão") or not traves]


def _topo(edificio, c, v, r, pecas, barras, tubo, q, portico, torcoes: dict, seno: float, aco_do_perfil, falta, corrimaos=()) -> list:
    from estructo.aco.escadas import _extremas, _lados, _na_chapa, _solda
    s, aco = r.s, buscar_aco(v["aco"])
    viga, eixos = s.apoio, np.array([s.d, s.w, (0.0, 0.0, 1.0)])
    chaves = ("CTE", "CTD", "PTE", "PTD", "SCE", "SCD", "TP") if viga is not None and viga.aco else ("CT", "CC", "SC")
    if viga is None or any(c.criadas.get(k) not in pecas for k in chaves):
        return falta("ligação do topo, que não está no modelo") or []
    pior, extremas = max(t[1] for t in torcoes.values()), portico.no_apoio(tubo.id, True)
    forcas = [(*x, pior, pior * seno, None) for x in _extremas(*extremas, eixos, (0.0, 0.0))]
    for x in corrimaos:
        estados = [topo for _pe_, topo in gc.nas_pontas(x.no_tubo(r), torcoes[UM_LADO], seno, tubo.comprimento, _torcao_sobre_flexao(q))]
        forcas += [(*z, no_plano, de_pe, estados[0][0]) for no_plano, de_pe, traves in estados for z in _com_corrimao(extremas, eixos, traves)]
    t, saida = v["t_topo"], []
    if viga.aco:
        chapa, grupo, solda, ultimo = pecas[c.criadas["CTE"]], pecas[c.criadas["PTE"]], _solda(edificio, pecas, c.criadas["SCE"]), s.degraus[-1]
        perna = _solda(edificio, pecas, c.criadas[f"SL{ultimo.k}"])[0]
        perfil = next((x.perfil for y in edificio.pavimentos for x in y.vigas if x.id == viga.id), "") or getattr(barras.get(viga.id), "perfil", "")
        sv, furos, (lx, ly) = secao(perfil), _na_chapa(chapa, grupo.lugares), _lados(chapa)
        do_furo, entre = lx / 2 - furos[0][0], r.b + 2 * r.ts + t / 1000                          # entre as duas chapas, m
        em_pe = pecas[c.criadas[f"CL{ultimo.k}E"]]
        contorno, furo = [(1000 * x, 1000 * z) for x, z in em_pe.contorno], 1000 * float((np.asarray(grupo.lugares[0]) - np.asarray(em_pe.origem)) @ s.d)
        alma, d_viga = 1000 * sv.tw, 1000 * (viga.livre[1] - viga.livre[0])
        da_alma = alma ** 2 * aco_do_perfil(perfil).fy / GAMA_A1 / 1e3                             # kN em cada chapa
        for nome, (fx, fy, fz), torcao, de_pe, livre in forcas:
            # as faixas da alma da viga atrás das duas chapas se sobrepõem: a força toda, na largura das duas juntas
            saida.append((nome, Conferencia("Flexão da alma da viga do topo", "5.4.2", abs(fx), min(2.0, 1 + 1000 * entre / d_viga) * alma ** 2 * aco_do_perfil(perfil).fy / GAMA_A1 / 1e3, passos=(
                Passo("tw", alma, "mm"), Passo("entre as chapas", 1000 * entre, "mm"), Passo("altura livre", d_viga, "mm")))))
            # escoando, a alma da viga não segura mais o giro em torno da vertical: a torção fica no caminho entre a ponta presa e a livre, que tem o caso dela (D-4445)
            cede = livre is not None and de_pe > (cabe := max(da_alma - abs(fx) / 2, 0.0) * entre)
            if cede:
                torcao, de_pe = livre + (torcao - livre) * cabe / de_pe, cabe
            # a torção divide-se em binário entre as duas chapas: soma na mais carregada
            uma = (abs(fx) / 2 + de_pe / entre, abs(fy) / 2, abs(fz) / 2 + torcao / entre)
            saida += [(nome, x) for x in pt.topo_no_aco(uma, [y + ly / 2 for _x, y in furos], ly, lx - do_furo, do_furo, do_furo + 1000 * abs(viga.eixo - viga.alma), chapa.espessura,
                                                        grupo.diametro, *solda, (v["t_suporte"], aco.fu), (1000 * sv.tw, aco_do_perfil(perfil).fy), aco)
                      if not (cede and x.titulo == "Flexão da alma da viga do topo")]
            saida += [(nome, x) for x in solda_no_topo(uma[2], uma[0], contorno, furo, perna, (1000 * q.tw, aco_do_perfil(tubo.perfil).fy), v["t_suporte"], aco, le.eletrodo("E70XX"), uma[1])]
        return saida
    chapa, grupo, solda, d = pecas[c.criadas["CT"]], pecas[c.criadas["CC"]], _solda(edificio, pecas, c.criadas["SC"]), pt.CHUMBADORES[v["chumbador"]]
    (lx, ly), furos = _lados(chapa), [(y, x) for x, y in _na_chapa(chapa, grupo.lugares)]
    pav, x = next((y, x) for y in edificio.pavimentos for x in y.vigas if x.id == viga.id)
    fck = edificio.fck_protendido(pav) if x.protensao != "Não" else edificio.fck_do_pavimento(pav)
    # do meio dos chumbadores, que não é o da chapa: ela e o bloco valem pelo lado mais curto, a favor da segurança
    centro, meio = np.mean(np.asarray(grupo.lugares, float), axis=0), sum(y for y, _x in furos) / len(furos)
    furos, ly = [(y - meio, x) for y, x in furos], ly - 2 * abs(meio)
    pontas = min(math.dist(centro[:2], y[:2]) for y in (x.pontos[0], x.pontos[-1]))
    bloco = (2000 * float(min(viga.topo - centro[2], centro[2] - viga.fundo)), 2000 * pontas, 2000 * (viga.eixo - viga.face))
    # em torno da vertical, uma coluna de chumbadores puxa e a chapa aperta o concreto na linha da outra: a aba dela, do tubo até lá, tem de aguentar a flexão
    lado, corte, da_face = max(y for _x, y in furos), (1000 * r.h * r.inclina, 1000 * r.b), viga.eixo - viga.face
    braco, aba = 2 * lado / 1000, lado - 500 * r.b
    # as forças estão no nó do pórtico, no eixo da viga e do tubo: vão com os momentos ao meio dos chumbadores e, na solda, ao do tubo na face (D-4447)
    no_tubo_, acima = r.eixo(viga.face - t / 1000), s.nos[-1][1] - (float(centro[2]) - float(s.O[2]))
    encosta = tuple(1000 * (no_tubo_ - float(centro[2]) + float(s.O[2])) + i * corte[0] / 2 for i in (-1, 1))
    for nome, (fx, fy, fz), torcao, de_pe, livre in forcas:
        # em torno da vertical, a torção puxa uma coluna de chumbadores: a mesma tração em todos
        gira, na_solda = de_pe + abs(fy) * da_face, da_face + t / 1000
        # a coluna que puxa fica com T = giro / braço − N / 2; a linha que aperta, com C = giro / braço + N / 2, e C − T = N
        puxa, aperta = 2 * gira / braco, gira / braco + max(fx, 0.0) / 2
        saida += [(nome, y) for y in pt.topo_no_concreto((fx - puxa, fy, fz), furos, (ly, lx), chapa.espessura, 1000 * r.b, corte[0], 1000 * da_face, *solda, d, grupo.embutimento, bloco, fck, aco,
                                                         torcao=torcao + abs(fy * acima), momento=fx * acima - fz * da_face, tubo=encosta) if y.titulo != "Solda da chapa do topo"]
        saida.append((nome, Conferencia("Flexão da chapa do topo apertada no concreto", "5.4.2", aperta * aba / 1000, _lados(chapa)[1] * chapa.espessura ** 2 / 4 * aco.fy / GAMA_A1 / 1e6, "kN·m", passos=(
            Passo("C", aperta, "kN"), Passo("aba", aba, "mm"), Passo("altura", _lados(chapa)[1], "mm"), Passo("t", chapa.espessura, "mm")))))
        saida.append((nome, pt.solda_do_tubo("Solda da chapa do topo", math.hypot(fx, fy, fz), abs(fx * (s.nos[-1][1] - no_tubo_) - fz * na_solda) + de_pe + abs(fy) * na_solda,
                                                      torcao + abs(fy * (s.nos[-1][1] - no_tubo_)), corte, *solda)))
    return saida
