"""MF.7: os modelos da calculadora de elementos finitos calculados no SAP2000 pela API, na mesma malha, e a diferença de cada
grandeza. Roda no Windows com o SAP2000 instalado, sem mostrar a janela dele.

    python tools/bench/sap2000_comparar.py [nome do modelo] [--pasta C:\\temp\\sap]

Vai para o SAP2000 a malha já gerada (nós, quadriláteros e trechos de barra), com as mesmas forças nodais das áreas e a carga
distribuída das barras; casca «Shell-Thin» ou «Shell-Thick», conforme a espessura; barra com as mesmas A, As, I e J. As
tensões das áreas são a média dos elementos no nó, por plano e espessura, como na calculadora.
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402

from estructo.mef import analise as an  # noqa: E402
from estructo.mef import exemplos as ex  # noqa: E402
from estructo.mef import malha_solidos as ms  # noqa: E402
from estructo.mef import modelo as mo  # noqa: E402

CANTOS = (0, 1, 3, 2, 4, 5, 7, 6)              # os nós do nosso hexaedro (em volta da base e do topo) na ordem do SAP2000 (em Z)
SAP = r"C:\Program Files\Computers and Structures\SAP2000 24\SAP2000.exe"


class Sap:
    """O SAP2000 pela biblioteca .NET dele (pythonnet): não precisa do registro da API no Windows."""

    def __init__(self) -> None:
        import clr
        clr.AddReference(str(Path(SAP).with_name("SAP2000v1.dll")))
        import SAP2000v1
        self.app = SAP2000v1.cOAPI(SAP2000v1.cHelper(SAP2000v1.Helper()).CreateObject(SAP))
        self.app.ApplicationStart(SAP2000v1.eUnits.kN_m_C, False, "")
        self.m = SAP2000v1.cSapModel(self.app.SapModel)
        self.v1 = SAP2000v1
        global V1
        V1 = SAP2000v1

    def fechar(self) -> None:
        self.app.ApplicationExit(False)


V1 = None


def vetor(tipo: str, v) -> object:
    import System
    t = getattr(System, tipo)
    return System.Array[t]([{"Double": float, "Boolean": bool, "String": str}[tipo](x) for x in v])


def nada(tipos: str) -> list:
    """Argumentos por referência das leituras: i = inteiro, s = textos, d = números."""
    return [0 if t == "i" else vetor("String" if t == "s" else "Double", []) for t in tipos]


def certo(ret, o_que: str):
    """A API devolve 0, ou uma sequência que começa em 0 e traz os argumentos por referência."""
    r = ret[0] if isinstance(ret, (list, tuple)) else ret
    if r != 0:
        raise RuntimeError(f"SAP2000: {o_que} devolveu {r}")
    return ret[1:] if isinstance(ret, (list, tuple)) else ()


def montar(s, m: mo.Modelo, r: an.Resultado, caso: str, F: np.ndarray) -> None:
    """Um caso só, «DEAD» sem peso próprio."""
    certo(s.InitializeNewModel(V1.eUnits.kN_m_C), "modelo novo")
    certo(s.File.NewBlank(), "arquivo novo")
    certo(s.LoadPatterns.SetSelfWTMultiplier("DEAD", 0.0), "peso próprio")
    g = r.malha
    for x in m.materiais:
        s.PropMaterial.SetMaterial(x.nome, V1.eMatType.Concrete)
        certo(s.PropMaterial.SetMPIsotropic(x.nome, x.e * 1000.0, x.nu, 0.0), "material")
        certo(s.PropMaterial.SetWeightAndMass(x.nome, 1, 0.0), "peso do material")
    for x in m.espessuras:
        e = m.material(x.material)
        nome = x.material
        if m.tipo == mo.PLANO and m.deformacao_plana:         # E e ν do estado plano de deformação
            nome = f"{x.material}-EPD"
            s.PropMaterial.SetMaterial(nome, V1.eMatType.Concrete)
            certo(s.PropMaterial.SetMPIsotropic(nome, e.e * 1000.0 / (1 - e.nu ** 2), e.nu / (1 - e.nu), 0.0), "material")
            certo(s.PropMaterial.SetWeightAndMass(nome, 1, 0.0), "peso do material")
        certo(s.PropArea.SetShell_1(x.nome, 2 if x.espessa else 1, True, nome, 0.0, x.t, x.t), "espessura")
    for x in m.secoes:
        certo(s.PropFrame.SetGeneral(x.nome, x.material, 1.0, 1.0, *secao(m, x), 1.0, 1.0, 1.0, 1.0, 1.0, 1.0), "seção")
    for k, (x, y, z) in enumerate(g.nos.tolist()):
        certo(s.PointObj.AddCartesian(x, y, z, "", f"n{k}", "Global", True, 0), "ponto")
    preso, mola = an._apoios(m, g, len(g.nos))
    for k, (pr, ml) in enumerate(zip(preso.reshape(-1, 6), mola.reshape(-1, 6))):
        if pr.any():
            certo(s.PointObj.SetRestraint(f"n{k}", vetor("Boolean", pr)), "apoio")
        if (ml > 0).any():
            certo(s.PointObj.SetSpring(f"n{k}", vetor("Double", ml)), "mola")
        if np.abs(F[k]).max() > 0:
            certo(s.PointObj.SetLoadForce(f"n{k}", "DEAD", vetor("Double", F[k])), "carga")
    for k, (q, a) in enumerate(zip(g.quads.tolist(), g.area.tolist())):
        certo(s.AreaObj.AddByPoint(4, vetor("String", [f"n{i}" for i in q]), "", m.area(a).espessura, f"a{k}"), "área")
        kv = m.area(a).mola
        if kv > 0:
            certo(s.AreaObj.SetSpring(f"a{k}", 1, kv, 1, "", -1, 2, 3, True, vetor("Double", [0, 0, 0]), 0.0, False, "Local"), "apoio elástico")
    for x in {x.material for x in m.solidos}:
        certo(s.PropSolid.SetProp(f"S-{x}", x, 0.0, 0.0, 0.0, True), "propriedade do sólido")
    mat = {x.id: x.material for x in m.solidos}
    for k, (h, d) in enumerate(zip(g.hexas.tolist(), g.solido.tolist())):
        certo(s.SolidObj.AddByPoint(vetor("String", [f"n{h[i]}" for i in CANTOS]), "", f"S-{mat[d]}", f"h{k}"), "sólido")
    fat = r.fatores(caso)
    q0, dq = r.trecho_q @ fat, r.trecho_dq @ fat
    for k, t in enumerate(g.trechos):
        b = next(x for x in m.barras if x.id == t.barra)
        certo(s.FrameObj.AddByPoint(f"n{t.i}", f"n{t.j}", "", b.secao, f"b{k}"), "barra")
        L = float(np.linalg.norm(g.nos[t.j] - g.nos[t.i]))
        comp = max(x.s1 for x in g.trechos if x.barra == t.barra)
        sol_i, sol_j = b.rotula_i and t.s0 < 1e-9, b.rotula_j and abs(t.s1 - comp) < 1e-9
        if sol_i or sol_j:
            certo(s.FrameObj.SetReleases(f"b{k}", vetor("Boolean", [False] * 4 + [sol_i] * 2),
                                         vetor("Boolean", [False] * 4 + [sol_j] * 2), vetor("Double", [0] * 6), vetor("Double", [0] * 6)), "rótula")
        # eixos locais do SAP2000: 1 ao longo da barra, 2 para cima (o nosso z), 3 = 1 × 2 (o nosso −y)
        for nosso, dele, sinal in ((0, 1, 1.0), (2, 2, 1.0), (1, 3, -1.0)):
            a, c = sinal * q0[k, nosso], sinal * (q0[k, nosso] + dq[k, nosso])
            if max(abs(a), abs(c)) > 1e-12:
                certo(s.FrameObj.SetLoadDistributed(f"b{k}", "DEAD", 1, dele, 0.0, L, a, c, "Local", False, False), "carga na barra")
    certo(s.Analyze.SetActiveDOF(vetor("Boolean", mo.ATIVOS[m.tipo])), "graus de liberdade")


def secao(m: mo.Modelo, x: mo.SecaoBarra) -> tuple:
    """(A, As2, As3, J, I22, I33) com os eixos do SAP2000: 2 = altura."""
    p = x.propriedades()
    ay, az = x.areas_de_cortante() if m.cortante_barras else (0.0, 0.0)
    return p.area, az, ay, p.j, p.iz, p.iy


def nomes(v) -> list[int]:
    return [int(x[1:]) for x in v]


def _por_no(saida: np.ndarray, x) -> None:
    """Os pontos sem nome são os que o SAP2000 cria no chão das molas de face."""
    com = [k for k, n in enumerate(x[1]) if n]
    saida[nomes(x[1][k] for k in com)] = np.array(x[6:12]).T[com]


def ler(s, r: an.Resultado, caso: str = "DEAD") -> dict[str, np.ndarray]:
    n = len(r.malha.nos)
    s.Results.Setup.DeselectAllCasesAndCombosForOutput()
    certo(s.Results.Setup.SetCaseSelectedForOutput(caso), "caso de saída")
    certo(s.Results.Setup.SetOptionNLStatic(3), "só o último passo")
    saida = {"desloc": np.zeros((n, 6)), "reacao": np.zeros((n, 6))}
    x = certo(s.Results.JointDispl("ALL", V1.eItemTypeElm.GroupElm, *nada("issss" + 7 * "d")), "deslocamentos")
    _por_no(saida["desloc"], x)
    x = certo(s.Results.JointReact("ALL", V1.eItemTypeElm.GroupElm, *nada("issss" + 7 * "d")), "reações")
    if x[0]:
        _por_no(saida["reacao"], x)
    if r.solidos is not None:
        x = certo(s.Results.SolidStress("ALL", V1.eItemTypeElm.GroupElm, *nada("isssss" + 20 * "d")), "tensões dos sólidos")
        v = np.array([x[7 + k] for k in (0, 1, 2, 3, 5, 4)]).T              # dele: S11 S22 S33 S12 S13 S23; nossa: ... xy yz zx
        no = {(e, i): r.solidos.hexas[e, k] for e, h in enumerate(r.malha.hexas.tolist()) for k, i in enumerate(h)}
        alvo = np.array([no[e, i] for e, i in zip(nomes(x[1]), nomes(x[3]))])
        soma, cont = np.zeros((len(r.solidos.tensoes), 6)), np.zeros(len(r.solidos.tensoes))
        np.add.at(soma, alvo, v)
        np.add.at(cont, alvo, 1.0)
        saida["solidos"] = soma / cont[:, None]
    elif len(r.quads):
        x = certo(s.Results.AreaForceShell("ALL", V1.eItemTypeElm.GroupElm, *nada("isssss" + 18 * "d")), "esforços das áreas")
        # F11, F22, F12, FMax, FMin, FAngle, FVM, M11, M22, M12, MMax, MMin, MAngle, V13, V23, VMax, VAngle
        v = np.array([x[7 + k] for k in (0, 1, 2, 7, 8, 9, 13, 14)]).T
        no = {(e, i): r.quads[e, k] for e, q in enumerate(r.malha.quads.tolist()) for k, i in enumerate(q)}
        alvo = np.array([no[e, i] for e, i in zip(nomes(x[1]), nomes(x[3]))])
        soma, cont = np.zeros((len(r.no), 8)), np.zeros(len(r.no))
        np.add.at(soma, alvo, v)
        np.add.at(cont, alvo, 1.0)
        saida["areas"] = soma / cont[:, None]
    if r.malha.trechos:
        x = certo(s.Results.FrameForce("ALL", V1.eItemTypeElm.GroupElm, *nada("isdsdss" + 7 * "d")), "esforços das barras")
        saida["barra"], saida["x"] = np.array(nomes(x[1])), np.array(x[2])
        saida["barras"] = np.array(x[8:14]).T                 # P, V2, V3, T, M2, M3
    return saida


def forca_do_solo(r: an.Resultado, caso: str) -> np.ndarray:
    """(nós, 6): a força das molas de face, que o SAP2000 soma às reações."""
    m, g = r.modelo, r.malha
    F, u = np.zeros((len(g.nos), 6)), r.deslocamentos(caso)[:, :3]
    faces = [(g.quads[g.area == a.id], a.mola) for a in m.areas if a.mola > 0]
    faces += [(ms.quads_da_face(m, g, v.solido, v.face), v.mola) for v in m.vinculos_face if v.mola > 0]
    for q, kv in faces:
        for n, da in an._pontos_da_face(g.nos[q]):
            normal = da / np.linalg.norm(da, axis=1)[:, None]
            np.add.at(F[:, :3], q, -kv * n[None, :, None] * np.einsum("nai,ni->na", u[q], normal)[..., None] * da[:, None])
    return F


def comparar(r: an.Resultado, caso: str, sap: dict) -> list[tuple[str, float, float]]:
    """(grandeza, maior valor em módulo, maior diferença) de cada resultado, nas unidades internas."""
    linhas = []

    def por(nome, nosso, dele):
        if np.abs(dele).max(initial=0.0) > 1e-9 or np.abs(nosso).max(initial=0.0) > 1e-9:
            linhas.append((nome, float(np.abs(dele).max()), float(np.abs(nosso - dele).max())))
    u, R = r.deslocamentos(caso), r.reacao(caso) + forca_do_solo(r, caso)
    for k, n in enumerate(("UX", "UY", "UZ", "RX", "RY", "RZ")):
        por(n, u[:, k], sap["desloc"][:, k])
    for k, n in enumerate(("FX", "FY", "FZ", "MX", "MY", "MZ")):
        por("Reação " + n, R[:, k], sap["reacao"][:, k])
    if "areas" in sap:
        e = r.esf @ r.fatores(caso)
        for k, n in enumerate(("N11", "N22", "N12", "M11", "M22", "M12", "V13", "V23")):
            por(n, e[:, k], sap["areas"][:, k])
    if "solidos" in sap:
        t = r.solidos.tensoes @ r.fatores(caso)
        for k, n in enumerate(("SXX", "SYY", "SZZ", "SXY", "SYZ", "SZX")):
            por(n, t[:, k], sap["solidos"][:, k])
    if "barras" in sap:
        fat = r.fatores(caso)
        t = sap["barra"]
        L = np.array([x.s1 - x.s0 for x in r.malha.trechos])[t]
        f, q, dq, s = r.trecho_f[t] @ fat, r.trecho_q[t] @ fat, r.trecho_dq[t] @ fat, sap["x"]
        Q = q * s[:, None] + dq * (s ** 2 / 2 / L)[:, None]
        momento = r.momentos_em(t, s, caso)                   # em segunda ordem, com o da normal nas flechas do trecho
        nosso = (-f[:, 0] - Q[:, 0], -(f[:, 2] + Q[:, 2]), f[:, 1] + Q[:, 1], -f[:, 3], -momento["Mz"], momento["My"])
        for k, n in enumerate(("P", "V2", "V3", "T", "M2", "M3")):
            por("Barra " + n, nosso[k], sap["barras"][:, k])
    return linhas


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("modelo", nargs="?")
    p.add_argument("--pasta", default=str(Path(tempfile.gettempdir()) / "sap-mef"))
    p.add_argument("--espessa", action="store_true", help="todas as áreas como placa espessa")
    p.add_argument("--malha", type=float, default=1.0, help="multiplica o tamanho do elemento de área")
    a = p.parse_args()
    pasta = Path(a.pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    sap = Sap()
    try:
        for nome, f in ex.EXEMPLOS:
            if a.modelo and a.modelo.lower() not in nome.lower():
                continue
            m = f()
            for e in m.espessuras:
                e.espessa = e.espessa or a.espessa
            m.malha.tamanho *= a.malha
            r = an.calcular(m)
            caso = next(c.nome for c in m.combinacoes if c.tipo == mo.ELU)
            F = an.cargas_nodais(m, r.malha, caso)
            montar(sap.m, m, r, caso, F)
            certo(sap.m.File.Save(str(pasta / f"m{[x for x, _ in ex.EXEMPLOS].index(nome)}.sdb")), "gravar")
            certo(sap.m.Analyze.RunAnalysis(), "análise")
            print(f"\n{nome} ({caso}): {len(r.malha.nos)} nós, {len(r.quads)} áreas, {len(r.malha.trechos)} barras")
            for g, v, d in comparar(r, caso, ler(sap.m, r)):
                print(f"  {g:12s} SAP2000 {v:12.5g}   diferença {d:10.3g}  ({100 * d / max(v, 1e-12):.3f} %)")
            sys.stdout.flush()
    finally:
        sap.fechar()


if __name__ == "__main__":
    main()
