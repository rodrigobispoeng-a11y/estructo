"""OBRA-3 R02 (09/12/2026, folha 016 «VIGAS PROTENDIDAS» da entrega): os cabos e a tabela de protensão das vigas
protendidas do TQS, lidos dos DXF que o TQS grava na pasta da planta (`PRO####E.DXF`, elevação dos cabos médios C1,
C2…, e `PRO####T.DXF`, tabela de protensão), pelo leitor do VigaCalc (`protensao_tqs.ler_cabos` e `ler_tabela`).

Cada cabo vai para a viga protendida da planta com a mesma altura e o comprimento mais perto (o cabo vai de face
externa a face externa dos apoios das pontas), em `Viga.protensao_tqs`: o cabo (perfil e ordenadas escritas pelo TQS,
ancoragens), a linha da tabela e o aço. O detalhe dos cabos e a tabela da prancha usam esses dados no lugar do cabo
calculado pelo Estructo (D-1339, hipótese: o cabo do TQS manda, como a armadura importada das vigas comuns). Sem Qt.
"""
from __future__ import annotations

import math
import tempfile
from dataclasses import asdict
from itertools import pairwise
from pathlib import Path

TOL_COMPRIMENTO = 0.60          # m: diferença máxima entre o cabo e o eixo da viga somado às meias larguras
TOL_ALTURA = 0.005              # m


def _comprimento_do_eixo(viga) -> float:
    pts = [tuple(p) for p in viga.pontos]
    return sum(math.dist(a, b) for a, b in pairwise(pts))


def _comprimento_do_cabo(cabo) -> float:
    xs = [x for anel in cabo.contorno for x, _y in anel] or [x for x, _y in cabo.perfil]
    return (max(xs) - min(xs)) / 100.0


def _alturas_do_cabo(cabo) -> set[float]:
    """As alturas (cm) que a elevação do TQS mostra: a do leitor e a distância entre duas linhas horizontais longas
    do contorno (D-1693: OBRA-9 R02, C1 com dente embaixo da ponta lido com h 125 para a VP201 19/85, linhas em
    10/40/125; C6 desenhado junto do C7, linhas em 20/40/80, para a V906 h 40)."""
    ys = sorted({round(a[1], 1) for anel in cabo.contorno for a, b in pairwise(anel)
                 if abs(a[1] - b[1]) < 0.01 and abs(a[0] - b[0]) >= 100.0})
    return {round(float(cabo.altura), 1)} | {round(b - a, 1) for i, a in enumerate(ys) for b in ys[i + 1:]}


def _mesmo_perfil(a, b, tol: float = 0.1) -> bool:
    """Dois cabos com o mesmo perfil (cm) e o mesmo comprimento."""
    return (len(a.perfil) == len(b.perfil) and abs(_comprimento_do_cabo(a) - _comprimento_do_cabo(b)) <= 0.01
            and all(abs(p[0] - q[0]) <= tol and abs(p[1] - q[1]) <= tol for p, q in zip(a.perfil, b.perfil)))


# D-1766 (OBRA-15, 10/12/2026): emparelhamento pela RPU do editor de lajes protendidas lançada sobre a viga
TOL_RPU_EIXO = 0.05             # m, além da meia largura da viga: o meio do eixo da RPU dentro da viga
TOL_DATA_DXF = 60.0             # s, entre o DWG e o DXF exportado dele (D-1767)
TOL_RPU_COMPRIMENTO = 0.30      # m, entre o cabo do PRO####E e a RPU (OBRA-15: até 0,1 m)
TOL_RPU_PERFIL = 2.0            # cm, maior diferença de ordenada entre o cabo do PRO####E e o perfil da RPU
                                # (OBRA-15: até 0,75 cm nos cabos certos, 3 cm ou mais nos trocados)


def _dist_ponto_poligonal(p, pts) -> float:
    melhor = math.inf
    for a, b in pairwise(pts):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
        melhor = min(melhor, math.dist(p, (a[0] + t * dx, a[1] + t * dy)))
    return melhor


def rpu_da_viga(viga, rpus):
    """A RPU lançada ao longo da viga: os pontos a 25, 50 e 75 % do eixo da RPU dentro da faixa da viga (meia largura
    mais `TOL_RPU_EIXO`) e o comprimento da RPU perto do eixo da viga. None se nenhuma (ou mais de uma) serve."""
    from estructo.modelo.protensao_lajes import comprimento
    from estructo.tqs.importar_rpus import _ponto_no_eixo
    pts = [tuple(p) for p in viga.pontos]
    if len(pts) < 2:
        return None
    alvo, meia = _comprimento_do_eixo(viga), float(viga.b) / 2 + TOL_RPU_EIXO
    achadas = [r for r in rpus if len(r.pontos) >= 2
               and abs(comprimento(r) - alvo) <= TOL_COMPRIMENTO + float(viga.b)
               and all(_dist_ponto_poligonal(_ponto_no_eixo(r.pontos, f), pts) <= meia for f in (0.25, 0.5, 0.75))]
    return achadas[0] if len(achadas) == 1 else None


def _z(perfil, x: float) -> float:
    if x <= perfil[0][0]:
        return perfil[0][1]
    for a, b in pairwise(perfil):
        if a[0] <= x <= b[0]:
            return a[1] if b[0] == a[0] else a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])
    return perfil[-1][1]


def diferenca_de_perfil(cabo, rpu) -> float:
    """Maior diferença de ordenada (cm) entre o cabo médio do PRO####E e o perfil da RPU, nas ordenadas que o TQS
    escreveu no cabo (os vértices do perfil do PRO####E, levados à mesma fração do comprimento da RPU), no sentido que
    dá a menor diferença (o TQS pode desenhar o cabo invertido). Entre os vértices o PRO####E é uma reta que corta a
    curva da RPU (OBRA-15 V803: 2,2 cm a meio caminho entre eixos), então só os vértices são comparados (D-1766)."""
    pc = [(float(x), float(z)) for x, z in cabo.perfil]
    pr = [(float(p[0]), float(p[1])) for p in rpu.perfil]
    if len(pc) < 2 or len(pr) < 2:
        return math.inf
    lc, lr = pc[-1][0] - pc[0][0], pr[-1][0] - pr[0][0]
    if lc <= 0:
        return math.inf
    fr = [(x - pc[0][0]) / lc for x, _ in pc]
    direto = max(abs(z - _z(pr, pr[0][0] + f * lr)) for f, (_, z) in zip(fr, pc))
    inverso = max(abs(z - _z(pr, pr[-1][0] - f * lr)) for f, (_, z) in zip(fr, pc))
    return min(direto, inverso)


def cabo_da_rpu(rpu, livres):
    """O cabo do PRO####E da RPU: mesmo número de cabos, comprimento a `TOL_RPU_COMPRIMENTO` e perfil a
    `TOL_RPU_PERFIL`; o de menor diferença de perfil. None se nenhum serve."""
    from estructo.modelo.protensao_lajes import comprimento
    serve = [(diferenca_de_perfil(c, rpu), c) for c in livres
             if int(c.quantidade) == int(rpu.numero_cabos)
             and abs(c.comprimento / 100.0 - comprimento(rpu)) <= TOL_RPU_COMPRIMENTO]
    serve = [(d, c) for d, c in serve if d <= TOL_RPU_PERFIL]
    return min(serve, key=lambda t: t[0])[1] if serve else None


def dados_do_cabo(cabo, linha, tabela, arquivo: str) -> dict:
    return {"arquivo": arquivo, "aco": tabela.aco, "tipo": tabela.tipo,
            "cabo": {"nome": cabo.nome, "quantidade": int(cabo.quantidade),
                     "perfil": [list(map(float, p)) for p in cabo.perfil],
                     "estacoes": [list(map(float, p)) for p in cabo.estacoes], "altura": float(cabo.altura),
                     "contorno": [[list(map(float, p)) for p in anel] for anel in cabo.contorno],
                     "ancoragem_inicio": cabo.ancoragem_inicio, "ancoragem_fim": cabo.ancoragem_fim,
                     "grupo": cabo.grupo},
            "linha": asdict(linha) if linha is not None else None}


def cabo_do_tqs(dados: dict):
    """O `CaboTQS` gravado em `Viga.protensao_tqs`."""
    from estructo.protensao.vigacalc.protensao_tqs import CaboTQS
    c = dados["cabo"]
    return CaboTQS(c["nome"], int(c["quantidade"]), [tuple(p) for p in c["perfil"]],
                   [tuple(p) for p in c["estacoes"]], float(c["altura"]),
                   [[tuple(p) for p in anel] for anel in c["contorno"]], c["ancoragem_inicio"], c["ancoragem_fim"],
                   c.get("grupo", ""))


def _tabela_ao_lado(elevacao: Path, ext: str) -> Path | None:
    """A tabela de protensão da elevação PRO####E: PRO####T, ou PROT-FOR####T (o nome da tabela na pasta da planta do
    Térreo da OBRA-15, D-1766); None se nenhuma."""
    n = elevacao.stem[3:-1]
    for nome in (f"PRO{n}T{ext}", f"PROT-FOR{n}T{ext}"):
        t = elevacao.with_name(nome)
        if t.exists():
            return t
    return None


def _dxf_do_dwg(dwg: Path, pasta: Path) -> Path:
    from estructo.tqs.dwg_para_dxf import converter
    return converter(dwg, pasta / (dwg.stem + ".DXF"))


def _dxf_desatualizado(dxf: Path) -> bool:
    """D-1767: há um DWG do mesmo desenho gravado depois do DXF (na mesma data, vale o DXF, como antes)."""
    dwg = dxf.with_suffix(".DWG")
    return dwg.exists() and dwg.stat().st_mtime > dxf.stat().st_mtime + TOL_DATA_DXF


def importar_cabos_das_vigas(edificio, pastas: dict[str, Path]) -> list[str]:
    """Na importação pela pasta do TQS (`pastas`: id do pavimento → pasta da planta)."""
    from estructo.modelo.elementos import viga_protendida
    from estructo.protensao.vigacalc import protensao_tqs as ptqs
    avisos: list[str] = []
    for pav in edificio.pavimentos:
        pasta = pastas.get(pav.id)
        protendidas = [v for v in pav.vigas if viga_protendida(v)]
        if pasta is None or not protendidas or not Path(pasta).is_dir():
            continue
        elevacoes = sorted(Path(pasta).glob("PRO[0-9][0-9][0-9][0-9]E.DXF"))
        temp = None
        # D-1767: o DXF é uma exportação à parte do DWG, que o TQS regrava a cada edição dos cabos; o DXF mais velho que
        # o DWG traz cabos de uma revisão anterior (OBRA-15, Cobertura: 6 cabos no DXF, 5 no DWG e na tabela atuais)
        velho = elevacoes[0] if elevacoes and _dxf_desatualizado(elevacoes[0]) else None
        if not elevacoes or velho is not None:
            # D-1693: sem o DXF exportado, o TQS só tem o DWG (OBRA-9 R02): converte para uma pasta temporária
            dwgs = ([velho.with_suffix(".DWG")] if velho is not None
                    else sorted(Path(pasta).glob("PRO[0-9][0-9][0-9][0-9]E.DWG")))
            if not dwgs:
                continue
            temp = tempfile.TemporaryDirectory(prefix="estructo-pro-")
            try:
                elevacoes = [_dxf_do_dwg(dwgs[0], Path(temp.name))]
                td = _tabela_ao_lado(dwgs[0], ".DWG")
                if td is not None:
                    _dxf_do_dwg(td, Path(temp.name))
            except Exception as erro:             # noqa: BLE001 (DWG ilegível: aviso, a planta segue)
                avisos.append(f"{pav.nome}: cabos das vigas protendidas do TQS não lidos ({dwgs[0].name}: "
                              f"{str(erro)[:120]})")
                temp.cleanup()
                continue
        if velho is not None:
            avisos.append(f"{pav.nome}: {velho.name} é mais antigo que o {velho.stem}.DWG; cabos lidos do DWG")
        e = elevacoes[0]
        t = _tabela_ao_lado(e, ".DXF") or e.with_name(e.stem[:-1] + "T.DXF")
        try:
            # D-1693: os TRANSVERSAIS do TQS também são cabos de vigas (OBRA-9 R02: V904–V907); os LONGITUDINAIS têm a
            # preferência, como antes
            cabos = ptqs.ler_cabos(e)
            tabela = ptqs.ler_tabela(t) if t.exists() else None
        except Exception as erro:                 # noqa: BLE001 (arquivo do TQS ilegível: aviso, a planta segue)
            avisos.append(f"{pav.nome}: cabos das vigas protendidas do TQS não lidos ({e.name}: {str(erro)[:120]})")
            continue
        finally:
            if temp is not None:
                temp.cleanup()
        if temp is not None:
            e = e.with_suffix(".DWG")             # o nome gravado na viga é o do arquivo do TQS
        livres = list(cabos)
        # D-1766: primeiro as vigas com RPU do editor de lajes protendidas por cima, pelo cabo igual ao da RPU; a viga
        # com RPU sem cabo igual no PRO fica com o cabo calculado (o PRO é anterior à RPU) e não entra no
        # emparelhamento por comprimento e altura, que troca cabos entre vigas de mesmo vão
        rpus = list(getattr(pav, "rpus", None) or [])
        escolhas: dict[str, object] = {}
        sem_cabo: set[str] = set()
        # os pares viga-cabo de menor diferença de perfil primeiro, para o par certo não perder o cabo para a viga
        # vizinha de nome anterior (OBRA-15 19/12/2026: V902/V903 e V908/V909 trocavam os cabos)
        com_rpu = [(v, r) for v in sorted(protendidas, key=lambda x: x.nome)
                   if (r := (rpu_da_viga(v, rpus) if rpus else None)) is not None]
        pares = sorted(((diferenca_de_perfil(c, r), i, j) for i, (v, r) in enumerate(com_rpu)
                        for j, c in enumerate(cabos) if cabo_da_rpu(r, [c]) is c), key=lambda t: t[:3])
        usados: set[int] = set()
        for _, i, j in pares:
            v = com_rpu[i][0]
            if v.id in escolhas or j in usados:
                continue
            usados.add(j)
            escolhas[v.id] = cabos[j]
            livres.remove(cabos[j])
        for v, r in com_rpu:
            if v.id not in escolhas:
                sem_cabo.add(v.id)
                if getattr(v, "armadura_tqs", None):      # tem cabos no TQS: não vira viga armada pela D-1542
                    v.armadura_tqs = {**v.armadura_tqs, "cabos_por_rpu": True}
                avisos.append(f"{pav.nome} {v.nome}: {r.nome} com {r.numero_cabos} cabo(s) sem cabo igual no {e.name} "
                              "(fica o cabo calculado; regerar a elevação dos cabos no TQS)")
        for v in sorted(protendidas, key=lambda x: x.nome):
            if v.id in sem_cabo:
                continue
            if v.id in escolhas:
                _gravar(v, escolhas[v.id], tabela, e, avisos, pav, ptqs)
                continue
            b = v.b
            # a altura do cabo do TQS é a maior da viga (V902 'VP102' da OBRA-3: 26/50 nos três primeiros trechos e
            # 26/30 nos outros; a elevação do TQS traz h = 50)
            alturas = {float(v.h)} | {float(s.get("h", v.h)) for s in (getattr(v, "secoes_trecho", None) or [])}
            alvo = _comprimento_do_eixo(v)
            def serve(c, alturas=alturas, alvo=alvo, b=b) -> bool:
                return (any(abs(a / 100.0 - h) <= TOL_ALTURA for h in alturas for a in _alturas_do_cabo(c))
                        and abs(_comprimento_do_cabo(c) - alvo) <= TOL_COMPRIMENTO + max(b, 0.0))

            cand = [c for c in livres if serve(c)]
            if not cand:
                # D-1693: cabo igual (mesmo perfil) a um que serve e já foi usado: o TQS desenha os cabos iguais um a
                # um e junta na tabela («C6 A C7», OBRA-9 R02 V906 = V907), e o contorno do segundo pode vir errado
                usados = [c for c in cabos if serve(c) and c not in livres]
                cand = [c for c in livres if any(_mesmo_perfil(c, u) for u in usados)]
            if not cand:
                avisos.append(f"{pav.nome} {v.nome}: viga protendida sem cabo no {e.name} (fica o cabo calculado)")
                continue
            c = min(cand, key=lambda x: (x.grupo == "TRANSVERSAIS",
                                         not any(abs(x.altura / 100.0 - h) <= TOL_ALTURA for h in alturas),
                                         abs(_comprimento_do_cabo(x) - alvo)))
            livres.remove(c)
            _gravar(v, c, tabela, e, avisos, pav, ptqs)
        avisos += _cabo_do_grupo(pav, protendidas, rpus)
    return avisos


def _cabo_do_grupo(pav, protendidas, rpus) -> list[str]:
    """D-1762: a viga igualada a outra (`igualado`, vigas iguais no TQS) sai no detalhe da primeira do grupo, com o cabo
    dela; a diferença entre esse cabo e a RPU da própria viga vai para o aviso quando passa de `TOL_RPU_PERFIL`."""
    avisos: list[str] = []
    por_id = {v.id: v for v in protendidas}
    for v in protendidas:
        cab = por_id.get(getattr(v, "igualado", "") or "")
        if cab is None or cab is v or not cab.protensao_tqs:
            continue
        v.protensao_tqs = dict(cab.protensao_tqs)
        msg = f"{pav.nome} {v.nome}: igualada à {cab.nome}, com o cabo {cab.protensao_tqs['cabo']['nome']} dela"
        r = rpu_da_viga(v, rpus) if rpus else None
        if r is not None:
            d = diferenca_de_perfil(cabo_do_tqs(cab.protensao_tqs), r)
            if d > TOL_RPU_PERFIL:
                msg += f" (o perfil difere {d:.1f} cm da {r.nome} desta viga; conferir a igualação no TQS)"
        avisos.append(msg)
    return avisos


def _gravar(v, c, tabela, e: Path, avisos: list[str], pav, ptqs) -> None:
    linha = None
    if tabela is not None:
        try:
            linha = tabela.cabo(c.nome)
        except (KeyError, ValueError):
            linha = None
    v.protensao_tqs = dados_do_cabo(c, linha, tabela or ptqs.TabelaProtensao("", "", []), e.name)
    avisos.append(f"{pav.nome} {v.nome}: cabo {c.nome} ({c.quantidade}X) do TQS ({e.name})")
