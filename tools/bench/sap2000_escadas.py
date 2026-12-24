"""K.9d2: as escadas especiais calculadas no SAP2000 pela API, e a diferença de cada resultado para o motor do Estructo.

Roda no Windows com o SAP2000 24 instalado, sem mostrar a janela dele (precisa do `pythonnet`):

    python tools/bench/sap2000_escadas.py --pasta C:\\temp\\escadas-sap [--fina] [--malha 0.5] [nome do modelo]

Vão para o SAP2000 os nós, os quadriláteros, as barras, os apoios e as ligações rígidas da mesma malha. As cargas vão por
área e por metro, e quem as leva aos nós é o SAP2000. Casca «Shell-Thick» (com o cortante, como a MITC4) ou, com `--fina`,
«Shell-Thin». Barra sem deformação por cortante. As seções dos lances e a raiz do degrau saem das forças nodais do próprio
SAP2000, pela mesma soma do Estructo; os esforços por metro dele são a média dos quatro cantos, girada para os eixos da escada.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np

from estructo.analitico.solver import casca as cs
from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import vista as vi

SAP = r"C:\Program Files\Computers and Structures\SAP2000 24\SAP2000.exe"
E = an.EscadaEspecial
# os dados com que a tela abre em cada tipo, e as variações dos apoios
MODELOS = {
    "Helicoidal": E("Helicoidal", 1.2, 0.18, 0.28, 0.17, 18, raio=2.0),
    "Em L": E("Em L", 1.2, 0.15, 0.28, 0.17, 9, degraus_2=9),
    "Em L, apoiada": E("Em L", 1.2, 0.15, 0.28, 0.17, 9, degraus_2=9, apoio_pe="Apoiado", apoio_topo="Apoiado", patamar_apoiado=True),
    "Em U": E("Em U", 1.2, 0.15, 0.28, 0.17, 9, degraus_2=9, patamar=1.2, vao_central=0.2),
    "Balanço": E("Balanço", 1.2, 0.12, 0.28, 0.17, 16, viga_b=0.2, viga_h=0.4),
    "Balanço, viga apoiada": E("Balanço", 1.2, 0.12, 0.28, 0.17, 16, viga_b=0.2, viga_h=0.4, apoio_pe="Apoiado", apoio_topo="Apoiado"),
    "Viga central": E("Viga central", 1.2, 0.12, 0.28, 0.17, 16, viga_b=0.2, viga_h=0.4),
}


class Sap:
    """O SAP2000 pela biblioteca .NET dele (pythonnet): não precisa do registro da API no Windows."""

    def __init__(self) -> None:
        import clr
        clr.AddReference(str(Path(SAP).with_name("SAP2000v1.dll")))
        import SAP2000v1
        self.v1 = SAP2000v1
        self.app = SAP2000v1.cOAPI(SAP2000v1.cHelper(SAP2000v1.Helper()).CreateObject(SAP))
        self.app.ApplicationStart(SAP2000v1.eUnits.kN_m_C, False, "")
        self.m = SAP2000v1.cSapModel(self.app.SapModel)

    def fechar(self) -> None:
        self.app.ApplicationExit(False)


def vetor(tipo: str, v) -> object:
    import System
    return System.Array[getattr(System, tipo)]([{"Double": float, "Boolean": bool, "String": str}[tipo](x) for x in v])


def nada(tipos: str) -> list:
    """Argumentos por referência das leituras: i = inteiro, s = textos, d = números."""
    return [0 if t == "i" else vetor("String" if t == "s" else "Double", []) for t in tipos]


def certo(ret, o_que: str):
    """A API devolve 0, ou uma sequência que começa em 0 e traz os argumentos por referência."""
    r = ret[0] if isinstance(ret, (list, tuple)) else ret
    if r != 0:
        raise RuntimeError(f"SAP2000: {o_que} devolveu {r}")
    return ret[1:] if isinstance(ret, (list, tuple)) else ()


def montar(sap: Sap, e: E, m: an.Malha, casos: list[str], fina: bool) -> None:
    s, v1 = sap.m, sap.v1
    certo(s.InitializeNewModel(v1.eUnits.kN_m_C), "modelo novo")
    certo(s.File.NewBlank(), "arquivo novo")
    for c in casos:
        certo(s.LoadPatterns.Add(c, v1.eLoadPatternType.Other, 0.0, True), "caso de carga")
    mod = an.modulo(e)
    s.PropMaterial.SetMaterial("C", v1.eMatType.Concrete)
    certo(s.PropMaterial.SetMPIsotropic("C", mod, an.NU, 0.0), "material")
    certo(s.PropMaterial.SetWeightAndMass("C", 1, 0.0), "peso do material")
    certo(s.PropArea.SetShell_1("LAJE", 1 if fina else 2, True, "C", 0.0, e.espessura, e.espessura), "espessura")
    for k, (x, y, z) in enumerate(m.nos):
        certo(s.PointObj.AddCartesian(float(x), float(y), float(z), "", f"n{k}", "Global", True, 0), "ponto")
    p = {c: an._problema(e, m, c) for c in casos}
    for n, r in p[casos[0]].restricoes.items():
        certo(s.PointObj.SetRestraint(f"n{n}", vetor("Boolean", r)), "apoio")
    for k, q in enumerate(m.cascas):
        certo(s.AreaObj.AddByPoint(4, vetor("String", [f"n{i}" for i in q]), "", "LAJE", f"a{k}"), "área")
    trecho = {k: nome for nome, filas in zip(m.nomes, m.faixas) for fila in filas for k in fila}
    for c in casos:
        for k, q in enumerate(m.cascas):
            propria, planta = an._cargas_por_area(e, c, trecho[k] == "Patamar")
            if c == an.CASO_UM_LADO and m.nos[q[0]][1] < 0:
                continue
            for valor, direcao in ((propria, 10), (planta, 11)):        # 10 = para baixo por m² da laje; 11 = por m² em planta
                if valor:
                    certo(s.AreaObj.SetLoadUniform(f"a{k}", c, valor, direcao, False, "Global"), "carga na área")
    if m.viga:
        b = p[casos[0]].elementos[0]
        certo(s.PropFrame.SetGeneral("VIGA", "C", e.viga_h, e.viga_b, b.a, 0.0, 0.0, b.jt, b.iz, b.iy, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0), "seção")
        for k, (i, j) in enumerate(zip(m.viga, m.viga[1:])):
            certo(s.FrameObj.AddByPoint(f"n{i}", f"n{j}", "", "VIGA", f"b{k}"), "barra")
            for c in casos:
                q = -p[c].elementos[k].q[2]
                if q:
                    certo(s.FrameObj.SetLoadDistributed(f"b{k}", c, 1, 10, 0.0, 1.0, q, q, "Global", True, True), "carga na barra")
        for i in sorted({a for a, _ in m.ligacoes}):
            certo(s.ConstraintDef.SetBody(f"r{i}", vetor("Boolean", [True] * 6), "Global"), "corpo rígido")
            for n in [i] + [n for a, n in m.ligacoes if a == i]:
                certo(s.PointObj.SetConstraint(f"n{n}", f"r{i}"), "ligação")
    certo(s.Analyze.SetActiveDOF(vetor("Boolean", [True] * 6)), "graus de liberdade")


def nomes(v) -> list[int]:
    return [int(x[1:]) for x in v]


def ler(sap: Sap, e: E, m: an.Malha, caso: str) -> an.ResultadoCaso:
    """O resultado do SAP2000 na forma do motor, para passar pelas mesmas somas das tabelas."""
    s, grupo, n = sap.m, sap.v1.eItemTypeElm.GroupElm, len(m.nos)
    s.Results.Setup.DeselectAllCasesAndCombosForOutput()
    certo(s.Results.Setup.SetCaseSelectedForOutput(caso), "caso de saída")
    u, reac = np.zeros((n, 6)), np.zeros((n, 6))
    x = certo(s.Results.JointDispl("ALL", grupo, *nada("issss" + 7 * "d")), "deslocamentos")
    u[nomes(x[1])] = np.array([list(v) for v in x[6:12]]).T
    x = certo(s.Results.JointReact("ALL", grupo, *nada("issss" + 7 * "d")), "reações")
    reac[nomes(x[1])] = np.array([list(v) for v in x[6:12]]).T
    x = certo(s.Results.AreaForceShell("ALL", grupo, *nada("isssss" + 18 * "d")), "esforços das áreas")
    # F11, F22, F12, FMax, FMin, FAngle, FVM, M11, M22, M12, MMax, MMin, MAngle, V13, V23, VMax, VAngle
    cantos = np.array([list(x[7 + k]) for k in (0, 1, 2, 7, 8, 9, 13, 14)]).T
    soma, cont = np.zeros((len(m.cascas), 8)), np.zeros(len(m.cascas))
    np.add.at(soma, nomes(x[1]), cantos)
    np.add.at(cont, nomes(x[1]), 1.0)
    assert (cont == 4).all()
    el = np.array([girar(sap, m, k, v / 4) for k, v in enumerate(soma)])
    x = certo(s.Results.AreaJointForceShell("ALL", grupo, *nada("isssss" + 7 * "d")), "forças nodais das áreas")
    forcas = [np.zeros(24) for _ in m.cascas]
    for a, no, f in zip(nomes(x[1]), nomes(x[3]), np.array([list(v) for v in x[7:13]]).T):
        i = 6 * m.cascas[a].index(no)
        forcas[a][i:i + 6] = f
    viga = []
    if m.viga:
        x = certo(s.Results.FrameForce("ALL", grupo, *nada("isdsdss" + 7 * "d")), "esforços da viga")
        barra, est = np.array(nomes(x[1])), np.array(list(x[2]))
        v = np.array([list(k) for k in x[8:14]]).T         # P, V2, V3, T, M2, M3; eixo 2 para cima, 3 para a direita
        for k in range(len(m.viga) - 1):
            meus = np.flatnonzero(barra == k)
            a, b = v[meus[est[meus].argmin()]], v[meus[est[meus].argmax()]]
            viga.append(np.array([-a[0], a[2], -a[1], -a[3], a[5], a[4], b[0], -b[2], b[1], b[3], -b[5], -b[4]]))
    return an.ResultadoCaso(u, el, {nome: an._soma(m, nos, reac) for nome, nos in
                                    (("pe", m.pe), ("topo", m.topo), ("patamar", m.patamar)) if nos},
                            float(reac[:, 2].sum()), viga, forcas)


def girar(sap: Sap, m: an.Malha, k: int, v: np.ndarray) -> np.ndarray:
    """Dos eixos locais da área no SAP2000 para os da escada (1 na subida, 2 para a esquerda, normal para cima)."""
    t = certo(sap.m.AreaObj.GetTransformationMatrix(f"a{k}", vetor("Double", [0] * 9), True), "eixos da área")[0]
    dele = np.array(list(t)).reshape(3, 3).T                # linhas = eixos 1, 2 e 3 dele em globais
    nosso = cs.eixos(np.array([m.nos[i] for i in m.cascas[k]]))
    lado = 1.0 if dele[2] @ nosso[2] > 0 else -1.0         # normal ao contrário: trocam os momentos e os cortantes
    r = nosso[:2] @ dele[:2].T
    n = r @ np.array([[v[0], v[2]], [v[2], v[1]]]) @ r.T
    mm = lado * r @ np.array([[v[3], v[5]], [v[5], v[4]]]) @ r.T
    q = lado * r @ v[6:8]
    return np.array([n[0, 0], n[1, 1], n[0, 1], mm[0, 0], mm[1, 1], mm[0, 1], q[0], q[1]])


def miolo(e: E, m: an.Malha) -> np.ndarray:
    """Os elementos longe dos picos: centro a mais de 30 cm dos apoios, das raízes e dos encontros com o patamar, onde o esforço
    cresce com o refino, e a mais de uma espessura das bordas livres."""
    nos = np.array(m.nos, float)
    centro = nos[np.array(m.cascas)].mean(axis=1)
    dono: dict[int, set] = {}
    lados: dict[tuple, int] = {}
    for t, filas in enumerate(m.faixas):
        for k in (k for fila in filas for k in fila):
            q = m.cascas[k]
            for a, b in zip(q, q[1:] + q[:1]):
                dono.setdefault(a, set()).add(t)
                lados[min(a, b), max(a, b)] = lados.get((min(a, b), max(a, b)), 0) + 1
    duros = {*m.pe, *m.topo, *m.patamar, *(n for _v, n in m.ligacoes), *(n for n, t in dono.items() if len(t) > 1)}
    livres = {n for lado, vezes in lados.items() if vezes == 1 for n in lado} - duros

    def longe(quais, d):
        return np.linalg.norm(centro[:, None] - nos[sorted(quais)][None], axis=2).min(axis=1) > d
    return longe(duros, 0.30) & longe(livres, e.espessura)


def comparar(e: E, m: an.Malha, nosso: an.ResultadoCaso, dele: an.ResultadoCaso) -> list[tuple[str, float, float, float]]:
    """(grandeza, maior módulo no Estructo, no SAP2000, maior diferença ponto a ponto), em kN, m e rad."""
    linhas = []

    def por(nome, a, b):
        a, b = np.ravel(np.array(a, float)), np.ravel(np.array(b, float))
        if max(np.abs(a).max(initial=0.0), np.abs(b).max(initial=0.0)) > 1e-7:
            linhas.append((nome, float(np.abs(a).max()), float(np.abs(b).max()), float(np.abs(a - b).max())))
    for k, n in enumerate(("ux", "uy", "uz")):
        por(n, nosso.deslocamentos[:, k], dele.deslocamentos[:, k])
    por("Carga total", nosso.carga, dele.carga)
    for ap in nosso.reacoes:
        for i, letra in enumerate("FM"):
            for k, eixo in enumerate("xyz"):
                por(f"Reação {vi.NOMES_APOIOS[ap]} {letra}{eixo}", nosso.reacoes[ap][i][k], dele.reacoes[ap][i][k])
    for nome, filas in zip(m.nomes, m.faixas):
        if nome in an.SECIONAVEIS:
            a, b = ([an.esforcos_na_secao(m, r, nome, i) for i in range(len(filas) + 1)] for r in (nosso, dele))
            for g in a[0]:
                por(f"Seção {nome} {vi.ESFORCOS_SECAO[g][0]}", [x[g] for x in a], [x[g] for x in b])
    if m.viga:
        for i, g in enumerate(("Raiz M22", "Raiz Q2")):
            por(g, an.esforcos_na_raiz(m, nosso)[i], an.esforcos_na_raiz(m, dele)[i])
        a, b = vi.esforcos_da_viga(m, nosso), vi.esforcos_da_viga(m, dele)
        for g in a[0]:
            por(f"Viga {vi.ESFORCOS_SECAO[g][0]}", [x[g] for x in a], [x[g] for x in b])
    trechos = {}
    for nome, filas in zip(m.nomes, m.faixas):
        trechos.setdefault("Degraus" if m.viga else nome, []).extend(k for fila in filas for k in fila)
    dentro = miolo(e, m)
    trechos.update({f"{nome}, miolo": [k for k in ks if dentro[k]] for nome, ks in list(trechos.items())})
    for nome, ks in trechos.items():
        for k, g in enumerate(an.GRANDEZAS):
            por(f"{nome} {g.upper()} por metro", nosso.elementos[ks, k], dele.elementos[ks, k])
    return linhas


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("modelo", nargs="?")
    p.add_argument("--pasta", required=True)
    p.add_argument("--fina", action="store_true", help="Shell-Thin no lugar de Shell-Thick")
    p.add_argument("--malha", type=float, default=1.0, help="multiplica o tamanho do elemento")
    a = p.parse_args()
    pasta = Path(a.pasta).resolve()                          # o solver do SAP2000 roda noutra pasta
    pasta.mkdir(parents=True, exist_ok=True)
    marca = f"{'fina' if a.fina else 'espessa'}-{a.malha:g}".replace(".", "_")       # o SAP2000 corta o nome no ponto
    sap, saida = Sap(), {}
    try:
        for i, (nome, e) in enumerate(MODELOS.items()):
            if a.modelo and a.modelo.lower() != nome.lower():
                continue
            m, casos = an.analisar(e, tamanho=an.tamanho_da_malha(e) * a.malha)
            montar(sap, e, m, list(casos), a.fina)
            certo(sap.m.File.Save(str(pasta / f"escada-{i}-{marca}.sdb")), "gravar")
            certo(sap.m.Analyze.RunAnalysis(), "análise")
            dele = {c: ler(sap, e, m, c) for c in casos}
            fatores = {"G": 1.4, "Q": 1.4}
            conjuntos = {"ELU": (an.combinar(casos, fatores), an.combinar(dele, fatores))}
            if an.CASO_UM_LADO in casos:
                conjuntos["Q1"] = (casos[an.CASO_UM_LADO], dele[an.CASO_UM_LADO])
            for c, (x, y) in conjuntos.items():
                saida[f"{nome} · {c}"] = linhas = comparar(e, m, x, y)
                print(f"\n{nome} · {c} ({marca}): {len(m.nos)} nós, {len(m.cascas)} áreas")
                for g, v, w, d in linhas:
                    print(f"  {g:32s} Estructo {v:11.5g}  SAP2000 {w:11.5g}  dif. {d:9.3g} ({100 * d / max(w, 1e-12):.2f} %)")
            sys.stdout.flush()
    finally:
        sap.fechar()
        (pasta / f"resultado-{marca}.json").write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
