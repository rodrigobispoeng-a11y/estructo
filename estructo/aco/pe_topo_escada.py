"""AS.5c: a placa do pé e a ligação do topo da escada, com as forças do pórtico, e a torção que a força no corrimão causa no apoio (D-3639). Sem Qt.

Entradas em mm e kN, salvo nota. As forças são (ao longo da escada, de través, para cima), da longarina sobre o apoio."""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import ligacoes as lg
from estructo.aco.barras import Passo
from estructo.aco.ligacoes import Conferencia
from estructo.aco.ligacoes_escada import PARABOLT, cordao, placa_rigida
from estructo.aco.materiais import GAMA_A1, GAMA_A2, Aco, E, G

CHUMBADORES = {**PARABOLT, '3/4"': 20.0}
PSI0 = 0.7
SEM_BORDA = 1000.0                       # mm: o piso de concreto do pé, além da placa (D-3639)


def _do_grupo(antes: str, base: bp.Base, e: bp.EsforcoBase) -> list[Conferencia]:
    saida = [c for _g, _n, c in anc.verificar(base, e)] + [c for _n, c in anc.disposicoes(base) if not c.ok]
    return [Conferencia(f"{antes}: {c.titulo[0].lower()}{c.titulo[1:]}", c.item, c.sd, c.rd, c.unidade, c.maximo, c.passos) for c in saida]


def _base(furos, lados, t, bloco, fck, argamassa, d, embutimento) -> tuple[bp.Base, dict]:
    cat = anc.PARABOLTS[d]
    a = anc.Ancoragem(anc.PARABOLT, d, anc.ACOS[anc.PARABOLT][0], min(cat.hef, embutimento), nrk_p=cat.nrk_p[1], fendilhamento=False)
    nomes = {f"C{k}": q for k, q in enumerate(furos, 1)}
    chumbadores = [bp.Chumbador(k, np.array([*q, 0.0]) / 1000, ("PL",), d, a.hef, a) for k, q in nomes.items()]
    return bp.Base("PL", *lados, t, *bloco, fck, argamassa, bp.ARRUELAS, chumbadores, ancoragem=a), nomes


# ------------------------------------------------------------------------------------------------ pé e topo
def placa_do_pe(f, furos, lados: tuple[float, float], t: float, corte: tuple[float, float], alma: float, perna: float, fw: float, d: float, embutimento: float,
                graute: float, fck: float, aco: Aco) -> list[Conferencia]:
    """`furos`: (ao longo, de través) do centro da placa; `lados` da placa; `corte`: (comprimento, largura) da longarina cortada na horizontal e
    `alma`, a espessura dela. A articulação do pórtico fica no centro da placa."""
    fx, fy, fz = (float(x) for x in f)
    baixo, puxa, v = max(-fz, 0.0), max(fz, 0.0), math.hypot(fx, fy)
    base, nomes = _base(furos, lados, t, (lados[0] + 2 * SEM_BORDA, lados[1] + 2 * SEM_BORDA, 2.0 * anc.PARABOLTS[d].hef), fck, graute, d, embutimento)
    n = len(furos)
    e = bp.EsforcoBase(baixo, (0.0, 0.0), 0.0, 0.0, np.zeros(0), {k: (puxa / n, v / n) for k in nomes}, v, {k: (fx / n, fy / n) for k in nomes})
    linha = 2 * corte[1] + corte[0]                                              # as duas mesas e a alma, um filete só em cada
    saida = [*_do_grupo("Chumbadores do pé", base, e),
             cordao("Solda do pé", 1000 * math.hypot(v, fz) / linha, perna, fw, Passo("F", math.hypot(v, fz), "kN"), Passo("comprimento", linha, "mm"))]
    if baixo > 0.0:
        c = bp.pressao(base, e)
        saida.append(Conferencia("Pressão no concreto do pé", c.item, c.sd, c.rd, c.unidade, passos=c.passos))
        # o maior balanço da placa: ao longo, de través ou entre as mesas, a partir da alma
        m = max((lados[0] - corte[0]) / 2, (lados[1] - corte[1]) / 2, corte[1] - alma)
        saida.append(Conferencia("Flexão da placa do pé", "5.4.2", c.sd * m * m / 2 / 1e3, t * t / 4 * aco.fy / GAMA_A1 / 1e3, "kN·m/m", passos=(
            Passo("σ", c.sd, "MPa"), Passo("balanço", m, "mm"), Passo("t", t, "mm"))))
    if puxa > 0.0:
        b = min(abs(x) - corte[0] / 2 for x, _y in furos)
        saida.append(placa_rigida("Flexão da placa do pé", t, b, min(3.5 * b, lados[1] / 2), d, puxa / n, aco.fu))
    return saida


def topo_no_aco(f, zs: list[float], alto: float, borda: float, da_alma: float, do_eixo: float, t: float, diametro: str, perna: float, fw: float,
                alma: tuple[float, float], viga: tuple[float, float], aco: Aco) -> list[Conferencia]:
    """A chapa soldada na alma da viga e parafusada na da longarina. `zs`: altura dos furos na chapa de altura `alto`; `borda`: do furo à ponta da
    chapa; `da_alma` e `do_eixo`: do furo à solda e ao eixo da viga, onde o pórtico tem a articulação; `alma`: (espessura, fu) da longarina;
    `viga`: (espessura, fy) da alma da viga. Os parafusos levam o momento até o eixo da viga e a chapa, o deles até a solda: a favor da segurança,
    cada peça trabalha com a articulação do lado oposto a ela. A força de través flete a chapa no lado fraco."""
    from estructo.aco.fabricacao import PARAFUSOS
    d, furo, _porca = PARAFUSOS[diametro]
    h, lado, v = (abs(float(x)) for x in f)
    n, meio, classe = len(zs), sum(zs) / len(zs), lg.classe("ASTM A325")
    ip, longe = sum((z - meio) ** 2 for z in zs), max(abs(z - meio) for z in zs)
    m = v * do_eixo
    fv = math.hypot(v / n, h / n + m * longe / ip)
    lf = min(borda, min(zs), alto - max(zs)) - furo / 2
    passos = (Passo("V", v, "kN"), Passo("H", h, "kN"), Passo("braço", do_eixo, "mm"), Passo("parafusos", n))
    c = lg.combinados(lado / n, fv, d, classe)
    saida = [Conferencia("Parafusos do topo", c.item, c.sd, c.rd, "", passos=(*passos, *c.passos))]
    for nome, esp, fu, livre in (("Pressão no furo da chapa do topo", t, aco.fu, lf), ("Pressão no furo da longarina no topo", *alma, borda - furo / 2)):
        c = lg.contato(fv, livre, d, esp, fu)
        saida.append(Conferencia(nome, c.item, c.sd, c.rd, passos=c.passos))
    liquida = t * (alto - n * (furo + 2.0))
    vrd = min(0.6 * aco.fy * t * alto / GAMA_A1, 0.6 * aco.fu * liquida / GAMA_A2) / 1e3
    mc, fraco = v * da_alma / 1e3, lado * da_alma / 1e3
    saida.append(Conferencia("Cortante na chapa do topo", "6.5.5", v, vrd, passos=(Passo("t", t, "mm"), Passo("altura", alto, "mm"), Passo("An", liquida, "mm²"))))
    saida.append(Conferencia("Flexão da chapa do topo", "5.5.1.2", mc / (t * alto * alto / 6 * aco.fy / GAMA_A1 / 1e6) + h / (min(
        aco.fy * t * alto / GAMA_A1, aco.fu * liquida / GAMA_A2) / 1e3) + fraco / (t * t * alto / 6 * aco.fy / GAMA_A1 / 1e6), 1.0, "", passos=(
            Passo("M", mc, "kN·m"), Passo("M no lado fraco", fraco, "kN·m"), Passo("N", h, "kN"), Passo("braço", da_alma, "mm"))))
    abaixo = alto - min(zs)                                                      # a linha dos furos rasga até a borda de cima ou a de baixo: simétrica
    c = lg.rasgamento_em_bloco(v, abaixo * t, (abaixo - (n - 0.5) * (furo + 2.0)) * t, (borda - (furo + 2.0) / 2) * t, aco.fy, aco.fu)
    saida.append(Conferencia("Rasgamento da chapa do topo", c.item, c.sd, c.rd, passos=c.passos))
    # no lado fraco, um filete puxa e o outro aperta, com a espessura da chapa de braço
    q = math.hypot(1000 * v / (2 * alto), 1000 * h / (2 * alto) + 3e6 * mc / alto ** 2 + 1e6 * fraco / (alto * t), 1000 * lado / (2 * alto))
    saida.append(cordao("Solda da chapa do topo", q, perna, fw, Passo("V", v, "kN"), Passo("H", h, "kN"), Passo("M", mc, "kN·m"), Passo("comprimento", 2 * alto, "mm")))
    # a força que puxa a alma da viga: uma faixa de mesa a mesa, espalhada a 45°, tão larga quanto o vão dela: H·d/4 ≤ d·tw²/4·fy/γa1
    saida.append(Conferencia("Flexão da alma da viga do topo", "5.4.2", h, viga[0] ** 2 * viga[1] / GAMA_A1 / 1e3, passos=(Passo("tw", viga[0], "mm"), Passo("fy", viga[1], "MPa"))))
    return saida


def topo_no_concreto(f, furos, lados: tuple[float, float], t: float, larg: float, comprimento: float, do_eixo: float, perna: float, fw: float, d: float,
                     embutimento: float, bloco: tuple[float, float, float], fck: float, aco: Aco) -> list[Conferencia]:
    """A chapa chumbada na face da viga. `furos`: (altura, de través) do centro da chapa; `larg`: a da longarina; `comprimento` da solda; `do_eixo`:
    da face da viga ao eixo dela, onde o pórtico tem a articulação: o momento até lá puxa a fila de cima ou a de baixo."""
    fx, fy, fz = (float(x) for x in f)
    base, nomes = _base(furos, lados, t, bloco, fck, 0.0, d, embutimento)
    n, z, saida = len(furos), max(q[0] for q in furos) - min(q[0] for q in furos), []
    m = abs(fz) * do_eixo / 1e3
    v = math.hypot(fy, fz)
    for lado in (1.0, -1.0):
        fila = {k for k, q in nomes.items() if q[0] * lado > 0}
        ns = {k: max(0.0, max(-fx, 0.0) / n + (1000 * m / z / len(fila) if k in fila else 0.0)) for k in nomes}
        e = bp.EsforcoBase(1000 * m / z, (0.0, 0.0), 0.0, 0.0, np.zeros(0), {k: (ns[k], v / n) for k in nomes}, v, {k: (fz / n, fy / n) for k in nomes})
        saida += _do_grupo("Chumbadores do topo", base, e)
    ft = max(ns.values())
    b = min(abs(q[1]) for q in furos) - larg / 2
    saida.append(placa_rigida("Flexão da chapa do topo", t, b, min(1.75 * b, lados[0] / 2 - z / 2) + min(1.75 * b, z / 2), d, ft, aco.fu))
    q = 1000 * math.hypot(v, fx) / comprimento + 6e6 * m / comprimento ** 2
    return [*saida, cordao("Solda da chapa do topo", q, perna, fw, Passo("F", math.hypot(v, fx), "kN"), Passo("M", m, "kN·m"), Passo("comprimento", comprimento, "mm"))]


# ------------------------------------------------------------------------------------------------ torção
def alma_sob_a_mesa(m: float, largura: float, entre: float, apoio, aco: Aco) -> Conferencia:
    """O momento do montante passa da mesa para a alma: por flexão da alma, na `largura` em que chega e no que a mesa, torcida, leva para cada lado
    (no máximo o vão `entre` montantes). Mesa: torção plástica do retângulo, 0,6·fy·tf²·(b − tf/3)/2; alma: t²·fu/4 por mm, como em 6.3.5.3."""
    tw, tf, b = 1000 * apoio.tw, 1000 * apoio.tf, 1000 * apoio.b
    da_mesa = 0.6 * aco.fy * tf * tf * (b - tf / 3) / 2 / GAMA_A1 / 1e6
    da_alma = tw * tw * aco.fu / 4 / GAMA_A1 / 1e6                               # kN·m por mm
    rd = min(2 * da_mesa + da_alma * largura, da_alma * entre)
    return Conferencia("Flexão da alma do apoio", "6.3.5.3", m, rd, "kN·m", passos=(
        Passo("Torção de cada lado da mesa", da_mesa, "kN·m"), Passo("alma por metro", 1000 * da_alma, "kN·m/m"), Passo("largura", largura, "mm"), Passo("tw", tw, "mm")))


def torcao_no_i(q: float, braco: float, vao: float, s, aco: Aco, flexao: float, cortante: float) -> list[Conferencia]:
    """5.5.2.3, pela teoria da elasticidade: a viga I de `vao` m entre seções que não giram, livre para empenar, com a força horizontal `q` (kN/m) a
    `braco` m do eixo. `flexao`: o aproveitamento da viga à flexão no plano da alma; `cortante`: a força nele, kN."""
    t = q * braco                                                                # kN·m/m
    a = math.sqrt(E * s.cw / (G * s.j))
    bim = t * a * a * (1 - 1 / math.cosh(vao / 2 / a))                           # kN·m², no meio do vão
    sv = t * (vao / 2 - a * math.tanh(vao / 2 / a))                              # kN·m, na ponta
    empena = bim * s.b * (s.h - s.tf) / 4 / s.cw / 1000                          # MPa
    lateral = q * vao ** 2 / 8 / s.wy / 1000
    tensao = aco.fy / GAMA_A1
    passos = (Passo("força", q, "kN/m"), Passo("braço", braco, "m"), Passo("vão", vao, "m"), Passo("a", a, "m"), Passo("bimomento", bim, "kN·m²"),
              Passo("σ do empenamento", empena, "MPa"), Passo("σ da flexão lateral", lateral, "MPa"), Passo("flexão no plano da alma", flexao))
    tau = max(sv * s.tf / s.j / 1000, sv * s.tw / s.j / 1000 + cortante / (s.h * s.tw) / 1000)
    return [Conferencia("Torção na viga de apoio", "5.5.2.3", flexao + (empena + lateral) / tensao, 1.0, "", passos=passos),
            Conferencia("Cortante com torção na viga de apoio", "5.5.2.3", tau, 0.6 * tensao, "MPa", passos=(
                Passo("T de Saint-Venant", sv, "kN·m"), Passo("V", cortante, "kN")))]


def degrau_segura(m: float, resto: float, perto: float, longe: float, da_ponta: float, comprimento: float, t: float, da_alma: float, d: float, vao_da_alma: float, tw: float,
                  fu_da_alma: float, aco: Aco) -> list[Conferencia]:
    """O momento `m` (kN·m) que o degrau parafusado devolve à longarina: os dois parafusos fazem binário com a borda mais próxima da chapa lateral, a
    `perto` mm. `longe` e `da_ponta`: do parafuso ao piso e à chapa da frente ou de trás, os dois lados em que a chapa lateral engasta; `resto`: o cortante de cada parafuso; `da_alma`: do parafuso mais alto ou mais baixo à
    mesa da longarina, na alma de `vao_da_alma`."""
    ft, classe = 1000 * m / perto / 2, lg.classe("ASTM A325")
    a = lg.combinados(ft, resto, d, classe)
    return [Conferencia("Parafuso do degrau com o guarda-corpo", a.item, a.sd, a.rd, "", passos=(Passo("M", m, "kN·m"), Passo("z", perto, "mm"), *a.passos)),
            _dois_lados(t, longe, da_ponta, perto, comprimento, d, ft, aco),
            alma_no_degrau(m, max(da_alma, vao_da_alma - da_alma) / vao_da_alma, comprimento, tw, fu_da_alma)]


def _dois_lados(t: float, longe: float, da_ponta: float, perto: float, comprimento: float, d: float, ft: float, aco: Aco) -> Conferencia:
    """A chapa lateral presa em dois lados perpendiculares: pelo método das faixas, a força se reparte entre as duas direções, cada uma com a
    resistência de 6.3.5.3 na largura dela."""
    ao_piso = placa_rigida("", t, longe, min(1.75 * longe, da_ponta) + min(1.75 * longe, comprimento / 2 - da_ponta), d, ft, aco.fu)
    a_ponta = placa_rigida("", t, da_ponta, min(1.75 * da_ponta, longe) + min(1.75 * da_ponta, perto), d, ft, aco.fu)
    return Conferencia("Flexão da chapa lateral do degrau", "6.3.5.3", ft, ao_piso.rd + a_ponta.rd, passos=(
        Passo("t", t, "mm"), Passo("ao piso", longe, "mm"), Passo("Rd nessa direção", ao_piso.rd, "kN"), Passo("à frente", da_ponta, "mm"),
        Passo("Rd nessa direção", a_ponta.rd, "kN")))


def longarina_com_corrimao(mx: float, m_variavel: float, dm: float, bimomento: float, n: float, s, aco: Aco) -> Conferencia:
    """5.5.2.3, pela teoria da elasticidade, na longarina que os degraus seguram contra o giro. `mx`: do pórtico, com `m_variavel` da sobrecarga; `dm`: do
    binário vertical com que os degraus seguram a força no corrimão; `bimomento` (kN·m²), do montante no meio de dois degraus; `n`: o axial da
    flexão do conjunto de lado. A sobrecarga ou a força no corrimão, a que não for a principal, entra com ψ0 = 0,7 (NBR 8681)."""
    empena = bimomento / (s.h - s.tf) / (s.tf * s.b ** 2 / 6) / 1000             # cada mesa fletida de lado
    axial, wx, tensao = n / s.area / 1000, s.wx * 1000, aco.fy / GAMA_A1
    casos = [(mx + PSI0 * dm) / wx + PSI0 * (empena + axial), (mx - (1 - PSI0) * m_variavel + dm) / wx + empena + axial]
    return Conferencia("Longarina com a força no corrimão", "5.5.2.3", max(casos), tensao, "MPa", passos=(
        Passo("Mx do pórtico", mx, "kN·m"), Passo("Mx da sobrecarga", m_variavel, "kN·m"), Passo("Mx do corrimão", dm, "kN·m"), Passo("ψ0", PSI0),
        Passo("σ do empenamento", empena, "MPa"), Passo("σ do axial", axial, "MPa")))


def alma_no_degrau(m: float, parte: float, comprimento: float, tw: float, fu: float) -> Conferencia:
    """A alma da longarina, uma faixa apoiada nas mesas com o momento aplicado no meio dela: a maior `parte` dele fica de um lado."""
    return Conferencia("Flexão da alma da longarina no degrau", "6.3.5.3", m * parte, tw * tw * comprimento * fu / 4 / GAMA_A1 / 1e6, "kN·m", passos=(
        Passo("M", m, "kN·m"), Passo("parte de um lado", parte), Passo("comprimento", comprimento, "mm"), Passo("tw", tw, "mm")))
