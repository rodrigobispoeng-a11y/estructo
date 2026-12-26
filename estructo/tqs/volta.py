"""PB.3 (T.13, ponte completa e sem perda): aplica ao edifício importado do TQS os critérios que o LDF não traz, lidos
pela API do TQS no `volta.json` (`tools/tqs_ponte/ler_do_tqs.py`). Sem Qt e sem o pacote `TQS`.

O que se aplica (o inverso da ida, `estructo.tqs.ida` e `montar_no_tqs.py`, PB.1):
- fck de vigas e lajes, de pilares (base e variações por piso, pisos contados a partir de 0 = a primeira planta,
  repetições incluídas: D-1114 confirmada na rodada PB.1) e de fundações; fck de cada planta quando difere;
- classe de agressividade (`environmentalClass` 0..3 = I..IV, D-1112) como CAA do edifício, sem as notas a/b;
- cobrimentos: só os que diferem do nominal da tabela 7.2 pela CAA lida viram cobrimento do usuário (mm);
- vento NBR 6123: V0, S1, categoria, classe, S3 e os casos (ângulo, Ca, cota inicial); os pares de casos do mesmo
  ângulo com excentricidade +e/−e (como a ida grava, D-367) voltam como um caso com a excentricidade do edifício;
- modelo estrutural IV ou VI;
- casos de carga adicionais do usuário: nome (título do TQS), natureza (grupo permanente/acidental) e ψ;
- PB.5b: furos horizontais de viga (o LDF não os traz; lidos do modelo, `TYPE_FUROVIG`), presos à viga da planta
  pelo ponto (o furo do TQS não guarda a viga), com a posição ao longo dela e a referência do TQS (D-1173).
O que o Estructo não guarda fica nos avisos (desaprumo, 2ª ordem, excentricidades diferentes por caso). As cargas dos casos
adicionais vêm do LDF, pelo número do caso no CARRPOR.DAT (D-3782).
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from estructo.modelo.casos_carga import CasoCarga
from estructo.modelo.vento import CasoVento

FORMATO = "estructo-volta-tqs"
# onde o `ler_do_tqs.py` grava e a importação procura, pelo nome da pasta do edifício do TQS (nunca na pasta do TQS)
PASTA_PADRAO = Path.home() / "Documents" / "Estructo" / "volta-tqs"


def arquivo_de(nome_edificio: str, pasta: Path | None = None) -> Path:
    return Path(pasta if pasta is not None else PASTA_PADRAO) / f"{nome_edificio}.json"


def ler(nome_edificio: str, pasta: Path | None = None, mais_novo_que: float | None = None,
        avisos: list[str] | None = None) -> dict | None:
    """O `volta.json` do edifício do TQS, se o `ler_do_tqs.py` já o gravou; None se não existe. Com `mais_novo_que`
    (data do arquivo mais recente do edifício no TQS, ex.: os LDF), um arquivo mais antigo é ignorado com aviso: os
    critérios podem ter mudado no TQS depois da leitura."""
    arq = arquivo_de(nome_edificio, pasta if pasta is not None else PASTA_PADRAO)
    if not arq.is_file():
        return None
    if mais_novo_que is not None and arq.stat().st_mtime < mais_novo_que - 1.0:
        if avisos is not None:
            avisos.append(f"critérios do TQS em {arq} são anteriores ao último processamento do edifício; ignorados "
                          f"(rode de novo tools/tqs_ponte/ler_do_tqs.py {nome_edificio})")
        return None
    return json.loads(arq.read_text(encoding="utf-8"))
TOL_COBRIMENTO = 0.05          # cm
TOL_FCK = 1e-6


def _norm(nome) -> str:
    return " ".join(str(nome or "").split()).casefold()


def _pisos(edificio, plantas: list[dict], avisos: list[str]) -> list:
    """Pavimento do Estructo de cada piso do TQS (pisos a partir de 0, de baixo para cima, repetições incluídas),
    numerados pela lista de plantas do próprio TQS (`volta.json`) e casados pelo nome; sem a lista, pelos pavimentos
    do Estructo. Planta sem par: None no piso, com aviso."""
    por_nome = {_norm(p.nome): p for p in edificio.pavimentos}
    if not plantas:
        pisos = []
        for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
            n = pav.repeticoes if isinstance(pav.repeticoes, int) and pav.repeticoes >= 1 else 1
            pisos += [pav] * n
        return pisos
    pisos, sem_par = [], []
    for pl in plantas:
        pav = por_nome.get(_norm(pl.get("nome")))
        if pav is None:
            sem_par.append(str(pl.get("nome")))
        n = int(pl.get("repeticoes") or 1)
        pisos += [pav] * max(n, 1)
        if pav is not None and n != pav.repeticoes:
            avisos.append(f"{pav.nome}: {n} repetição(ões) no TQS e {pav.repeticoes} no Estructo; o fck por piso "
                          "segue a numeração do TQS")
    if sem_par:
        avisos.append(f"plantas do TQS sem pavimento de mesmo nome no Estructo: {', '.join(sem_par)}; os critérios "
                      "delas (fck por piso e por planta) não foram aplicados")
    faltam = [p.nome for p in edificio.pavimentos if p not in pisos]
    if faltam:
        avisos.append(f"pavimentos sem planta de mesmo nome no TQS: {', '.join(faltam)}; ficam com o fck do edifício")
    return pisos


def _fck_do_piso(base: float, variacoes, piso: int) -> float:
    """A variação de menor «até o piso» que cobre o piso; sem nenhuma, a base (TQS: SetColumnConcreteVariantion)."""
    for f, ate in sorted(variacoes, key=lambda v: v[1]):
        if piso <= ate and f:
            return float(f)
    return float(base)


def _materiais(edificio, mat: dict, plantas: list[dict], avisos: list[str]) -> None:
    if mat.get("fck_vigas_lajes"):
        edificio.fck = float(mat["fck_vigas_lajes"])
    if mat.get("fck_fundacoes"):
        edificio.fck_fundacoes = float(mat["fck_fundacoes"])
    base = mat.get("fck_pilares")
    if base:
        edificio.fck_pilares = float(base)
        variacoes = mat.get("variacoes_pilares") or []
        por_pav: dict[str, list[float]] = {}
        for i, pav in enumerate(_pisos(edificio, plantas, avisos)):
            if pav is not None:
                por_pav.setdefault(pav.id, []).append(_fck_do_piso(base, variacoes, i))
        for pav in edificio.pavimentos:
            valores = por_pav.get(pav.id)
            if not valores:
                continue
            if len(set(valores)) > 1:
                avisos.append(f"{pav.nome}: pilares com fck {', '.join(f'C{v:g}' for v in valores)} nas repetições "
                              f"no TQS; fica C{valores[0]:g} (o da primeira)")
            pav.fck_pilares = None if abs(valores[0] - edificio.fck_pilares) < TOL_FCK else valores[0]
    por_nome = {_norm(p.get("nome")): p for p in plantas}
    for pav in edificio.pavimentos:
        f = (por_nome.get(_norm(pav.nome)) or {}).get("fck")
        if f:
            pav.fck = None if abs(float(f) - edificio.fck) < TOL_FCK else float(f)
    caa = mat.get("caa")
    if caa in ("I", "II", "III", "IV"):
        edificio.caa, edificio.caa_nota_a, edificio.caa_nota_b = caa, False, False


def _cobrimentos(edificio, cov: dict, avisos: list[str]) -> None:
    """Cobrimento do TQS (cm) → cobrimento do usuário (mm) só onde difere do nominal da CAA lida."""
    from estructo.tqs.ida import cobrimentos as nominais
    antes = dict(edificio.cobrimentos_usuario or {})
    edificio.cobrimentos_usuario = {}
    nominal = nominais(edificio)
    mapa = {"laje": ("slabLowerCover", "slabUpperCover"), "viga/pilar": ("beamCover", "columnCover"),
            "em contato com o solo": ("foundationCover", "beamAndSlabSoilCover"),
            "pilar junto à fundação": ("columnSoilCover",)}
    usuario = {}
    for el, campos in mapa.items():
        valores = [cov.get(c) for c in campos if cov.get(c) is not None]
        if not valores:
            if el in antes:
                usuario[el] = antes[el]
            continue
        if max(valores) - min(valores) > TOL_COBRIMENTO:
            avisos.append(f"cobrimento «{el}» diferente no TQS ({', '.join(f'{c} {cov.get(c):g}' for c in campos)} "
                          f"cm); fica o maior, {max(valores):g} cm")
        v = max(valores)
        if abs(v - nominal[el]) > TOL_COBRIMENTO:
            usuario[el] = round(v * 10.0, 3)
    edificio.cobrimentos_usuario = usuario
    # D-1214: o Estructo junta viga e pilar num cobrimento só (fica o maior); se o de vigas do TQS for outro, ele vai
    # para cada viga que ainda não tem cobrimento próprio (o RELGER/ESTRIB da importação, `cobrimentos_das_vigas`)
    viga = cov.get("beamCover")
    if viga is not None and float(viga) > 0:
        efetivo = nominais(edificio)["viga/pilar"]
        if abs(float(viga) - efetivo) > TOL_COBRIMENTO:
            for pav in edificio.pavimentos:
                for vg in pav.vigas:
                    if vg.cobrimento is None:
                        vg.cobrimento = round(float(viga) / 100.0, 6)


def _vento(edificio, v: dict, avisos: list[str]) -> None:
    casos = v.get("casos") or []
    if not v.get("v0") or not casos:
        avisos.append("TQS sem vento NBR 6123 (V0 ou casos); o vento do Estructo fica como estava")
        return
    vento = edificio.vento
    vento.v0, vento.s1, vento.s3 = float(v["v0"]), float(v.get("s1") or 1.0), float(v.get("s3") or 1.0)
    if v.get("categoria"):
        vento.categoria = v["categoria"]
    if v.get("classe"):
        vento.classe = v["classe"]
    por_angulo: dict[float, list[dict]] = {}
    for c in casos:
        por_angulo.setdefault(round(float(c["angulo"]), 6), []).append(c)
    novos, excs = [], set()
    for ang, grupo in por_angulo.items():
        c = grupo[0]
        if len({(round(g["ca"], 6), g.get("cota_inicial")) for g in grupo}) > 1:
            avisos.append(f"vento a {ang:g}°: casos do TQS com Ca ou cota diferentes; fica o primeiro")
        sinais = set()
        for g in grupo:
            for e in g.get("excentricidades") or []:
                excs.add(round(abs(float(e[3])), 4))
                sinais.add(1 if float(e[3]) > 0 else -1)
                if list(e[:3]) != [-1, -1, -1] or any(float(x) for x in e[4:]):
                    avisos.append(f"vento a {ang:g}°: excentricidade do TQS por piso/pilar ou com largura, força ou "
                                  "S2 impostos; no Estructo fica só a porcentagem em todos os pisos")
        if len(sinais) == 1:
            avisos.append(f"vento a {ang:g}°: só uma excentricidade no TQS; o Estructo considera +e e −e (D-367)")
        novos.append(CasoVento(math.radians(ang), ca=c["ca"], cota_inicial=c.get("cota_inicial")))
    vento.casos = novos
    if excs:
        if len(excs) > 1:
            avisos.append(f"vento: excentricidades diferentes no TQS ({', '.join(f'{x:g}' for x in sorted(excs))} %); "
                          f"fica a maior")
        vento.excentricidade = max(excs)
    else:
        vento.excentricidade = 0.0


def _casos(edificio, casos: list[dict], avisos: list[str]) -> None:
    existentes = {c.nome for c in edificio.casos_carga}
    # a ida grava o ψ do ACID do TQS no caso variável sem ψ próprio (montar_no_tqs.Montador._caso): igual = sem próprio
    psi_acid = next((tuple(float(x) for x in c.get("psi") or ()) for c in casos if c.get("prefixo") == "ACID"), None)
    for c in casos:
        if not c.get("adicional"):
            continue
        nome = c.get("titulo") or c.get("prefixo")
        if nome in existentes:
            continue
        if c.get("grupo") not in ("permanente", "acidental"):
            avisos.append(f"caso «{nome}» do TQS ({c.get('grupo')}) não tem natureza no Estructo; não criado")
            continue
        variavel = c["grupo"] == "acidental"
        psi = tuple(float(x) for x in c.get("psi") or ()) if variavel else None
        if psi is not None and psi_acid is not None and all(abs(a - b) < 1e-9 for a, b in zip(psi, psi_acid)):
            psi = None
        if len(nome) >= 30:
            avisos.append(f"caso «{nome}»: o TQS guarda 30 caracteres no título; confira se o nome foi cortado")
        edificio.casos_carga.append(CasoCarga(nome, "Variável" if variavel else "Permanente",
                                              psi=psi if psi and len(psi) == 3 else None))
        existentes.add(nome)
        avisos.append(f"caso «{nome}» do TQS criado só com o que a API leu: o CARRPOR.DAT não o traz e as "
                      "cargas dele no LDF não foram importadas (D-3782); confira")


def aplicar(edificio, volta: dict[str, Any]) -> list[str]:
    """Aplica o `volta.json` ao edifício (no lugar) e devolve os avisos."""
    if volta.get("formato") != FORMATO:
        raise ValueError(f"arquivo de volta do TQS com formato {volta.get('formato')!r}")
    avisos: list[str] = []
    if volta.get("lido_em"):
        avisos.append(f"critérios lidos do TQS em {volta['lido_em']}")
    _materiais(edificio, volta.get("materiais") or {}, volta.get("plantas") or [], avisos)
    _cobrimentos(edificio, volta.get("cobrimentos") or {}, avisos)
    _vento(edificio, volta.get("vento") or {}, avisos)
    modelo = (volta.get("modelo") or {}).get("estrutural")
    if modelo in ("IV", "VI"):
        edificio.modelo_estrutural = modelo
    elif modelo is not None:
        avisos.append(f"modelo estrutural {modelo} do TQS não existe no Estructo (só IV e VI); fica "
                      f"{edificio.modelo_estrutural}")
    segunda = (volta.get("modelo") or {}).get("segunda_ordem")
    if segunda:
        avisos.append(f"2ª ordem global no TQS por {'P-Δ' if segunda == 'p_delta' else 'γz'}: confira o critério "
                      "«p_delta_aplicar» do projeto")
    desaprumo = (volta.get("desaprumo") or {}).get("casos")
    if desaprumo is not None:
        avisos.append(f"desaprumo: {desaprumo} caso(s) no TQS; o Estructo calcula o desaprumo pela NBR 6118 (11.3.3.4)")
    _casos(edificio, volta.get("casos") or [], avisos)
    _pisos_auxiliares(edificio, volta.get("plantas") or [], avisos)
    if "furos_viga" in volta:
        _furos_viga(edificio, volta["furos_viga"], avisos)
    _empuxos(edificio, volta.get("empuxos") or [], avisos)
    return avisos


def _empuxos(edificio, empuxos: list[dict], avisos: list[str], criar: bool = False) -> None:
    """PB.7 (D-1175): a carga de empuxo sobre uma viga-cortina vinda de um muro do Estructo é o próprio empuxo dele.
    EMP.1 (D-2274, como o TQS): a carga solta (sem viga-cortina embaixo) é a `CargaEmpuxo` do Estructo. Com `criar`
    (importação do LDF, que traz as pressões) ela vira `CargaEmpuxo` na planta do topo, com a planta da base pelo nome;
    sem `criar` (volta pela API, que não devolve as pressões) a que já existe no Estructo nos mesmos pontos fica, e a
    outra vira aviso, com a planta e os pontos."""
    from estructo.modelo.elementos import CargaEmpuxo
    cortinas, por_nome = {}, {}
    for pav in edificio.pavimentos:
        cortinas[_norm(pav.nome)] = [v for v in pav.vigas if getattr(v, "simula_cortina", False)]
        por_nome[_norm(pav.nome)] = pav
    soltas = []
    for e in empuxos:
        a, b = (tuple(float(x) / 100.0 for x in e.get(k, (0.0, 0.0))) for k in ("inicio", "fim"))
        sobre = any(_sobre_a_viga(a, b, v) for v in cortinas.get(_norm(e.get("planta")), ()))
        if not sobre:
            soltas.append((e, a, b))
    if empuxos:
        avisos.append(f"{len(empuxos)} carga(s) de empuxo no TQS ({len(empuxos) - len(soltas)} sobre viga-cortina); a "
                      "sobre viga-cortina é o empuxo do muro do Estructo (D-1175)")
    for e, a, b in soltas:
        topo, base = por_nome.get(_norm(e.get("topo") or e.get("planta"))), por_nome.get(_norm(e.get("base")))
        val = e.get("valores")
        if topo is not None and any(_mesma_linha((a, b), c.pontos) for c in getattr(topo, "cargas_empuxo", ())):
            continue
        if criar and topo is not None and base is not None and val and base.cota < topo.cota:
            n = 1 + len(topo.cargas_empuxo)
            topo.cargas_empuxo.append(CargaEmpuxo([a, b], base.id, g_base=float(val[0]), g_topo=float(val[1]),
                                                  caso=int(e.get("caso") or 1), nome=f"EMP{n}"))
            avisos.append(f"{topo.nome}: carga de empuxo do TQS de {base.nome} a {topo.nome} lida como carga de empuxo "
                          f"EMP{n} ({float(val[0]):g} → {float(val[1]):g} kN/m², base → topo; D-2274)")
            continue
        txt = f", {val[0]:g} → {val[1]:g} kN/m² (base → topo)" if val else ""
        avisos.append(f"{e.get('planta')}: carga de empuxo do TQS de {e.get('base') or '?'} a {e.get('topo') or '?'}, "
                      f"({e['inicio'][0]:g}; {e['inicio'][1]:g}) → ({e['fim'][0]:g}; {e['fim'][1]:g}) cm{txt}, sem "
                      "viga-cortina embaixo: lance a carga de empuxo (ou o muro) no Estructo para levá-la")


def _mesma_linha(ab, pontos, tol: float = 0.01) -> bool:
    """EMP.1: a mesma linha (m), nos dois sentidos, a até `tol`."""
    if len(pontos) != 2:
        return False
    p, q = (tuple(map(float, x)) for x in pontos)
    a, b = ab
    perto = lambda u, v: abs(u[0] - v[0]) <= tol and abs(u[1] - v[1]) <= tol   # noqa: E731
    return (perto(a, p) and perto(b, q)) or (perto(a, q) and perto(b, p))


def _sobre_a_viga(a, b, viga) -> bool:
    """Os dois pontos (m) a até meia largura + 16 cm do eixo da viga (a ida afasta a linha de empuxo meia largura +
    15 cm para o lado do aterro, `montar_no_tqs.FOLGA_EMPUXO`)."""
    from estructo.geometria import poligonos as pg
    tol = float(viga.b) / 2.0 + 0.16
    return all(any(pg.distancia_ponto_segmento(p, q, r) <= tol for q, r in zip(viga.pontos, viga.pontos[1:]))
               for p in (a, b))


def _pisos_auxiliares(edificio, plantas: list[dict], avisos: list[str]) -> None:
    """PB.6 (D-1174): o desnível de cada nível auxiliar lido do TQS (`FloorsPlan.GetAuxiliaryFloorUnderneath`, m, lista
    de 0 a n − 1; o PAX k no índice k − 1, hipótese) troca o deduzido na importação (D-112: degraus dos lances ou meia
    altura). Só nos níveis que a planta usa; o que a planta usa e o TQS não lista fica deduzido, com aviso."""
    from estructo.modelo import NivelAuxiliar
    por_nome = {_norm(p.nome): p for p in edificio.pavimentos}
    for pl in plantas:
        lista = pl.get("pisos_auxiliares")
        pav = por_nome.get(_norm(pl.get("nome")))
        if lista is None or pav is None:
            continue
        usados = sorted({x.nivel_auxiliar for x in (*pav.vigas, *pav.lajes) if x.nivel_auxiliar > 0}
                        | {n.numero for n in pav.niveis_auxiliares})
        for k in usados:
            if k > len(lista):
                avisos.append(f"{pav.nome}: PAX {k} usado e não listado nos pisos auxiliares do TQS; fica o desnível "
                              "deduzido (D-112)")
                continue
            nivel = next((n for n in pav.niveis_auxiliares if n.numero == k), None)
            if nivel is None:
                pav.niveis_auxiliares.append(NivelAuxiliar(k, float(lista[k - 1]), f"PAX {k}"))
            elif abs(nivel.desnivel - float(lista[k - 1])) > 1e-4:
                avisos.append(f"{pav.nome}: desnível do PAX {k} do TQS, {float(lista[k - 1]):.3f} m (deduzido "
                              f"{nivel.desnivel:.3f} m)")
                nivel.desnivel = float(lista[k - 1])


FORMATO_FURO_TQS = {0: "Retangular", 1: "Circular"}              # BeamOpening.format
REFERENCIA_FURO_TQS = {0: "Topo", 1: "Eixo", 2: "Base"}          # BEAMOPENINGREFERENCE_TOPO/EIXO/BASE
TOL_FURO_CM = 1.0


def _na_viga(viga, ponto_m) -> tuple[float, float] | None:
    """(distância ao eixo do centroide, posição ao longo da linha lançada), em m, do ponto em planta; None fora dela."""
    from estructo.geometria import solidos
    eixo = solidos.eixo_no_centroide(viga.pontos, viga.b, viga.alinhamento, viga.excentricidade)
    melhor, acum = None, 0.0
    for (p0, p1), (q0, q1) in zip(zip(eixo, eixo[1:]), zip(viga.pontos, viga.pontos[1:])):
        L = math.dist(p0, p1)
        if L <= 0:
            continue
        u = ((ponto_m[0] - p0[0]) * (p1[0] - p0[0]) + (ponto_m[1] - p0[1]) * (p1[1] - p0[1])) / (L * L)
        if -1e-9 <= u <= 1 + 1e-9:
            u = min(1.0, max(0.0, u))
            d = math.dist(ponto_m, (p0[0] + u * (p1[0] - p0[0]), p0[1] + u * (p1[1] - p0[1])))
            if melhor is None or d < melhor[0]:
                melhor = (d, acum + u * math.dist(q0, q1))
        acum += math.dist(q0, q1)
    return melhor


def _furos_viga(edificio, furos: list[dict], avisos: list[str]) -> None:
    """PB.5b (D-1173): cada furo do TQS (cm) vira `FuroViga` da viga cujo eixo do centroide passa pelo ponto (a até
    b/2 + 1 cm), com a posição medida na linha lançada. Referência e distância como o TQS guarda: Topo = rebaixo do
    topo da viga ao topo do furo (a ida manda sempre assim); Eixo e Base, hipótese D-1173, o rebaixo vale a distância
    do Estructo na mesma referência. O furo circular tem altura = diâmetro."""
    from estructo.modelo.elementos import FuroViga
    pavs: dict[str, list] = {}
    for pav in edificio.pavimentos:
        pavs.setdefault(_norm(pav.nome), []).append(pav)
    for f in furos:
        alvo = pavs.get(_norm(f.get("planta")))
        ponto = (f["x"] / 100.0, f["y"] / 100.0)
        if not alvo:
            avisos.append(f"furo de viga em ({f['x']:g}; {f['y']:g}) cm na planta {f.get('planta')} sem par no "
                          "Estructo; fica fora")
            continue
        for pav in alvo:
            achados = [(r[0], r[1], v) for v in pav.vigas if (r := _na_viga(v, ponto)) is not None
                       and r[0] <= v.b / 2 + TOL_FURO_CM / 100.0]
            if not achados:
                avisos.append(f"{pav.nome}: furo de viga em ({f['x']:g}; {f['y']:g}) cm fora das vigas; fica fora")
                continue
            _d, pos, viga = min(achados, key=lambda r: r[0])
            formato = FORMATO_FURO_TQS.get(f.get("formato"), "Retangular")
            largura = f["largura"] / 100.0
            altura = largura if formato == "Circular" else f["altura"] / 100.0
            nomes = {x.nome for x in pav.furos_viga}
            k = 1
            while f"F{k}" in nomes:
                k += 1
            pav.furos_viga.append(FuroViga(f"F{k}", viga_id=viga.id, posicao=round(pos, 6), formato=formato,
                                           largura=largura, altura=altura,
                                           referencia=REFERENCIA_FURO_TQS.get(f.get("referencia"), "Topo"),
                                           distancia=f.get("rebaixo", 0.0) / 100.0))
    edificio.furos_viga_do_tqs = True
