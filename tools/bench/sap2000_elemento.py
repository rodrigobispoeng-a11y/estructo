"""MF.7: a matriz de rigidez e os esforços de UM elemento de casca do SAP2000, para conferir a formulação da calculadora.

    python tools/bench/sap2000_elemento.py saida.json [--espessa]

O nó 0 fica engastado e cada um dos outros 18 graus de liberdade recebe força unitária: a matriz de flexibilidade sai dos
deslocamentos e a de rigidez é a inversa dela. Os esforços nos quatro cantos saem de cada caso de carga.

Com `--espessa` (MF.10, D-2651), só a «Shell-Thick», em cinco espessuras e três coeficientes de Poisson: a variação com t e ν separa as
rigidezes de flexão (t³), de cortante (t) e as duas que não estão na literatura.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import sap2000_comparar as sc  # noqa: E402

FORMAS = {
    "quadrado": [(0, 0), (1, 0), (1, 1), (0, 1)],
    "retângulo": [(0, 0), (2, 0), (2, 1), (0, 1)],
    "losango": [(0, 0), (2, 0), (2.5, 1), (0.5, 1)],
    "qualquer": [(0, 0), (2.0, 0.1), (1.7, 1.4), (0.2, 1.0)],
}


def elemento(s, xy, tipo: int, nu: float, t: float, e: float = 1.0e4) -> dict:
    v1 = sc.V1
    sc.certo(s.InitializeNewModel(v1.eUnits.kN_m_C), "modelo novo")
    sc.certo(s.File.NewBlank(), "arquivo novo")
    s.PropMaterial.SetMaterial("mat", v1.eMatType.Concrete)
    sc.certo(s.PropMaterial.SetMPIsotropic("mat", e, nu, 0.0), "material")
    sc.certo(s.PropArea.SetShell_1("casca", tipo, True, "mat", 0.0, t, t), "espessura")
    for k, (x, y) in enumerate(xy):
        sc.certo(s.PointObj.AddCartesian(float(x), float(y), 0.0, "", f"n{k}", "Global", True, 0), "ponto")
    sc.certo(s.PointObj.SetRestraint("n0", sc.vetor("Boolean", [True] * 6)), "apoio")
    sc.certo(s.AreaObj.AddByPoint(4, sc.vetor("String", ["n0", "n1", "n2", "n3"]), "", "casca", "a0"), "área")
    casos = []
    for g in range(6, 24):
        nome = f"g{g}"
        sc.certo(s.LoadPatterns.Add(nome, v1.eLoadPatternType.Other, 0.0, True), "caso")
        f = np.zeros(6)
        f[g % 6] = 1.0
        sc.certo(s.PointObj.SetLoadForce(f"n{g // 6}", nome, sc.vetor("Double", f)), "carga")
        casos.append(nome)
    sc.certo(s.Analyze.SetActiveDOF(sc.vetor("Boolean", [True] * 6)), "graus de liberdade")
    sc.certo(s.File.Save(str(Path(tempfile.gettempdir()) / "sap-mef" / "elemento.sdb")), "gravar")
    sc.certo(s.Analyze.RunAnalysis(), "análise")
    s.Results.Setup.DeselectAllCasesAndCombosForOutput()
    for c in casos:
        sc.certo(s.Results.Setup.SetCaseSelectedForOutput(c), "caso de saída")
    grupo = v1.eItemTypeElm.GroupElm
    x = sc.certo(s.Results.JointDispl("ALL", grupo, *sc.nada("issss" + 7 * "d")), "deslocamentos")
    u = np.zeros((24, 18))
    for no, caso, *d in zip(x[1], x[3], *x[6:12]):
        u[6 * int(no[1:]):6 * int(no[1:]) + 6, casos.index(caso)] = d
    x = sc.certo(s.Results.AreaForceShell("ALL", grupo, *sc.nada("isssss" + 18 * "d")), "esforços")
    esf = np.zeros((4, 8, 18))
    for no, caso, *v in zip(x[3], x[4], *(x[7 + k] for k in (0, 1, 2, 7, 8, 9, 13, 14))):
        esf[int(no[1:]), :, casos.index(caso)] = v
    return {"xy": [list(map(float, p)) for p in xy], "tipo": tipo, "nu": nu, "t": t, "e": e, "u": u.tolist(), "esf": esf.tolist()}


def main() -> None:
    (Path(tempfile.gettempdir()) / "sap-mef").mkdir(exist_ok=True)
    sap = sc.Sap()
    try:
        casos = [(2, nu, t) for nu in (0.0, 0.2, 0.3) for t in (0.02, 0.1, 0.2, 0.5, 2.0)] if "--espessa" in sys.argv[2:] else \
            [(1, 0.0, 0.2), (1, 0.3, 0.2), (2, 0.3, 0.2)]
        saida = [dict(elemento(sap.m, xy, tipo, nu, t), forma=nome) for nome, xy in FORMAS.items() for tipo, nu, t in casos]
    finally:
        sap.fechar()
    Path(sys.argv[1]).write_text(json.dumps(saida), encoding="utf-8")
    print(len(saida), "elementos")


if __name__ == "__main__":
    main()
