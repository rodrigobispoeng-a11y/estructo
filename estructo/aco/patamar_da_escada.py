"""AS.11: o patamar da escada em L ou em U (D-4341): piso, soldas das travessas e das vigas dos lados, tampa e placa do pé dos pilaretes, com as forças
do pórtico. As vigas, as travessas e os pilaretes em si são barras dele, com a verificação das outras. Sem Qt.

Medidas em mm e forças em kN e kN·m, salvo nota."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.aco import base_pilar as bp
from estructo.aco import forcas_localizadas as fl
from estructo.aco import ligacoes_escada as le
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.barras import Passo
from estructo.aco.escadas import CONCENTRADA
from estructo.aco.ligacoes import Conferencia
from estructo.aco.materiais import E, GAMA_A1, Aco
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.pisos import QUADRADO, largura_que_ajuda
from estructo.aco.secoes import secao
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import macros_escada_giro as eg
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.macros_escada import peso

PATAMAR = "Patamar de escada"


def momento_na_chapa(vao: float, lado: float = QUADRADO, poisson: float = 0.3) -> float:
    """O momento por metro de largura, dividido pela força, embaixo de um quadrado de `lado` m no meio de uma chapa longa apoiada nas duas travessas, a `vao` m: ela espalha a força
    nos dois sentidos. Solução de Lévy em série, regime elástico (Timoshenko e Woinowsky-Krieger, Theory of Plates and Shells, cap. 5)."""
    soma, c = 0.0, lado / 2
    for m in range(1, 400, 2):
        alfa = m * math.pi / vao
        q = 4 / (m * math.pi) * math.sin(m * math.pi / 2) * math.sin(alfa * c) / lado ** 2
        some = math.exp(-alfa * c)
        soma += q / alfa ** 2 * math.sin(m * math.pi / 2) * (1 - (1 + alfa * c / 2) * some + poisson * alfa * c / 2 * some)
    return soma


def do_piso_com_concentrada(vao: float, w: float, fixa: float, por_kn: float, aco: Aco, gamas: dict) -> Verificacao:
    """D-4446: a força concentrada do degrau no meio do vão, sem a variável distribuída. `fixa`, de cálculo, kN/m²; `por_kn`: momento por metro de largura e por kN."""
    pd = gamas["gama_variavel"] * CONCENTRADA
    md, rd = fixa * vao ** 2 / 8 + pd * por_kn, w * aco.fy * 1000 / GAMA_A1
    return Verificacao("Flexão do piso", md, rd, "kN·m/m", md / rd, "Concentrada de 2,5 kN", "", vao / 2, "5.4.2", (
        Passo("vão", vao, "m"), Passo("Q", pd, "kN"), Passo("M por metro e por kN", por_kn, "m/m"), Passo("W", w * 1e6, "cm³/m"), Passo("fy", aco.fy, "MPa")))


def do_piso(vao: float, vaos: int, w: float, i: float, fixa: float, variavel: float, aco: Aco, gamas: dict) -> list[Verificacao]:
    """`vao` entre as travessas (m); `w` (m³/m) e `i` (m⁴/m) por metro de largura; `fixa` já majorada e em serviço: (cálculo, característica), kN/m². O
    momento é o do vão biapoiado; a flecha, a do vão da ponta de três contínuos, qℓ⁴/145, ou a do biapoiado quando há um só."""
    qd, q = fixa[0] + gamas["gama_variavel"] * variavel, fixa[1] + variavel
    md, rd = qd * vao ** 2 / 8, w * aco.fy * 1000 / GAMA_A1
    flecha = 1000 * q * vao ** 4 / (E * 1000 * i) * (1 / 145 if vaos > 1 else 5 / 384)
    limite = 1000 * vao / gamas["flecha_viga"]
    return [Verificacao("Flexão do piso", md, rd, "kN·m/m", md / rd, "Distribuída", "", vao / 2, "5.4.2", (
                Passo("vão", vao, "m"), Passo("q", qd, "kN/m²"), Passo("W", w * 1e6, "cm³/m"), Passo("fy", aco.fy, "MPa"))),
            Verificacao("Flecha do piso", flecha, limite, "mm", flecha / limite, "Distribuída", "", vao / 2, "Tabela B.1", (
                Passo("q", q, "kN/m²"), Passo("I", i * 1e8, "cm⁴/m")))]


def tracao_no_chumbador(n: float, mx: float, my: float, a: float, aperta: float) -> float:
    """kN no chumbador mais puxado dos quatro, a `a` do centro em cada direção, com a placa apertada na parede do lado comprimido, a `aperta` do
    centro. Em cada direção, 2·T·(a + aperta) = M; as duas se somam, e a compressão `n` alivia uma vez só."""
    return max(0.0, (1000 * (abs(mx) + abs(my)) - n * aperta) / (2 * (a + aperta)))


def placa_do_pilarete(n: float, mx: float, my: float, vx: float, vy: float, s, lado: float, a: float, t: float, graute: float, chumbador: str, embutimento: float,
                      fck: float, perna: float, fw: float, aco: Aco) -> list[Conferencia]:
    """A base engastada do tubo quadrado `s`: `n` para baixo (negativo: puxa). Placa quadrada de `lado`, com quatro chumbadores a `a` do centro."""
    from estructo.aco import ancoragem as anc
    from estructo.aco.pe_topo_escada import CHUMBADORES, SEM_BORDA, _base, _do_grupo
    d, h, tw = CHUMBADORES[chumbador], 1000 * s.h, 1000 * s.tw
    aperta, v = (h - tw) / 2, math.hypot(vx, vy)
    furos = [(i * a, j * a) for i in (-1, 1) for j in (-1, 1)]
    base, nomes = _base(furos, (lado, lado), t, (lado + 2 * SEM_BORDA, lado + 2 * SEM_BORDA, 2.0 * anc.PARABOLTS[d].hef), fck, graute, d, embutimento)
    puxa = max(-n, 0.0) / 4
    T = tracao_no_chumbador(max(n, 0.0), mx, my, a, aperta) + puxa
    e = bp.EsforcoBase(max(n, 0.0) + 2 * T, (0.0, 0.0), 0.0, 0.0, np.zeros(0),
                       {k: (T if y > 0.0 else puxa, v / 4) for k, (_x, y) in nomes.items()}, v, {k: (vx / 4, vy / 4) for k in nomes})
    saida = _do_grupo("Chumbadores do pé", base, e)
    C = max(n, 0.0) + 2 * T
    sigma = bp.pressao_resistente(fck, 1.0)
    c = min(t * math.sqrt(aco.fy / GAMA_A1 / (3 * sigma)), lado / 2 - h / 2)                       # EN 1993-1-8:2005, 6.2.5(4)
    area = (2 * c + tw) * h                                                                        # embaixo de uma parede só
    saida.append(Conferencia("Pressão no concreto do pé", "6.6.5", 1000 * C / area, sigma, "MPa", passos=(
        Passo("C", C, "kN"), Passo("balanço", c, "mm"), Passo("área", area, "mm²"))))
    if T > 0.0:
        b = math.sqrt(2) * (a - h / 2)                                                             # do canto do tubo ao chumbador
        saida.append(le.placa_rigida("Flexão da placa do pé", t, b, min(3.5 * b, 2 * math.sqrt(2) * (lado / 2 - a)), d, T, aco.fu))
    return [*saida, em_volta("Solda do pilarete na placa", n, mx, my, v, h, perna, fw)]


def em_volta(titulo: str, n: float, mx: float, my: float, v: float, h: float, perna: float, fw: float) -> Conferencia:
    """O filete em volta do tubo quadrado de lado `h`: comprimento 4h, módulo 4h²/3 em cada direção; o cortante vai nos dois lados paralelos a ele."""
    q = 1000 * abs(n) / (4 * h) + 1e6 * (abs(mx) + abs(my)) / (4 * h * h / 3)
    return le.cordao(titulo, math.hypot(q, 1000 * v / (2 * h)), perna, fw, Passo("N", n, "kN"), Passo("M", abs(mx) + abs(my), "kN·m"), Passo("V", v, "kN"),
                     Passo("comprimento", 4 * h, "mm"))


def da_tampa(n: float, md: float, mw: float, v: float, de: float, ate: float, b: float, perna: float, fw: float) -> Conferencia:
    """O filete em volta da tampa quadrada embaixo do canto do quadro, como um grupo elástico: a tampa vai de `de` a `ate` das duas bordas de fora e pega nas mesas de
    largura `b` das duas vigas (mm). `n` entra no eixo do pilarete, no meio dela; `md` e `mw`: os momentos em torno das duas vigas, no pior sentido."""
    linhas = [((de, de), (de, ate)), ((de, de), (ate, de)), ((ate, de), (ate, b)), ((de, ate), (b, ate)), ((b, b), (b, ate)), ((b, b), (ate, b))]
    p, q = (np.array([x[k] for x in linhas], float) for k in (0, 1))
    comp, meio = np.linalg.norm(q - p, axis=1), (p + q) / 2
    g = comp @ meio / comp.sum()
    r, s = meio - g, q - p
    ixx, iyy = (float(comp @ (r[:, k] ** 2 + s[:, k] ** 2 / 12)) for k in (0, 1))                  # Σ∫x² e Σ∫y²
    ixy = float(comp @ (r[:, 0] * r[:, 1] + s[:, 0] * s[:, 1] / 12))
    pontos, e, pior = np.vstack([p, q]) - g, (de + ate) / 2 - g, 0.0
    for i in (-1, 1):
        for j in (-1, 1):
            m = np.array([1000 * n * e[0] + i * 1e6 * mw, 1000 * n * e[1] + j * 1e6 * md])
            pior = max(pior, float(np.abs(1000 * n / comp.sum() + pontos @ np.linalg.solve([[ixx, ixy], [ixy, iyy]], m)).max()))
    return le.cordao("Solda da tampa nas vigas", math.hypot(pior, 1000 * v / comp.sum()), perna, fw, Passo("N", n, "kN"), Passo("M", abs(md), "kN·m"),
                     Passo("M da outra viga", abs(mw), "kN·m"), Passo("V", v, "kN"), Passo("comprimento", float(comp.sum()), "mm"))


def da_viga_do_lado(v: float, m: float, comprimento: float, perna: float, fw: float) -> Conferencia:
    """Os dois filetes que passam à tampa a força `v` e o momento `m` da ponta da viga do lado, no `comprimento` (mm) da tampa embaixo dela; a solda da alma, que só leva a
    resultante das forças, fica de fora do momento, a favor da segurança."""
    q = 1000 * abs(v) / (2 * comprimento) + 1e6 * abs(m) / (comprimento ** 2 / 3)
    return le.cordao("Solda da viga do lado na tampa", q, perna, fw, Passo("V", abs(v), "kN"), Passo("M", abs(m), "kN·m"), Passo("comprimento", 2 * comprimento, "mm"))


def da_travessa(f, m, s, perna: float, fw: float) -> Conferencia:
    """O filete em volta da ponta da travessa `s`: `f` = (axial, vertical, de lado), kN; `m` = (torção, o que flete na vertical, o que flete de lado), kN·m. O cortante
    vertical só na alma, o de lado e a torção só nas mesas; as parcelas de cada direção somam-se no canto, a favor da segurança."""
    h, b, hw = 1000 * s.h, 1000 * s.b, 1000 * (s.h - 2 * s.tf)
    n, vz, vy = (1000 * abs(float(x)) for x in f)
    t, mz, my = (1e6 * abs(float(x)) for x in m)
    normal = n / (2 * b + 2 * hw) + mz / (b * h + hw ** 2 / 3 * hw / h) + my / (b * b / 3)
    return le.cordao("Solda das travessas", math.sqrt(normal ** 2 + (vy / (2 * b) + t / (b * h)) ** 2 + (vz / (2 * hw)) ** 2), perna, fw, Passo("N", n / 1000, "kN"),
                     Passo("V", vz / 1000, "kN"), Passo("M", mz / 1e6, "kN·m"), Passo("M de lado", my / 1e6, "kN·m"), Passo("T", t / 1e6, "kN·m"))


def alma_da_viga(n: float, m: float, s, viga, aco: Aco) -> Conferencia:
    """A alma da viga do patamar empurrada para fora do plano dela pela mesa da travessa `s`: metade da axial `n` e o binário de `m`. Charneiras em leque em volta de uma
    força no meio de uma chapa, 4π·mpl, sem contar o tamanho da mesa, a favor da segurança."""
    f = abs(n) / 2 + 1000 * abs(m) / (1000 * (s.h - s.tf))
    t = 1000 * viga.tw
    return Conferencia("Alma da viga na travessa", "5.4.2", f, math.pi * t ** 2 * aco.fy / GAMA_A1 / 1000, "kN", passos=(
        Passo("M", abs(m), "kN·m"), Passo("tw", t, "mm"), Passo("fy", aco.fy, "MPa")))


def no_canto(n: float, m: float, tubo, viga, ponta: float, da_viga: Aco, do_tubo: Aco, tampa: float, perna: float, fw: float) -> list[Conferencia]:
    """O pilarete embaixo da alma de uma das vigas do canto: `n` (kN, para cima na viga) e o binário de `m` (kN·m, o que flete a viga) chegam por duas paredes
    do tubo. A de fora fica embaixo da alma da outra viga, no comprimento todo; a de dentro cruza a alma desta, a `ponta` m da extremidade dela, e é a que se confere.
    `tampa`: mm."""
    h, tw = 1000 * tubo.h, 1000 * tubo.tw
    par = 1000 * abs(m) / (h - tw)
    aperta, puxa = max(0.0, n / 2 + par), max(0.0, par - n / 2)
    saida, ln = [], (tw + 2 * tampa) / 1000
    if aperta > 0.0:
        pior = min((x(viga, da_viga, ln, ponta) for x in (fl.escoamento_da_alma, fl.enrugamento_da_alma)), key=lambda x: x.rd)
        saida.append(Conferencia("Alma da viga sobre o pilarete", pior.item, aperta, pior.rd, "kN", passos=(Passo("ℓn", 1000 * ln, "mm"), Passo("M", abs(m), "kN·m"))))
    if puxa > 0.0:
        pior = fl.na_tracao(viga, da_viga, ln, ponta)
        saida.append(Conferencia("Viga puxada pelo pilarete", pior.item, puxa, pior.rd, "kN", passos=(Passo("ℓn", 1000 * ln, "mm"), Passo("M", abs(m), "kN·m"))))
    f, largura = max(aperta, puxa), min(h, 1000 * viga.tw + 2 * (1000 * viga.tf + tampa))         # a 45° na mesa e na tampa
    saida.append(Conferencia("Parede do pilarete embaixo da alma", "5.2.2", f, largura * tw * do_tubo.fy / GAMA_A1 / 1000, "kN", passos=(
        Passo("largura", largura, "mm"), Passo("parede", tw, "mm"), Passo("fy", do_tubo.fy, "MPa"))))
    return [*saida, le.cordao("Solda do pilarete embaixo da alma", 1000 * f / largura, perna, fw, Passo("F", f, "kN"), Passo("largura", largura, "mm"))]


def verificar(edificio, c, pecas: dict, barras: dict, aco_do_perfil, gamas: dict, faltas: dict, portico=None) -> list:
    """`PerfilVerificado` do piso, das soldas do quadro e dos pilaretes da macro `c`. `faltas` como em `aco.escadas`."""
    def falta(texto):
        faltas.setdefault(("Escada em L ou U", texto), []).append(c.nome)
    v = cj.conferir(cj.ESCADA_LU, c.parametros)
    try:
        g = eg.resolver(c, v, edificio)
    except cj.ConjuntoInvalido:
        falta("escada; aplique a macro de novo")
        return []
    return [x for virada in g.viradas for x in _do_patamar(edificio, c, v, virada, pecas, barras, aco_do_perfil, gamas, falta, portico)]


def _do_patamar(edificio, c, v: dict, g, pecas: dict, barras: dict, aco_do_perfil, gamas: dict, falta, portico) -> list:
    """O patamar da `Virada` `g`; as chaves das peças dele levam o prefixo dela."""
    from estructo.aco.escadas import _conferidas, _piores, _solda
    from estructo.aco.pe_topo_escada import CHUMBADORES
    from estructo.aco.verificacao_edificio import PerfilVerificado
    from estructo.modelo.macros_escada import _piso_do_patamar
    aco, saida = buscar_aco(v["aco"]), []

    def peca(chave):
        return pecas.get(c.criadas.get(g.prefixo + chave))

    def da_solda(chave):
        return _solda(edificio, pecas, c.criadas.get(g.prefixo + chave))

    def barra_de(chave):
        return barras.get(c.barras.get(g.prefixo + chave))
    travessas = sorted(k for k in c.barras if k.startswith(g.prefixo + "T"))
    travessas = [k.removeprefix(g.prefixo) for k in travessas]

    def pronta(ident, nome, perfil, aco_dela, casos):
        saida.append(PerfilVerificado(ident, f"{c.nome}-{g.prefixo}{nome}", PATAMAR, perfil, aco_dela, 0.0, (0.0, 0.0), 0.0, (), verificacoes=_piores(casos)))
    # --- o piso
    chapa = peca("PT")
    if chapa is None:
        falta("flexão do piso do patamar, que não está no modelo")
    else:
        n = 1 + len(travessas)
        vao = (g.yb - g.recuo(1) - g.ya - g.recuo(-1) - secao(v["viga"]).b) / n
        if chapa.grade:
            h, tb, passo, _ligacao = ps.medidas_da_grade(chapa.grade)
            w, i = tb * h ** 2 / 6 * 1000 / passo * 1e-9, tb * h ** 3 / 12 * 1000 / passo * 1e-12
            por_kn = vao / 4 / largura_que_ajuda({"piso": cj.DE_GRADE, "grade": chapa.grade})        # só as barras embaixo do quadrado (D-3664)
        else:
            t = _piso_do_patamar(v) / 1000
            w, i = t ** 2 / 6, t ** 3 / 12
            por_kn = momento_na_chapa(vao, min(QUADRADO, vao))
        proprio = peso([chapa]) / (g.comprimento * (g.yb - g.ya))
        fixa = (gamas["gama_peso_proprio"] * proprio + gamas["gama_permanente"] * v["permanente"], proprio + v["permanente"])
        pronta(chapa.id, "PT", chapa.descricao if chapa.grade else f"Chapa {chapa.descricao}", aco.nome,
               [*do_piso(vao, n, w, i, fixa, v["variavel"], aco, gamas), do_piso_com_concentrada(vao, w, fixa[0], por_kn, aco, gamas)])
    if portico is None:
        return saida
    # --- as barras com a força concentrada (AS.11l); as combinações do pórtico estão nas verificações delas
    from estructo.aco.concentrada_no_patamar import NoQuadro
    grupos = {nome: [c.barras[g.prefixo + k] for k in chaves if g.prefixo + k in c.barras] for nome, chaves in (("travessas", travessas), ("vigas", eg.VIGAS), ("pilaretes", sorted(eg.CANTOS.values())))}
    portico = NoQuadro(portico, grupos["travessas"] + grupos["vigas"], grupos["pilaretes"])
    if not portico:
        falta("resistência das travessas, das vigas e dos pilaretes do patamar com a força concentrada de 2,5 kN: eles ou a carga variável não estão no pórtico")
    for nome, ids in grupos.items() if portico else ():
        pior, casos, motivo = portico.das_barras(ids)
        if motivo:
            falta(f"resistência com a força concentrada de 2,5 kN no patamar ({nome}): {motivo}")
        if pior is not None:
            pronta(pior.elemento_id, nome, pior.perfil, pior.aco, casos)
    # --- as soldas do quadro
    casos, d, w = [], g.primeiro.d, g.primeiro.w
    for chave in ("VE", "VD", *travessas):
        barra = barra_de(chave)
        for fim in (False, True):
            solda = da_solda("SV2" if fim != (chave == "VD") else "SV1")
            forcas = portico.na_ponta(barra.id, fim) if barra is not None else None
            if solda is None or forcas is None:
                falta("solda das travessas do patamar; uma peça não está no modelo ou no pórtico")
                break
            s = secao(barra.perfil)
            presa = {"VE": 1, "VD": -1}.get(chave) in g.presos                    # sem pilarete, a solda leva também os momentos do canto
            if chave[0] == "T" or presa:
                dona = barra_de("V2" if fim else "V1")
                for nome, f in _piores_combinacoes(*forcas):
                    q, m = f[:3], f[3:]
                    casos += _conferidas([da_travessa((q @ d, q[2], q @ w), (m @ d, m @ w, m[2]), s, *solda)], nome)
                    if dona is not None and not presa:                            # a viga do lado tem a altura da outra: as mesas ficam em frente uma da outra
                        casos += _conferidas([alma_da_viga(float(q @ d), float(m @ w), s, secao(dona.perfil), aco_do_perfil(dona.perfil))], nome)
                continue
            linha = 2000 * (s.h - 2 * s.tf)                                       # os dois lados da alma; no tubo há outra, a favor da segurança
            total = np.linalg.norm(forcas[1][:, :3], axis=1)
            k = int(total.argmax())
            casos += _conferidas([le.cordao("Solda das vigas dos lados", 1000 * float(total[k]) / linha, *solda, Passo("F", float(total[k]), "kN"),
                                            Passo("comprimento", linha, "mm"))], forcas[0][k])
    if casos:
        dona = barra_de("V1")
        pronta(dona.id if dona is not None else c.id, "quadro", v["viga"], aco.nome, casos)
    # --- os pilaretes
    lado, a = eg.pe_do_pilarete(v)
    pav = min(edificio.pavimentos, key=lambda q: abs(q.cota - float(g.primeiro.O[2]) - g.chao))
    for (do_lado, fim), chave in eg.CANTOS.items():
        k = int(chave[1])
        barra, viga, lateral = (barra_de(x) for x in (chave, "V1" if k < 3 else "V2", do_lado))
        if (lado_dele := 1 if do_lado == "VE" else -1) in g.presos:
            casos = _no_edificio(edificio, v, g, k, lado_dele, viga, peca, da_solda, aco_do_perfil, falta, portico)
            if casos:
                pronta(c.criadas[f"{g.prefixo}CE{k}"], f"CE{k}", v["viga"], aco.nome, casos)
            continue
        no_pe, no_topo = (portico.na_ponta(barra.id, fim) if barra is not None else None for fim in (False, True))
        if no_pe is None or no_topo is None or viga is None or lateral is None or (do_canto := portico.na_ponta(lateral.id, bool(fim))) is None:
            falta("ligação dos pilaretes do patamar; um deles não está no modelo ou no pórtico")
            continue
        s, casos = secao(barra.perfil), []
        # --- o alto: a tampa e a viga sobre ela
        na_tampa, na_viga, na_lateral = (da_solda(f"{x}{k}") for x in ("ST", "SA", "SL"))
        chapa = peca(f"TP{k}")
        if na_tampa is None or na_viga is None or na_lateral is None or chapa is None:
            falta("tampa dos pilaretes; a chapa ou uma solda não está no modelo: aplique a macro de novo")
        else:
            do_tubo, sv = aco_do_perfil(barra.perfil), secao(viga.perfil)
            ate, daqui = eg.recuo_do_pilarete(sv, s), (s.h - s.tw) / 2            # m, da borda ao eixo e dele à parede de dentro
            for nome, f in _piores_combinacoes(*no_topo):
                n, corte = float(f[2]), math.hypot(f[0], f[1])                    # para cima, da barra sobre as vigas
                casos += _conferidas([em_volta("Solda do pilarete na tampa", n, float(f[3:] @ d), float(f[3:] @ w), corte, 1000 * s.h, *na_tampa)], nome)
                md, mw = float(f[3:] @ d), float(f[3:] @ w)
                # a de trás e a da frente passam inteiras pelo canto; as dos lados começam nas costas delas
                for dela, m, ponta in ((viga, md, ate + daqui), (lateral, mw, ate + daqui - sv.b)):
                    casos += _conferidas(no_canto(n, m, s, secao(dela.perfil), ponta, aco_do_perfil(dela.perfil), do_tubo, chapa.espessura, *na_tampa), nome)
                casos += _conferidas([da_tampa(n, md, mw, corte, 1000 * (ate - s.h / 2) - eg.FILETE, 1000 * (ate + s.h / 2) + eg.FILETE, 1000 * sv.b,
                                               min(na_viga[0], na_lateral[0]), na_viga[1])], nome)
            for nome, f in _piores_combinacoes(*do_canto):
                casos += _conferidas([da_viga_do_lado(float(f[2]), float(f[3:] @ w), 1000 * (ate + s.h / 2 - sv.b) + eg.FILETE, *na_lateral)], nome)
        # --- o pé
        chapa, grupo, solda = peca(f"PB{k}"), peca(f"CB{k}"), da_solda(f"SB{k}")
        if v["pe"] == cj.SEM_CHAPA:
            falta("ligação do pé dos pilaretes, que está sem chapa")
        elif chapa is None or grupo is None or solda is None:
            falta("placa do pé dos pilaretes; a chapa, os chumbadores ou a solda não estão no modelo")
        elif CHUMBADORES[v["chumbador"]] is None:
            falta(f"placa do pé dos pilaretes; não há dado de catálogo para chumbadores de {v['chumbador']}")
        else:
            for nome, f in _piores_combinacoes(*no_pe):
                casos += _conferidas(placa_do_pilarete(-float(f[2]), float(f[3:] @ d), float(f[3:] @ w), float(f[:3] @ d), float(f[:3] @ w), s, lado, a, chapa.espessura,
                                                       grupo.graute, v["chumbador"], grupo.embutimento, edificio.fck_do_pavimento(pav), *solda, aco), nome)
        if casos:
            pronta(barra.id, f"P{k}", barra.perfil, aco_do_perfil(barra.perfil).nome, casos)
    return saida


NO_EDIFICIO = (("da longarina no topo", "da viga do patamar"), ("Flexão da alma da viga do topo", "Flexão da parede do apoio"), ("do topo", "do apoio no edifício"))


def _com_outro_nome(casos: list) -> list:
    """As contas do topo da longarina, com os nomes da ligação do patamar."""
    saida = []
    for x in casos:
        titulo = x.titulo
        for de, para in NO_EDIFICIO:
            titulo = titulo.replace(de, para)
        saida.append(replace(x, titulo=titulo))
    return saida


def _no_edificio(edificio, v: dict, g, k: int, lado: int, viga, peca, da_solda, aco_do_perfil, falta, portico) -> list:
    """D-4348: a ponta da V1 ou da V2 presa no edifício, articulada no pórtico: a chapa soldada no perfil ou a chapa de topo chumbada no concreto."""
    from estructo.aco import pe_topo_escada as pt
    from estructo.aco.escadas import _conferidas, _lados, _na_chapa
    preso = g.presos[lado][0 if k in (1, 2) else 1]
    q, aco, eixos = preso.q, buscar_aco(v["aco"]), np.array([lado * g.primeiro.w, g.primeiro.d, (0.0, 0.0, 1.0)])
    chapa, grupo, solda = peca(f"CE{k}"), peca(f"{'PE' if q.aco else 'CC'}{k}"), da_solda(f"SE{k}")
    fim = (lado > 0) == (k in (1, 2))                                              # a V1 vai da direita à esquerda, e a V2 volta
    forcas = portico.na_ponta(viga.id, fim) if viga is not None else None
    if chapa is None or grupo is None or solda is None or forcas is None:
        falta("ligação do patamar no edifício; uma peça não está no modelo ou no pórtico: aplique a macro de novo")
        return []
    s, (lx, ly), casos = secao(viga.perfil), _lados(chapa), []
    forcas = forcas[0], np.hstack([forcas[1][:, :3] @ eixos.T, forcas[1][:, 3:]])          # nos eixos da ligação, onde se procuram as piores
    if q.aco:
        furos = _na_chapa(chapa, grupo.lugares)
        do_furo = lx / 2 - furos[0][0]
        for nome, f in _piores_combinacoes(*forcas):
            casos += _conferidas(_com_outro_nome(pt.topo_no_aco(f[:3], [y + ly / 2 for _x, y in furos], ly, lx - do_furo, do_furo, do_furo + 1000 * abs(q.eixo - q.alma), chapa.espessura,
                                                grupo.diametro, *solda, (1000 * s.tw, aco_do_perfil(viga.perfil).fu), (preso.parede, aco_do_perfil(preso.perfil).fy), aco)), nome)
        return casos
    d = pt.CHUMBADORES[v["chumbador"]]
    if d is None:
        falta(f"ligação do patamar no edifício; não há dado de catálogo para chumbadores de {v['chumbador']}")
        return []
    # do meio dos chumbadores, que na viga de concreto descem do alto dela: a placa e o bloco valem pelo lado mais curto, a favor da segurança
    furos, centro = [(y, x) for x, y in _na_chapa(chapa, grupo.lugares)], np.mean(np.asarray(grupo.lugares, float), axis=0)
    meio = sum(y for y, _x in furos) / len(furos)
    furos, ly = [(y - meio, x) for y, x in furos], ly - 2 * abs(meio)
    fck, borda = _do_concreto(edificio, preso, centro)
    bloco = (2000 * float(min(q.topo - centro[2], centro[2] - q.fundo)), 2000 * borda, 1000 * preso.espessura)
    for nome, f in _piores_combinacoes(*forcas):
        casos += _conferidas(_com_outro_nome(pt.topo_no_concreto(f[:3], furos, (ly, lx), chapa.espessura, 1000 * s.b, 1000 * (s.h - 2 * s.tf), 1000 * (q.eixo - q.face), *solda, d,
                                                 grupo.embutimento, bloco, fck, aco)), nome)
    return casos


def _do_concreto(edificio, preso, centro) -> tuple[float, float]:
    """(fck, MPa; m, na horizontal, do meio da chapa à borda do concreto) da peça em que o patamar se prende."""
    from estructo.modelo.pre_moldado import fck_do_pilar
    pav, x = next(((y, x) for y in edificio.pavimentos for x in y.vigas if x.id == preso.q.id), (None, None))
    if x is not None:
        return edificio.fck_protendido(pav) if x.protensao != "Não" else edificio.fck_do_pavimento(pav), min(math.dist(centro[:2], p[:2]) for p in (x.pontos[0], x.pontos[-1]))
    pilar = next(x for x in edificio.pilares if x.id == preso.q.id)
    acima = [y for y in edificio.pavimentos if y.cota >= centro[2] - 1e-6]
    pav = min(acima or edificio.pavimentos, key=lambda y: abs(y.cota - centro[2]))
    return fck_do_pilar(edificio, pilar, pav), preso.borda


def _piores_combinacoes(nomes, f: np.ndarray):
    """As combinações com o maior e o menor de cada componente, a maior soma dos momentos e o maior cortante."""
    quais = {int(k) for k in (*f.argmax(axis=0), *f.argmin(axis=0), np.abs(f[:, 3:]).sum(axis=1).argmax(), np.linalg.norm(f[:, :2], axis=1).argmax())}
    return [(nomes[k], f[k]) for k in sorted(quais)]
