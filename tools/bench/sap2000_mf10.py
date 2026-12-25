"""MF.10: sólidos, segunda ordem, modos de vibração e pressão hidrostática da calculadora de elementos finitos contra o SAP2000.

    python tools/bench/sap2000_mf10.py [solidos placas agua p_delta modos elemento] [--modelo texto] [--pasta C:\\temp\\sap] [--saida mf10.json]

Roda no Windows com o SAP2000 24 e o `pythonnet`, sem mostrar a janela dele. A malha é a da calculadora, nó a nó, como em
`sap2000_comparar`; o que se confere em cada parte:

- solidos: hexaedros com modos incompatíveis, com as mesmas forças nodais; e o apoio elástico na face;
- placas: a placa espessa e o apoio elástico das áreas;
- agua: a pressão lançada pelo próprio SAP2000 (padrão de pontos γ·(nível − z), nas faces das áreas e dos sólidos), sem usar as nossas forças;
- p_delta: a combinação em caso estático não linear «P-Delta», partindo do zero;
- modos: a) com as nossas massas nos nós; b) com a massa que o SAP2000 tira das cargas. Frequências, participações e a forma
  de cada modo dele escrita nos nossos de mesma frequência (1 = igual);
- elemento: a flexibilidade e as tensões de UM hexaedro, em várias formas (grava `sap2000_hexaedro.npz` na pasta).

A `--saida` guarda todos os números, para a tabela do diário.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import sap2000_comparar as sc  # noqa: E402

from estructo.mef import analise as an  # noqa: E402
from estructo.mef import exemplos as ex  # noqa: E402
from estructo.mef import malha_solidos as ms  # noqa: E402
from estructo.mef import modal as md  # noqa: E402
from estructo.mef import modelo as mo  # noqa: E402

certo, vetor, nada = sc.certo, sc.vetor, sc.nada
PARTES = ("solidos", "placas", "agua", "p_delta", "modos", "elemento")
N_MODOS = 12
FIXO = (True, True, True)


# ------------------------------------------------------------------------------------------------ modelos

def _ret(x0, y0, x1, y1, z=0.0):
    return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]


def _solido(nome: str, h: float) -> mo.Modelo:
    m = mo.Modelo(nome, mo.ESPACIAL)
    m.casos = [mo.Caso("Peso próprio", mo.PERMANENTE, 1.0), mo.Caso("Carga")]
    m.malha.tamanho = h
    return m


def _uma(m: mo.Modelo) -> mo.Modelo:
    """Uma combinação só, com tudo."""
    m.combinacoes = [mo.Combinacao("Tudo", mo.ELU, {c.nome: 1.0 for c in m.casos})]
    return m


def balanco_solido() -> mo.Modelo:
    """Balanço curto em planta torta, com um vazio: hexaedros fora do retângulo."""
    m = _solido("Balanço em sólidos com vazio", 0.15)
    s = m.novo_solido([(0, 0, 0), (2.0, 0.2, 0), (2.2, 0.8, 0), (0, 1.0, 0)], 0.5, furos=[_ret(0.7, 0.35, 1.1, 0.65)])
    m.vinculos_face = [mo.VinculoFace(s.id, mo.LADO + 3, FIXO)]
    m.cargas_face = [mo.CargaFace("Carga", s.id, mo.LADO + 1, (30.0, 20.0, -200.0)), mo.CargaFace("Carga", s.id, mo.TOPO, (0, 0, -40.0))]
    return _uma(m)


def bloco_no_solo() -> mo.Modelo:
    m = _solido("Bloco sobre apoio elástico", 0.25)
    s = m.novo_solido(_ret(0, 0, 2, 1.5), 0.6)
    m.vinculos_face = [mo.VinculoFace(s.id, mo.BASE, (True, True, False), 20000.0)]
    m.cargas_face = [mo.CargaFace("Carga", s.id, mo.TOPO, (0, 0, -300.0))]
    m.cargas_ponto = [mo.CargaPonto("Carga", m.ponto_em((0, 0, 0.6)), (0, 0, -80.0, 0, 0, 0))]
    return _uma(m)


def radier() -> mo.Modelo:
    """Placa em planta torta sobre apoio elástico, com faixa espessa."""
    m = mo.Modelo("Radier sobre apoio elástico", mo.PLACA)
    m.espessuras = [mo.Espessura("20 cm", "C30", 0.20), mo.Espessura("80 cm", "C30", 0.80, True)]
    a = m.nova_area([(0, 0, 0), (5, 0.4, 0), (5.5, 4, 0), (0, 3.5, 0)], "20 cm")
    b = m.nova_area([(5, 0.4, 0), (7, 0.4, 0), (7, 4, 0), (5.5, 4, 0)], "80 cm")
    a.mola = b.mola = 15000.0
    m.cargas_ponto = [mo.CargaPonto("Permanente", m.ponto_em((x, y, 0)), (0, 0, -p, 0, 0, 0)) for x, y, p in ((5, 0.4, 400.0), (0, 3.5, 150.0), (7, 4, 300.0))]
    m.malha.tamanho = 0.4
    return _uma(m)


def laje_espessa() -> mo.Modelo:
    m = ex.laje()
    m.nome = "Laje com abertura, placa espessa"
    for e in m.espessuras:
        e.espessa = True
    return m


def muro_com_agua() -> mo.Modelo:
    """Muro trapezoidal extrudado na horizontal, com água nas duas faces."""
    m = _solido("Muro em sólidos com água", 0.30)
    s = m.novo_solido([(0, 0, 0), (1.8, 0, 0), (0.5, 0, 3), (0, 0, 3)], 2.0)
    m.vinculos_face = [mo.VinculoFace(s.id, mo.LADO, FIXO)]
    m.hidrostaticas = [mo.Hidrostatica("Carga", 2.3, solido=s.id, face=mo.LADO + 3), mo.Hidrostatica("Carga", 1.0, solido=s.id, face=mo.LADO + 1)]
    return _uma(m)


def tanque_solido() -> mo.Modelo:
    m = _solido("Tanque em sólidos", 0.25)
    s = m.novo_solido(_ret(0, 0, 3, 2), 2.5, furos=[_ret(0.25, 0.25, 2.75, 1.75)])
    m.vinculos_face = [mo.VinculoFace(s.id, mo.BASE, FIXO)]
    m.hidrostaticas = [mo.Hidrostatica("Carga", 2.1, solido=s.id, face=mo.LADO + k) for k in range(4, 8)]
    return _uma(m)


def barragem() -> mo.Modelo:
    m = mo.Modelo("Barragem em deformação plana", mo.PLANO, deformacao_plana=True)
    m.espessuras = [mo.Espessura("Faixa de 1 m", "C30", 1.0)]
    m.nova_area([(0, 0, 0), (7, 0, 0), (0, 0, 10)])
    m.vinculos_linha = [mo.VinculoLinha(1, 2, mo.ENGASTE)]
    m.hidrostaticas = [mo.Hidrostatica("Permanente", 7.5, a=1, b=3)]
    m.malha.tamanho = 0.7
    return _uma(m)


def pilar_solido() -> mo.Modelo:
    """Pilar esbelto em sólidos com carga excêntrica e força no topo."""
    m = _solido("Pilar esbelto em sólidos", 0.15)
    s = m.novo_solido(_ret(0, 0, 0.3, 0.3), 6.0)
    m.vinculos_face = [mo.VinculoFace(s.id, mo.BASE, FIXO)]
    m.cargas_face = [mo.CargaFace("Carga", s.id, mo.TOPO, (30.0, 0, -3000.0))]
    m.p_delta = True
    return _uma(m)


def pilar_parede() -> mo.Modelo:
    """Parede em balanço em cascas, com carga no topo e vento na face."""
    m = mo.Modelo("Parede em balanço em cascas", mo.ESPACIAL, p_delta=True)
    m.espessuras = [mo.Espessura("15 cm", "C30", 0.15)]
    a = m.nova_area([(0, 0, 0), (1.5, 0, 0), (1.5, 0, 5), (0, 0, 5)])
    p = a.pontos
    m.vinculos_linha = [mo.VinculoLinha(p[0], p[1], mo.ENGASTE)]
    m.cargas_linha = [mo.CargaLinha("Permanente", p[2], p[3], (0, 0, -200.0), (0, 0, -200.0))]
    m.cargas_area = [mo.CargaArea("Permanente", a.id, (0, 1.0, 0))]
    m.malha.tamanho = 0.25
    return _uma(m)


def portico_3d() -> mo.Modelo:
    """Pórtico espacial assimétrico de barras, com vento nas duas direções: também torce."""
    m = mo.Modelo("Pórtico espacial de barras", mo.ESPACIAL, p_delta=True)
    m.secoes = [mo.SecaoBarra("Pilar", "C30", "retangular", {"b": 0.20, "h": 0.40}), mo.SecaoBarra("Viga", "C30", "retangular", {"b": 0.15, "h": 0.50})]
    m.casos.append(mo.Caso("Vento", mo.VARIAVEL))
    canto = ((0, 0), (5, 0), (6, 4), (0, 4))
    for z0, z1 in ((0, 4), (4, 7)):
        for x, y in canto:
            m.nova_barra((x, y, z0), (x, y, z1), "Pilar")
            m.cargas_ponto.append(mo.CargaPonto("Permanente", m.ponto_em((x, y, z1)), (0, 0, -150.0, 0, 0, 0)))
        for p, q in zip(canto, canto[1:] + canto[:1]):
            b = m.nova_barra((*p, z1), (*q, z1), "Viga")
            m.cargas_barra.append(mo.CargaBarra("Permanente", b.id, (0, 0, -12.0)))
        m.cargas_ponto.append(mo.CargaPonto("Vento", m.ponto_em((0, 0, z1)), (12.0, 8.0, 0, 0, 0, 0)))
    for x, y in canto:
        m.ponto(m.ponto_em((x, y, 0))).vinculo = mo.ENGASTE
    return _uma(m)


def _com_p_delta(f):
    def g() -> mo.Modelo:
        m = f()
        m.p_delta = True
        return m
    return g


MODELOS = {
    "solidos": (ex.bloco_estacas, balanco_solido, bloco_no_solo),
    "placas": (radier, laje_espessa),
    "agua": (ex.reservatorio, barragem, muro_com_agua, tanque_solido),
    "p_delta": (ex.pilar_esbelto, portico_3d, pilar_parede, _com_p_delta(ex.nucleo), pilar_solido),
    "modos": (ex.pilar_esbelto, ex.laje, ex.reservatorio, ex.nucleo, portico_3d, balanco_solido, pilar_solido),
}


def caso_ultimo(m: mo.Modelo) -> str:
    return next(c.nome for c in m.combinacoes if c.tipo == mo.ELU)


# ------------------------------------------------------------------------------------------------ SAP2000

CUBO = np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)], float)


def rodar(s, pasta: Path, nome: str) -> None:
    certo(s.File.Save(str(pasta / f"{nome}.sdb")), "gravar")
    certo(s.Analyze.RunAnalysis(), "análise")


def _novo_com_material(s, e: float, nu: float) -> None:
    certo(s.InitializeNewModel(sc.V1.eUnits.kN_m_C), "modelo novo")
    certo(s.File.NewBlank(), "arquivo novo")
    s.PropMaterial.SetMaterial("mat", sc.V1.eMatType.Concrete)
    certo(s.PropMaterial.SetMPIsotropic("mat", e, nu, 0.0), "material")
    certo(s.PropSolid.SetProp("s", "mat", 0.0, 0.0, 0.0, True), "propriedade do sólido")


def _hexaedro(s, xyz) -> None:
    for k, p in enumerate(xyz):
        certo(s.PointObj.AddCartesian(*map(float, p), "", f"n{k}", "Global", True, 0), "ponto")
    certo(s.SolidObj.AddByPoint(vetor("String", [f"n{i}" for i in sc.CANTOS]), "", "s", "h0"), "sólido")


def faces_do_solido(s, pasta: Path) -> list[int]:
    """O número que o SAP2000 dá a cada uma das nossas seis faces, por ensaio: a pressão 1 em cada face de um cubo e a soma das reações.
    A pressão positiva entra no elemento."""
    _novo_com_material(s, 1e6, 0.0)
    _hexaedro(s, CUBO)
    for k in range(8):
        certo(s.PointObj.SetRestraint(f"n{k}", vetor("Boolean", [True] * 3 + [False] * 3)), "apoio")
    for f in range(1, 7):
        certo(s.LoadPatterns.Add(f"F{f}", sc.V1.eLoadPatternType.Other, 0.0, True), "caso")
        certo(s.SolidObj.SetLoadSurfacePressure("h0", f"F{f}", f, 1.0, "", True), "pressão")
    certo(s.Analyze.SetActiveDOF(vetor("Boolean", [True] * 6)), "graus de liberdade")
    rodar(s, pasta, "cubo")
    entra = -np.cross(CUBO[ms._FACES[:, 1]] - CUBO[ms._FACES[:, 0]], CUBO[ms._FACES[:, 3]] - CUBO[ms._FACES[:, 0]])
    achado = [0] * 6
    for f in range(1, 7):
        s.Results.Setup.DeselectAllCasesAndCombosForOutput()
        certo(s.Results.Setup.SetCaseSelectedForOutput(f"F{f}"), "caso de saída")
        x = certo(s.Results.JointReact("ALL", sc.V1.eItemTypeElm.GroupElm, *nada("issss" + 7 * "d")), "reações")
        forca = -np.array(x[6:9]).sum(axis=1)
        k = int((entra @ forca).argmax())
        if np.abs(forca - entra[k]).max() > 1e-6 or achado[k]:
            raise RuntimeError(f"face {f} do cubo: a carga do SAP2000 deu {forca}, que não é a pressão numa face")
        achado[k] = f
    return achado


def _padrao(s, m: mo.Modelo, g, q: mo.Hidrostatica, nome: str) -> str:
    certo(s.PatternDef.SetPattern(nome), "padrão de pontos")
    for k in np.flatnonzero(g.nos[:, 2] < q.nivel - 1e-9).tolist():               # os outros ficam com zero
        certo(s.PointObj.SetPatternByXYZ(f"n{k}", nome, 0.0, 0.0, -float(q.gama), float(q.gama * q.nivel)), "valor do padrão")
    return nome


def agua_nativa(s, r: an.Resultado, caso: str, faces: list[int]) -> None:
    m, g = r.modelo, r.malha
    fat = next(c.fatores for c in m.combinacoes if c.nome == caso)
    todas = ms.faces_dos_elementos(g.hexas) if len(g.hexas) else None
    for i, q in enumerate(m.hidrostaticas):
        f = fat.get(q.caso, 0.0)
        if not f:
            continue
        nome = _padrao(s, m, g, q, f"P{i}")
        if q.solido:
            certas = {tuple(x) for x in ms.quads_da_face(m, g, q.solido, q.face).tolist()}
            for k, x in enumerate(map(tuple, todas.tolist())):
                if x in certas and g.nos[list(x), 2].min() < q.nivel - 1e-9:
                    certo(s.SolidObj.SetLoadSurfacePressure(f"h{k // 6}", "DEAD", faces[k % 6], -f if q.inverter else f, nome, False), "pressão")
        elif q.area:                                           # no sentido do eixo 3: entra pela face de baixo (−1)
            for k in np.flatnonzero(g.area == q.area).tolist():
                certo(s.AreaObj.SetLoadSurfacePressure(f"a{k}", "DEAD", -2 if q.inverter else -1, f, nome, False), "pressão")
        else:                                                  # borda da chapa: o lado j do elemento vai do nó j ao seguinte
            a, b = (np.array(m.ponto(p).xyz) for p in (q.a, q.b))
            na_linha = np.isin(np.arange(len(g.nos)), g.nos_no_segmento(a, b))
            direita = np.array([(b - a)[2], 0.0, -(b - a)[0]]) * (-1.0 if q.inverter else 1.0)
            for k, c in enumerate(g.quads.tolist()):
                for j in range(4):
                    x = [c[j], c[(j + 1) % 4]]
                    if na_linha[x].all() and g.nos[x, 2].min() < q.nivel - 1e-9:
                        dentro = np.sign((g.nos[c].mean(axis=0) - g.nos[x].mean(axis=0)) @ direita)
                        t = m.espessura(m.area(int(g.area[k])).espessura).t
                        certo(s.AreaObj.SetLoadSurfacePressure(f"a{k}", "DEAD", j + 1, float(f * dentro * q.largura / t), nome, False), "pressão")


def solo_dos_solidos(s, r: an.Resultado, faces: list[int]) -> None:
    m, g = r.modelo, r.malha
    todas = [tuple(x) for x in ms.faces_dos_elementos(g.hexas).tolist()] if len(g.hexas) else []
    for v in m.vinculos_face:
        if v.mola > 0:
            certas = {tuple(x) for x in ms.quads_da_face(m, g, v.solido, v.face).tolist()}
            for k, x in enumerate(todas):
                if x in certas:
                    certo(s.SolidObj.SetSpring(f"h{k // 6}", 1, float(v.mola), 1, "", faces[k % 6], 2, 3, True, vetor("Double", [0, 0, 0]), 0.0, False,
                                               "Local"), "apoio elástico")


def segunda_ordem(s) -> str:
    c = s.LoadCases.StaticNonlinear
    certo(c.SetCase("PD"), "caso não linear")
    certo(c.SetGeometricNonlinearity("PD", 1), "P-Delta")
    certo(c.SetLoads("PD", 1, vetor("String", ["Load"]), vetor("String", ["DEAD"]), vetor("Double", [1.0])), "carga do caso não linear")
    certo(c.SetSolControlParameters("PD", 200, 50, 10, 40, 1e-8, False, 0.01, 20, 0.1, 1.618), "tolerância")
    return "PD"


def massa(s, r: md.ResultadoModal, das_cargas: bool) -> None:
    if not das_cargas:
        for k, t in enumerate(md.massas_nodais(r.modelo, r.malha).tolist()):
            if t > 0:
                certo(s.PointObj.SetMass(f"n{k}", vetor("Double", [t] * 3 + [0.0] * 3)), "massa")
    n = int(das_cargas)                                        # a massa dos nós só entra junto com a dos elementos (aqui, nula)
    certo(s.SourceMass.SetMassSource("MEF", not das_cargas, not das_cargas, das_cargas, True, n, vetor("String", ["DEAD"] * n), vetor("Double", [1.0] * n)),
          "origem da massa")
    certo(s.LoadCases.ModalEigen.SetCase("MODAL"), "caso modal")
    certo(s.LoadCases.ModalEigen.SetNumberModes("MODAL", N_MODOS, 1), "número de modos")
    certo(s.LoadCases.ModalEigen.SetParameters("MODAL", 0.0, 0.0, 1e-9, 0), "tolerância dos modos")


def ler_modos(s, n_nos: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(Hz, participação (modos, 3), formas (nós, 3, modos))."""
    s.Results.Setup.DeselectAllCasesAndCombosForOutput()
    certo(s.Results.Setup.SetCaseSelectedForOutput("MODAL"), "caso de saída")
    x = certo(s.Results.ModalPeriod(*nada("issddddd")), "períodos")
    f = np.array(x[5])
    x = certo(s.Results.ModalParticipatingMassRatios(*nada("iss" + 14 * "d")), "participação")
    part = np.array(x[5:8]).T
    x = certo(s.Results.ModeShape("ALL", sc.V1.eItemTypeElm.GroupElm, *nada("issss" + 7 * "d")), "formas")
    u = np.zeros((n_nos, 3, len(f)))
    u[sc.nomes(x[1]), :, np.array(x[5]).round().astype(int) - 1] = np.array(x[6:9]).T
    return f, part, u


# ------------------------------------------------------------------------------------------------ comparação

def comparar_modos(r: md.ResultadoModal, f: np.ndarray, part: np.ndarray, u: np.ndarray) -> list[dict]:
    """Por modo do SAP2000. Modos de mesma frequência (peça simétrica) se misturam: a participação e a forma são as do grupo."""
    mt = md.massas_nodais(r.modelo, r.malha)
    preso, _mola = an._apoios(r.modelo, r.malha, len(mt))
    peso = mt[:, None] * ~preso.reshape(-1, 6)[:, :3] * np.array(mo.ATIVOS[r.modelo.tipo])[:3]
    nosso = r.u[:, :3] * np.sqrt(peso)[..., None]
    nosso = nosso.reshape(-1, nosso.shape[2])
    nosso = nosso / np.linalg.norm(nosso, axis=0)
    dele = (u * np.sqrt(peso)[..., None]).reshape(-1, u.shape[2])
    dele = dele / np.maximum(np.linalg.norm(dele, axis=0), 1e-300)
    n, saida = min(len(f), len(r.frequencias)), []
    for k in range(n):
        g1, g2 = (np.flatnonzero(np.abs(v - f[k]) < 2e-3 * f[k]) for v in (r.frequencias, f))
        saida.append(dict(modo=k + 1, sap=float(f[k]), estructo=float(r.frequencias[k]), dif=float(abs(r.frequencias[k] / f[k] - 1)),
                          part=float(np.abs(r.participacao[g1].sum(axis=0) - part[g2].sum(axis=0)).max()),
                          forma=float(np.linalg.norm(nosso[:, g1].T @ dele[:, k])), ultimo=bool(n - 1 in g2)))
    return saida


def mostrar(linhas: list[tuple[str, float, float]]) -> list[dict]:
    for g, v, d in linhas:
        print(f"  {g:12s} SAP2000 {v:12.5g}   diferença {d:10.3g}  ({100 * d / max(v, 1e-12):.3f} %)")
    return [dict(grandeza=g, sap=v, dif=d) for g, v, d in linhas]


def um_modelo(s, parte: str, m: mo.Modelo, pasta: Path, faces: list[int], arquivo: str) -> dict:
    if parte == "modos":
        m.p_delta = False
        m.combinacoes = [mo.Combinacao("Massa", mo.ELU, md.fatores_de_massa(m))]
        r = md.calcular(m, N_MODOS)
        est = an.calcular(m, r.malha)
        saida = {}
        for das_cargas in (False, True):
            sc.montar(s, m, est, "Massa", an.cargas_nodais(m, r.malha, "Massa"))
            solo_dos_solidos(s, est, faces)
            massa(s, r, das_cargas)
            rodar(s, pasta, arquivo + ("c" if das_cargas else "n"))
            linhas = comparar_modos(r, *ler_modos(s, len(r.malha.nos)))
            nome = "massa das cargas" if das_cargas else "massas nos nós"
            print(f"  {nome}:")
            for x in linhas:
                print(f"    modo {x['modo']:2d}: SAP2000 {x['sap']:10.5f} Hz   {100 * x['dif']:.4f} %   participação {x['part']:.1e}   "
                      f"forma {x['forma']:.6f}{'  (grupo cortado no último modo)' if x['ultimo'] else ''}")
            saida[nome] = linhas
        return saida
    r = an.calcular(m)
    caso = caso_ultimo(m)
    seco = m
    if parte == "agua":                                        # a água entra pelo SAP2000; o resto, pelas nossas forças nodais
        seco = mo.Modelo.de_texto(m.para_texto())
        seco.hidrostaticas = []
    sc.montar(s, m, r, caso, an.cargas_nodais(seco, r.malha, caso))
    solo_dos_solidos(s, r, faces)
    if parte == "agua":
        agua_nativa(s, r, caso, faces)
    lido = segunda_ordem(s) if parte == "p_delta" else "DEAD"
    rodar(s, pasta, arquivo)
    dele = sc.ler(s, r, lido)
    np.savez_compressed(pasta / f"{arquivo}.npz", nos=r.malha.nos, **dele)                       # o oráculo dos testes
    saida = dict(geral=mostrar(sc.comparar(r, caso, dele)))
    if parte == "p_delta":
        saida["ampliacao"] = r.amplificacao[caso]
        print(f"  ampliação da segunda ordem na calculadora: {r.amplificacao[caso]:.4f}")
        # a de primeira ordem do SAP2000, para saber se a diferença é da segunda ordem
        m.p_delta = False
        r1 = an.calcular(m, r.malha)
        print("  primeira ordem:")
        saida["primeira"] = mostrar(sc.comparar(r1, caso, sc.ler(s, r1, "DEAD")))
    return saida


# ------------------------------------------------------------------------------------------------ um elemento

FORMAS = {
    "cubo": CUBO,
    "tijolo": CUBO * (2.0, 1.0, 0.5),
    "prisma torto": np.array([(0, 0, 0), (2.0, 0.1, 0), (1.7, 1.4, 0), (0.2, 1.0, 0), (0, 0, 1), (2.0, 0.1, 1), (1.7, 1.4, 1), (0.2, 1.0, 1)]),
    "qualquer": np.array([(0, 0, 0), (1.5, 0.1, 0.1), (1.4, 1.2, 0), (0.1, 1.0, -0.1), (0.2, 0.1, 1.0), (1.6, 0, 1.2), (1.5, 1.3, 1.1), (0, 1.1, 0.9)]),
}
PRESOS = {0: (1, 1, 1), 1: (0, 1, 1), 3: (0, 0, 1)}            # apoio isostático: sobra a flexibilidade dos outros 18 GL


def gls_livres() -> list[int]:
    return [3 * k + d for k in range(8) for d in range(3) if not PRESOS.get(k, (0, 0, 0))[d]]


def hexaedro(s, xyz: np.ndarray, nu: float, pasta: Path, e: float = 1.0e4) -> tuple[np.ndarray, np.ndarray]:
    """(deslocamentos (24, 18), tensões nos nós (8, 6, 18), na nossa ordem) de uma força unitária em cada GL livre."""
    _novo_com_material(s, e, nu)
    _hexaedro(s, xyz)
    for k, p in PRESOS.items():
        certo(s.PointObj.SetRestraint(f"n{k}", vetor("Boolean", [*p, 0, 0, 0])), "apoio")
    casos = [f"g{g}" for g in gls_livres()]
    for g, nome in zip(gls_livres(), casos):
        certo(s.LoadPatterns.Add(nome, sc.V1.eLoadPatternType.Other, 0.0, True), "caso")
        certo(s.PointObj.SetLoadForce(f"n{g // 3}", nome, vetor("Double", np.eye(6)[g % 3])), "carga")
    certo(s.Analyze.SetActiveDOF(vetor("Boolean", [True] * 6)), "graus de liberdade")
    rodar(s, pasta, "hexaedro")
    s.Results.Setup.DeselectAllCasesAndCombosForOutput()
    for c in casos:
        certo(s.Results.Setup.SetCaseSelectedForOutput(c), "caso de saída")
    grupo = sc.V1.eItemTypeElm.GroupElm
    u, sig = np.zeros((24, 18)), np.zeros((8, 6, 18))
    x = certo(s.Results.JointDispl("ALL", grupo, *nada("issss" + 7 * "d")), "deslocamentos")
    for no, caso, *d in zip(x[1], x[3], *x[6:9]):
        u[3 * int(no[1:]):3 * int(no[1:]) + 3, casos.index(caso)] = d
    x = certo(s.Results.SolidStress("ALL", grupo, *nada("isssss" + 20 * "d")), "tensões")
    for no, caso, *v in zip(x[3], x[4], *(x[7 + k] for k in (0, 1, 2, 3, 5, 4))):
        sig[int(no[1:]), :, casos.index(caso)] = v
    return u, sig


def nosso_hexaedro(xyz: np.ndarray, nu: float, e: float = 1.0e4) -> tuple[np.ndarray, np.ndarray]:
    from estructo.mef import solidos_lote as sl
    lote = sl.LoteSolidos(np.asarray(xyz, float)[None], np.array([e]), np.array([nu]))
    il, u = gls_livres(), np.zeros((24, 18))
    u[il] = np.linalg.inv(lote.rigidez()[0][np.ix_(il, il)])
    return u, np.einsum("ng,gic->nic", sl.EXTRAPOLAR, lote.tensoes(u[None])[0])


def elementos(s, pasta: Path) -> list[dict]:
    casos = [(n, v) for n in FORMAS for v in (0.0, 0.2, 0.3)]
    dele = [hexaedro(s, FORMAS[n], v, pasta) for n, v in casos]
    np.savez_compressed(pasta / "sap2000_hexaedro.npz", forma=[n for n, _ in casos], xyz=np.array([FORMAS[n] for n, _ in casos]),
                        nu=np.array([v for _, v in casos]), u=np.array([d[0] for d in dele]), s=np.array([d[1] for d in dele]))
    saida = []
    for (n, v), (u, sig) in zip(casos, dele):
        u0, s0 = nosso_hexaedro(FORMAS[n], v)
        du, ds = (float(np.abs(a - b).max() / np.abs(a).max()) for a, b in ((u, u0), (sig, s0)))
        print(f"  {n:13s} ν = {v}: deslocamentos {du:.1e}   tensões {ds:.1e}")
        saida.append(dict(forma=n, nu=v, u=du, s=ds))
    return saida


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("partes", nargs="*", default=[], help=f"{', '.join(PARTES)}; sem nada, todas")
    p.add_argument("--modelo", default="")
    p.add_argument("--pasta", default=str(Path(tempfile.gettempdir()) / "sap-mf10"))
    p.add_argument("--saida", default="")
    a = p.parse_args()
    if set(a.partes) - set(PARTES):
        p.error(f"partes: {', '.join(PARTES)}")
    pasta = Path(a.pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    tudo, falhas = {}, []
    sap = sc.Sap()
    try:
        faces = faces_do_solido(sap.m, pasta)
        print("faces do sólido no SAP2000 (base, topo, lados):", faces)
        for parte in a.partes or PARTES:
            print(f"\n=== {parte}")
            if parte == "elemento":
                tudo[parte] = elementos(sap.m, pasta)
                continue
            for i, f in enumerate(MODELOS[parte]):
                m = f()
                if a.modelo.lower() not in m.nome.lower():
                    continue
                print(f"\n{m.nome}")
                try:
                    tudo.setdefault(parte, {})[m.nome] = um_modelo(sap.m, parte, m, pasta, faces, f"{parte}{i}")
                except Exception as erro:                      # um modelo que o SAP2000 recusa não perde os outros; o fim conta a falha
                    falhas.append(f"{parte} › {m.nome}: {erro}")
                    print("  FALHOU:", erro)
                sys.stdout.flush()
    finally:
        sap.fechar()
        if a.saida:
            Path(a.saida).write_text(json.dumps(tudo, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    if falhas:
        sys.exit("\n".join(["", "FALHAS:", *falhas]))


if __name__ == "__main__":
    main()
