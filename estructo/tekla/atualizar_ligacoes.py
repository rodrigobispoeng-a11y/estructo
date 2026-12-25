"""As chapas, os parafusos e as soldas no «Atualizar pelo Tekla» (TK.5, D-3331). Sem Qt.

A peça solta muda como as outras. A que uma ligação do Estructo criou não muda sozinha: ela sai dos parâmetros da ligação, e a mudança feita no
Tekla é só listada. O que foi feito no Tekla entra solto, preso aos elementos daqui.
"""
from __future__ import annotations

import copy
import math

import numpy as np
from shapely.geometry import Polygon

from estructo.modelo import comandos as cmd
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.tekla import ligacoes as lt
from estructo.tekla.casar import mudou_no_tekla
from estructo.tekla.marca import iguais
from estructo.tekla.vinculo import chave_da_peca

TOL = 0.0015              # m
CAMPOS = {"ChapaMetalica": "chapas_metalicas", "ParafusosMetalicos": "parafusos_metalicos", "SoldaMetalica": "soldas_metalicas"}
ROTULO = {"ChapaMetalica": "chapa", "ParafusosMetalicos": "parafusos", "SoldaMetalica": "solda"}
MUDA = {"ChapaMetalica": ("origem", "u", "v", "contorno", "espessura", "aco", "furos", "posicao"),
        "ParafusosMetalicos": ("lugares", "direcao", "diametro", "classe", "embutimento"), "SoldaMetalica": ("uniao", "tipo", "perna", "lados", "eletrodo")}


def comparar(plano, envio: dict) -> None:
    """`envio`: o de agora, com o catálogo do Tekla do usuário."""
    from estructo.tekla.atualizar import _Item
    aqui = {(t, x.id): x for t, campo in CAMPOS.items() for x in getattr(plano.e, campo)}
    marcas = {d["id"]: d["marca"] for k in ("parafusos", "soldas") for d in envio.get(k, ())}
    daqui = {(t, i): x for t, i, x, _p in _lidos(plano.daqui)}
    vistos, trazidos = set(), {}                                           # id lido → id daqui
    for tipo, ident, x, origem in _lidos(plano.tekla):
        meu = aqui.get((tipo, ident))
        if meu is None:
            vinculo = next((chave_da_peca(i)[0] for d in origem for i in d.get("vinculo") or ()), "")
            meu, ident = aqui.get((tipo, vinculo)), vinculo or ident
        if meu is None and ident:                                          # enviado ou trazido antes, e apagado aqui
            plano.linhas.append(("Só no Tekla", f"{ROTULO[tipo]} {x.nome}: apagado aqui depois de ligado ao Tekla, e continua lá; não volta"))
            continue
        if meu is None:
            meu = next((y for (t, _i), y in aqui.items() if t == tipo and (t, y.id) not in vistos and _mesmo(tipo, y, x, plano, trazidos)), None)
        if meu is None:
            _criar(plano, tipo, x, origem, trazidos, _Item)
            continue
        vistos.add((tipo, meu.id))
        trazidos[x.id] = meu.id
        if tipo == "ChapaMetalica":
            plano.juntas.append((_Item(tipo, meu, None, (meu.id, ""), []), [_Item(tipo, x, None, None, plano.tekla.origem[x.id])]))
        a = daqui.get((tipo, meu.id))
        if a is None or not _mudou(tipo, a, x, origem):
            continue
        macro = lm.da_peca(plano.e, meu.id)
        nome = f"{ROTULO[tipo]} {meu.nome}"
        if macro is not None:
            plano.linhas.append(("Não veio", f"{nome}: mudou no Tekla, e aqui sai da ligação {macro.nome}; mude os parâmetros dela se for o caso"))
        elif _mudou_aqui(tipo, origem, plano, marcas):
            plano.conflitos += 1
            plano.linhas.append(("Conflito", f"{nome}: mudou no Tekla e também no Estructo depois do envio; fica o do Estructo"))
        else:
            _mudar(plano, tipo, meu, a, x, nome)
    _ausentes(plano, aqui, vistos)


def _lidos(r):
    """(tipo, id gravado do elemento, objeto, o que o Tekla tem dele)."""
    for x in r.e.chapas_metalicas:
        dados = [p.dados for p in r.origem[x.id]]
        yield "ChapaMetalica", chave_da_peca(dados[0].get("id"))[0], x, dados
    for tipo, campo in list(CAMPOS.items())[1:]:
        for x in getattr(r.e, campo):
            dados = r.grupos.get(x.id) or [p.dados for p in r.origem.get(x.id, ())]
            yield tipo, chave_da_peca(dados[0].get("id"))[0], x, dados


# --- iguais ou não ------------------------------------------------------------------------------------------------------
def mesma_chapa(a: ps.ChapaMetalica, b: ps.ChapaMetalica) -> bool:
    (pa, ta), (pb, tb) = ((np.array([x.ponto(*q, sum(x.faixa) / 2) for q in x.contorno]), x.espessura) for x in (a, b))
    if abs(ta - tb) > 0.11 or abs(float(np.dot(a.normal, b.normal))) < 0.99999:
        return False
    q = np.array([a.no_plano(p) for p in pb])
    if np.abs(q[:, 2] - sum(a.faixa) / 2).max() > TOL:
        return False
    return Polygon(a.contorno).exterior.hausdorff_distance(Polygon(q[:, :2]).exterior) < TOL


def _mesmos_furos(a, b) -> bool:
    q = [(*a.no_plano(b.ponto(x, y))[:2], d) for x, y, d in b.furos]
    return len(a.furos) == len(q) and all(any(math.dist(f[:2], g[:2]) < TOL and abs(f[2] - g[2]) < 0.6 for g in q) for f in a.furos)


def _em_dados(g: ps.ParafusosMetalicos) -> dict:
    return {"pontos": [[1000.0 * c for c in q] for q in g.lugares], "direcao": g.direcao}


def _mudou(tipo: str, a, b, origem) -> bool:
    """`a`: o que o Tekla devolveria se tudo estivesse como aqui; `b`: o que ele devolveu."""
    if tipo == "ChapaMetalica":
        gravada = origem[0].get("base")
        if gravada and origem[0].get("id") and not mudou_no_tekla(origem[0]):
            return False
        return not mesma_chapa(a, b) or not _mesmos_furos(a, b) or a.aco != b.aco
    if tipo == "ParafusosMetalicos" and "resumo" in origem[0]:
        if any(d.get("resumo") for d in origem):
            return any(lt.mudou_no_tekla(d) for d in origem)
        return not lt.mesmos_parafusos(_em_dados(a), _em_dados(b)) or a.diametro != b.diametro
    if tipo == "ParafusosMetalicos":
        return any(mudou_no_tekla(d) for d in origem) or len(a.lugares) != len(b.lugares)
    return any(lt.mudou_no_tekla(d) for d in origem)


def _mudou_aqui(tipo: str, origem, plano, marcas) -> bool:
    if tipo == "SoldaMetalica" or tipo == "ParafusosMetalicos" and "resumo" in origem[0]:
        return any(d.get("id") and marcas.get(d["id"]) != d.get("marca") for d in origem)
    return any(d.get("id") and d.get("base") and not (d["id"] in plano.agora and iguais(plano.agora[d["id"]]["base"], d["base"])) for d in origem)


def _mesmo(tipo: str, meu, x, plano, trazidos) -> bool:
    """O que foi feito no Tekla e já entrou antes: pelo lugar."""
    if tipo == "ChapaMetalica":
        return mesma_chapa(meu, x)
    if tipo == "ParafusosMetalicos":
        return meu.chumbador == x.chumbador and lt.mesmos_parafusos(_em_dados(meu), _em_dados(x))
    ids = _presos(plano, x, trazidos)
    return ids is not None and set(ids) <= set(meu.ids)


def _presos(plano, s: ps.SoldaMetalica, trazidos) -> list[str] | None:
    """Os elementos daqui que a solda lida une; None se algum não está aqui."""
    ids = [trazidos.get(i) or plano.daqui_do_lido(i) for i in s.ids]
    return ids if all(ids) else None


# --- as alterações ------------------------------------------------------------------------------------------------------
def _mudar(plano, tipo: str, meu, a, x, nome: str) -> None:
    """`a`: o que o Tekla devolveria se tudo estivesse como aqui."""
    depois = copy.deepcopy(meu)
    mudou = []
    if tipo == "ChapaMetalica":
        if not mesma_chapa(meu, x):
            mudou += ["origem", "u", "v", "contorno", "espessura", "posicao", "furos"]
        elif not _mesmos_furos(meu, x):
            depois.furos = [(*(round(c, 6) for c in meu.no_plano(x.ponto(a, b))[:2]), d) for a, b, d in x.furos]
        if x.aco != meu.aco:
            mudou.append("aco")
    else:
        mudou = [c for c in MUDA[tipo] if getattr(meu, c) != getattr(x, c)]
        if tipo == "SoldaMetalica" and meu.uniao == ps.COMPOSTA and x.uniao == ps.FABRICA:
            mudou = [c for c in mudou if c != "uniao"]                     # a solda do Tekla não diz que a peça é composta
    if tipo == "ParafusosMetalicos" and meu.chumbador:
        # a leitura não separa a ponta de cima, a chapa e o graute do embutimento: o chumbador daqui guarda os seus, e vem o quanto a barra mudou
        eram, sao = (sorted(r.hastes[q.id], key=lambda h: h[0]) for r, q in ((plano.daqui, a), (plano.tekla, x)))
        if len(eram) != len(meu.lugares):
            plano.linhas.append(("Não veio", f"{nome}: está repetido em mais de um pavimento; mude aqui"))
            return
        (de, wa, ca), (_p, wx, cx) = ((np.array(h[1]), *_eixo(h)) for h in (eram[0], sao[0]))
        fora = float((np.array(min(meu.lugares, key=lambda q: np.linalg.norm(np.cross(np.array(q) - de, wa)))) - de) @ wa)
        depois.lugares = [tuple(round(float(c), 6) for c in np.array(h[1]) + fora * wx) for h in sao]
        depois.embutimento = round(meu.embutimento + 1000.0 * (cx - ca), 1)
        if float(wa @ wx) < 0.99999:
            depois.direcao = tuple(round(float(c), 9) + 0.0 for c in wx)
        mudou = [c for c in ("diametro", "classe") if getattr(x, c) != getattr(a, c)]
    for c in mudou:
        setattr(depois, c, copy.deepcopy(getattr(x, c)))
    if depois == meu:
        plano.linhas.append(("Não veio", f"{nome}: mudou no Tekla numa coisa que não se guarda aqui; confira lá"))
        return
    if list(ps.validar(depois, "")):
        plano.linhas.append(("Não veio", f"{nome}: a forma que ela tem no Tekla não se faz aqui"))
        return
    plano.alterados[meu.id] = cmd.Entrada(meu.id, tipo, "", antes=copy.deepcopy(meu), depois=depois)
    de, para = (_texto(tipo, q) for q in (meu, depois))
    plano.linhas.append(("Muda", f"{nome}: {de} → {para}" if de != para else f"{nome}: posição"))


def _texto(tipo: str, x) -> str:
    if tipo == "ChapaMetalica":
        return f"{x.descricao} mm, {x.aco}, {len(x.furos)} furo(s)"
    if tipo == "ParafusosMetalicos":
        return f"{len(x.lugares)} × {x.diametro} {x.classe}" + (f", embutimento {x.embutimento:g} mm" if x.chumbador else "")
    return f"{x.tipo.lower()}, perna {x.perna:g} mm, {x.lados.lower()}, {x.uniao.lower()}, {x.eletrodo}"


def _eixo(haste) -> tuple[np.ndarray, float]:
    """(direção, comprimento) da barra do chumbador."""
    v = np.array(haste[2]) - np.array(haste[1])
    c = float(np.linalg.norm(v))
    return v / c, c


def _criar(plano, tipo: str, x, origem, trazidos, item) -> None:
    novo = copy.deepcopy(x)
    if tipo == "SoldaMetalica":
        ids = _presos(plano, x, trazidos)
        if ids is None or len(set(ids)) != len(ids):
            plano.linhas.append(("Não veio", f"solda {x.nome}: une uma peça que não está aqui"))
            return
        novo.principal, novo.secundarias = ids[0], ids[1:]
    campo = CAMPOS[tipo]
    usados = {q.nome for q in getattr(plano.e, campo)} | {c.objeto.nome for c in plano.criados if c.tipo == tipo}
    k = 1
    while novo.nome in usados:
        novo.nome, k = f"{ps.PREFIXOS[campo]}{k}", k + 1
    trazidos[x.id] = novo.id
    if tipo == "ChapaMetalica":
        plano.nascidos.append((item(tipo, x, None, None, plano.tekla.origem[x.id]), novo.id, ""))
    ja = sum(c.tipo == tipo for c in plano.criados)
    plano.criados.append(cmd.Entrada(novo.id, tipo, "", len(getattr(plano.e, campo)) + ja, novo))
    plano.linhas.append(("Cria", f"{ROTULO[tipo]} {novo.nome}"))


def _ausentes(plano, aqui, vistos) -> None:
    faltam = {k: x for k, x in aqui.items() if k not in vistos}
    apagadas = {}
    for (tipo, ident), x in faltam.items():
        if tipo != "ChapaMetalica" or not any(g not in plano.no_modelo for g in plano.guids.get(ident, ())):
            continue
        macro = lm.da_peca(plano.e, ident)
        apagadas[tipo, ident] = x
        if macro is not None:
            plano.linhas.append(("Não veio", f"chapa {x.nome}: apagada no Tekla, e aqui é da ligação {macro.nome}; apague ou mude a ligação se for o caso"))
        else:
            plano.apagados.append((ident, f"chapa {x.nome}"))
    nomes = sorted(x.nome for k, x in faltam.items() if k not in apagadas and k[0] != "SoldaMetalica")
    if nomes:
        mais = f" e mais {len(nomes) - 20}" if len(nomes) > 20 else ""
        plano.linhas.append(("Não estão no Tekla", f"{', '.join(nomes[:20])}{mais}. São novos aqui, ou foram apagados lá; ficam como estão"))
