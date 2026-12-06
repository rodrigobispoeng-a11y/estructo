r"""PB.3 (T.13, ponte completa e sem perda): lê pela API do TQS V26 os dados do edifício que o LDF não traz e grava o
`volta.json` que a importação do Estructo aplica (`estructo.tqs.volta`).

Roda no Python do TQS, na máquina do TQS (como o `montar_no_tqs.py`), e só lê: abre o edifício pelo nome, lê os
critérios e grava o JSON FORA da pasta do TQS (padrão: <perfil do usuário>\Documents\Estructo\volta-tqs\<NOME>.json, onde a importação
do Estructo procura pelo nome da pasta do edifício).

Lido (pacote TQS V26, `TQSBuild`; manual Programação TQS Python, seção 9):
- materiais: fck de vigas e lajes, de pilares (base e variações por piso), de fundações e de cada planta; classe de
  agressividade (`environmentalClass` 0..3 = I..IV);
- cobrimentos (cm): viga, pilar, laje inferior e superior, fundação, viga/laje em contato com o solo, pilar junto à
  fundação (`columnSoilCover`, rodada PB.1);
- plantas: nome, pé-direito, classe e repetições;
- vento NBR 6123 (V0, S1, rugosidade, S3, classe, casos com Ca, ângulo, cota inicial e excentricidades), número de
  casos de desaprumo, modelo estrutural e 2ª ordem (γz ou P-Δ);
- casos de carga (PERM, ACID e os adicionais do usuário): título, grupo, γf e ψ;
- PB.6: rebaixo (m) de cada piso auxiliar (PAX) por planta (`FloorsPlan.GetAuxiliaryFloorUnderneath`);
- PB.5b: furos horizontais de viga do modelo (`SMOIterator`, `TYPE_FUROVIG`; o LDF não os traz, rodada PB.5 de
  06/12/2026): planta, ponto em planta, largura, altura, rebaixo, formato e referência, em cm. O furo do TQS não guarda
  a viga: o Estructo a acha pelo ponto (`estructo.tqs.volta`). Pulado com --sem-furos;
- PB.7: cargas de empuxo (`TYPE_CAREMP`): planta, pontos (cm), plantas topo e base (os valores não se leem pela API).

Uso: python ler_do_tqs.py NOME-DO-EDIFICIO [--saida arquivo.json]
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import re
import sys
from pathlib import Path

FORMATO = "estructo-volta-tqs"
VERSAO = 1

CAA = ("I", "II", "III", "IV")                     # environmentalClass 0..3 (manual 9.7)
RUGOSIDADE = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V"}     # CARRPOR.DAT, como `montar_no_tqs.RUGOSIDADE_TQS`
CLASSE_VENTO = ("A", "B", "C")
MODELO = {0: "indefinido", 1: "II", 2: "III", 3: "IV", 4: "V", 5: "VI"}     # TQSBuild.PORTICO_xxx
COBRIMENTOS = ("beamCover", "columnCover", "slabLowerCover", "slabUpperCover", "foundationCover",
               "beamAndSlabSoilCover", "columnSoilCover")
GRUPOS = ("permanente", "acidental", "excepcional")
PASTA_PADRAO = Path.home() / "Documents" / "Estructo" / "volta-tqs"     # = estructo.tqs.volta.PASTA_PADRAO


def fck(texto) -> float | None:
    """«C30» → 30.0; vazio ou ilegível → None."""
    m = re.search(r"(\d+(?:[.,]\d+)?)", str(texto or ""))
    return float(m.group(1).replace(",", ".")) if m else None


def _tenta(f, *a, padrao=None):
    try:
        return f(*a)
    except Exception:                                # noqa: BLE001 — leitura que a versão do TQS não tenha
        return padrao


def _caso(cargas, prefixo: str) -> dict | None:
    v = _tenta(cargas.GetLoad, prefixo)
    if not v or (len(v) > 13 and v[13] != 0):     # istat ≠ 0: prefixo que o TQS não tem (o resto é lixo)
        return None
    titulo, grupo, _vigtrans, _reduz, _mulaxi, gamaf, igamafd, gamafd, psi0, psi1, psi2 = v[:11]
    return {"prefixo": prefixo, "titulo": str(titulo).strip(), "grupo": GRUPOS[grupo] if 0 <= grupo < 3 else grupo,
            "gamaf": gamaf, "gamafd": gamafd if igamafd else None, "psi": [psi0, psi1, psi2], "numcasos": v[12]}


def prefixos_adicionais(cargas, primeiro: int = 1, faltas: int = 3) -> list[str]:
    """Prefixos dos casos adicionais: os que o TQS lista (`GetAdditionalCasesNumber`/`GetAadditionalCasePrefix`) e
    os «EST<k>» que a ponte cria (`Montador._caso`), procurados um a um até `faltas` seguidos sem caso. Rodada PB.2b
    (05/12/2026): com o edifício aberto pela API a lista do TQS veio vazia e os EST5/EST6 não voltaram (hipótese
    D-1118: a lista só enche com o arquivo de cargas carregado; a procura pelo prefixo não depende dela)."""
    vistos = []
    for i in range(_tenta(cargas.GetAdditionalCasesNumber, padrao=0) or 0):
        p = _tenta(cargas.GetAadditionalCasePrefix, i)
        if p and p not in vistos:
            vistos.append(p)
    k, seguidas = primeiro, 0
    while seguidas < faltas and k <= primeiro + 100:     # teto: se o TQS não marcar o prefixo indefinido (istat)
        p = f"EST{k}"
        v = _tenta(cargas.GetLoad, p)
        if v and len(v) > 13 and v[13] == 0:
            seguidas = 0
            if p not in vistos:
                vistos.append(p)
        elif k >= 5:                            # 1 a 4 são os casos fixos do TQS (D-1111): o 1º do usuário é o EST5
            seguidas += 1
        k += 1
    return vistos


def ler(ed, B) -> dict:
    """Os critérios do edifício aberto `ed` (TQSBuild.Building) num dicionário pronto para JSON."""
    mat = ed.materials
    variacoes = []
    for i in range(_tenta(lambda: mat.columnConcreteVariantions, padrao=0) or 0):
        s, ate = mat.GetColumnConcreteVariantion(i)
        variacoes.append([fck(s), int(ate)])
    fp = ed.floorsplan
    plantas = []
    for i in range(fp.floorsPlanNumber):
        plantas.append({"nome": fp.GetName(i), "pe_direito": fp.GetFloorHeight(i), "classe": fp.GetClass(i),
                        "repeticoes": _tenta(fp.GetRepetition, i, padrao=1) or 1,
                        "fck": fck(_tenta(mat.GetFloorPlanConcreteStrength, i)),
                        # sonda PB.6: o TQS só guarda PAX em planta marcada «contém elementos inclinados»
                        "elementos_inclinados": _tenta(lambda: fp.GetSlopedElements(i), padrao=None),
                        # PB.6 (D-1174): rebaixos dos pisos auxiliares (m), PAX k no índice k − 1 (TSTBUILD.PY)
                        "pisos_auxiliares": [_tenta(lambda k=k: fp.GetAuxiliaryFloorUnderneath(i, k))
                                             for k in range(_tenta(lambda: fp.GetAuxiliaryFloorsNumber(i),
                                                                   padrao=0) or 0)]})
    cov = ed.covers
    vento = ed.loads.windloads
    v0, s1, rug, s3, classe, ncasos = vento.GetWindLoadParametersNBR()
    casos_vento = []
    for i in range(ncasos):
        ca, ang, icti, cti = vento.GetWindLoadCase(i)
        exc = [list(vento.GetWindEccentricity(i, j))
               for j in range(_tenta(vento.GetWindEccentricityNumber, i, padrao=0) or 0)]
        casos_vento.append({"ca": ca, "angulo": ang, "cota_inicial": cti if icti else None, "excentricidades": exc})
    cargas = ed.loads
    casos = [c for c in (_caso(cargas, B.PREFIXOPERM), _caso(cargas, B.PREFIXOACID)) if c]
    for prefixo in prefixos_adicionais(cargas):
        c = _caso(cargas, prefixo)
        if c:
            c["adicional"] = True
            casos.append(c)
    empuxo = _caso(cargas, getattr(B, "PREFIXOEMPU", "EMPU"))              # PB.7 (D-1175): o caso EMPU (numcasos 1 = ligado)
    modelo = _tenta(lambda: ed.model.structuralModel)
    return {"formato": FORMATO, "versao": VERSAO, "unidades": {"cobrimento": "cm", "pe_direito": "m", "fck": "MPa"},
            "materiais": {"fck_vigas_lajes": fck(mat.beamConcreteStrength), "fck_pilares": fck(mat.columnConcreteStrength),
                          "variacoes_pilares": variacoes, "fck_fundacoes": fck(mat.foundationConcreteStrength),
                          "caa": CAA[mat.environmentalClass] if 0 <= mat.environmentalClass < 4 else None},
            "cobrimentos": {c: _tenta(lambda c=c: getattr(cov, c)) for c in COBRIMENTOS},
            "plantas": plantas,
            "vento": {"v0": v0, "s1": s1, "categoria": RUGOSIDADE.get(rug), "s3": s3,
                      "classe": CLASSE_VENTO[classe] if 0 <= classe < 3 else None, "casos": casos_vento},
            "desaprumo": {"casos": _tenta(lambda: cargas.outOfPlumbCases)},
            "modelo": {"estrutural": MODELO.get(modelo, modelo),
                       "segunda_ordem": {0: "gama_z", 1: "p_delta"}.get(_tenta(lambda: ed.model.secondOrderEfect))},
            "casos": casos, **({"caso_empuxo": empuxo} if empuxo else {})}


FUROS_ATRIBUTOS = ("insertionX", "insertionY", "width", "height", "recess", "format", "reference")


def ler_furos_viga(M, pasta, plantas: list[str]) -> list[dict]:
    """Furos de viga de cada planta (`ler_do_modelo`)."""
    return ler_do_modelo(M, pasta, plantas)["furos_viga"]


def _empuxos(M, f, nome: str) -> list[dict]:
    """PB.7 (D-1175): cargas de empuxo da planta (`TYPE_CAREMP`, `SoilPressureLoad`): pontos (cm) e plantas topo e base.
    Os valores não se leem (a classe `Load` do pacote tqs-3.0.23 não tem leitura)."""
    saida = []
    for i in range(f.iterator.GetNumObjects(M.TYPE_CAREMP)):
        e = f.iterator.GetObject(M.TYPE_CAREMP, i)
        if e is None:
            continue
        saida.append({"planta": nome, "inicio": [e.startPointX, e.startPointY], "fim": [e.endPointX, e.endPointY],
                      "topo": _tenta(lambda: e.topFloorName), "base": _tenta(lambda: e.baseFloorName)})
    return saida


def ler_do_modelo(M, pasta, plantas: list[str]) -> dict[str, list[dict]]:
    """Furos de viga e cargas de empuxo de cada planta do modelo do edifício já aberto pelo `TQSBuild` (pasta = a do
    edifício: o `OpenModel` sem a pasta atual nela dá access violation, rodada PB.4). Lê e fecha sem gravar."""
    import os
    aqui = str(Path(__file__).resolve().parent)
    if aqui not in sys.path:
        sys.path.insert(0, aqui)
    from montar_no_tqs import _corrigir_beam_opening
    _corrigir_beam_opening(M)               # a classe BeamOpening do tqs-3.0.23 dá TypeError no GetObject
    os.chdir(pasta)
    modelo = M.Model()
    try:
        aberto = modelo.file.OpenModel()
    except TypeError:                       # outra assinatura do pacote
        aberto = modelo.file.OpenModel(Path(pasta).name)
    if aberto not in (0, None):
        raise RuntimeError(f"o TQS não abriu o modelo de {pasta} ({aberto})")
    saida, empuxos = [], []
    try:
        for nome in dict.fromkeys(plantas):
            f = modelo.floors.GetFloor(nome)
            if f is None:
                continue
            empuxos += _tenta(_empuxos, M, f, nome, padrao=[]) or []
            for i in range(f.iterator.GetNumObjects(M.TYPE_FUROVIG)):
                furo = f.iterator.GetObject(M.TYPE_FUROVIG, i)
                if furo is None:
                    continue
                x, y, larg, alt, reb, fmt, ref = (getattr(furo, a) for a in FUROS_ATRIBUTOS)
                saida.append({"planta": nome, "x": x, "y": y, "largura": larg, "altura": alt, "rebaixo": reb,
                              "formato": int(fmt), "referencia": int(ref)})
    finally:
        modelo.file.Close()
    return {"furos_viga": saida, "empuxos": empuxos}


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    a.add_argument("nome")
    a.add_argument("--saida", default="")
    a.add_argument("--sem-furos", action="store_true", help="não abrir o modelo para ler os furos de viga")
    args = a.parse_args(argv)
    from TQS import TQSBuild as B                    # só na máquina do TQS
    padrao = PASTA_PADRAO / f"{args.nome}.json"
    saida = Path(args.saida).resolve() if args.saida else padrao   # antes: o pacote TQS muda a pasta atual (PB.1)
    saida.parent.mkdir(parents=True, exist_ok=True)
    ed = B.Building()
    ed.file.SuppressMessages(1)
    if ed.file.Open(args.nome) != 0:
        print(f"o TQS não abriu o edifício {args.nome}")
        return 1
    dados = ler(ed, B)
    if not args.sem_furos:
        from TQS import TQSModel as M
        raiz = B.BuildingRoot() or r"C:\TQS"
        dados.update(ler_do_modelo(M, Path(raiz).resolve() / args.nome, [p["nome"] for p in dados["plantas"]]))
        print(f"{len(dados['furos_viga'])} furo(s) de viga e {len(dados['empuxos'])} carga(s) de empuxo lido(s) do "
              "modelo")
    dados["edificio"] = args.nome
    dados["lido_em"] = datetime.now().strftime("%d/%m/%Y %H:%M")
    saida.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"gravado {saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
