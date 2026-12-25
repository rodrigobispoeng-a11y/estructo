"""As chapas, os parafusos e as soldas no «Atualizar pelo Tekla» (TK.5, D-3331). Sem Qt.

A peça solta muda como as outras. A que uma ligação do Estructo criou não muda sozinha: ela sai dos parâmetros da ligação, e a mudança feita no
Tekla é só listada, a não ser na ligação que é um componente do Tekla (`atualizar_componentes`). O que foi feito no Tekla entra solto, preso aos
elementos daqui.
"""
from __future__ import annotations

import copy
import math

import numpy as np
from shapely.geometry import Point, Polygon

from estructo.modelo import comandos as cmd
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.tekla import atualizar_componentes
from estructo.tekla import ligacoes as lt
from estructo.tekla.casar import mudou_no_tekla
from estructo.tekla.ligacoes import NA_ESPESSURA, TOL, mesma_chapa, mesmos_furos
from estructo.tekla.marca import iguais, marca
from estructo.tekla.vinculo import chave_da_peca

CAMPOS = {"ChapaMetalica": "chapas_metalicas", "ParafusosMetalicos": "parafusos_metalicos", "SoldaMetalica": "soldas_metalicas"}
ROTULO = {"ChapaMetalica": "chapa", "ParafusosMetalicos": "parafusos", "SoldaMetalica": "solda"}
FORA_DA_CHAPA = 0.15      # m: do lugar do chumbador ao meio da chapa que ele prende
MUDA = {"ChapaMetalica": ("origem", "u", "v", "contorno", "espessura", "aco", "furos", "posicao"),
        "ParafusosMetalicos": ("lugares", "direcao", "diametro", "classe", "embutimento"), "SoldaMetalica": ("uniao", "tipo", "perna", "lados", "eletrodo")}


def comparar(plano, envio: dict) -> None:
    """`envio`: o de agora, com o catálogo do Tekla do usuário."""
    from estructo.tekla.atualizar import _Item
    aqui = {(t, x.id): x for t, campo in CAMPOS.items() for x in getattr(plano.e, campo)}
    marcas = {d["id"]: d["marca"] for k in ("parafusos", "soldas") for d in envio.get(k, ())}
    daqui = {(t, i): x for t, i, x, _p in _lidos(plano.daqui)}
    vistos, trazidos = set(), {}                                           # id lido → id daqui
    delas = _componentes(plano, aqui, daqui, vistos, trazidos)             # id lido → o componente que é uma ligação daqui
    for tipo, ident, x, origem in _lidos(plano.tekla):
        par = delas.get(x.id)
        if par is not None and _segue_a_ligacao(plano, par, tipo, x):
            continue
        meu = aqui.get((tipo, ident))
        if meu is None:
            vinculo = next((chave_da_peca(i)[0] for d in origem for i in d.get("vinculo") or ()), "")
            meu, ident = aqui.get((tipo, vinculo)), vinculo or ident
        if meu is not None and par is not None and lm.da_peca(plano.e, meu.id) is par.ligacao:
            if par.nova is None:
                continue
            meu, ident = None, ""                                          # deixa de ser da ligação, que muda, e fica solta aqui
        if meu is None and ident:                                          # enviado ou trazido antes, e apagado aqui
            plano.linhas.append(("Só no Tekla", f"{ROTULO[tipo]} {x.nome}: apagado aqui depois de ligado ao Tekla, e continua lá; não volta"))
            continue
        if meu is None:
            meu = next((y for (t, _i), y in aqui.items() if t == tipo and (t, y.id) not in vistos and _mesmo(tipo, y, x, plano, trazidos)), None)
        if meu is None:
            _criar(plano, tipo, x, origem, trazidos, _Item)
            if par is not None and x.id in trazidos:
                par.criados.append(trazidos[x.id])
            continue
        vistos.add((tipo, meu.id))
        trazidos[x.id] = meu.id
        if tipo == "ChapaMetalica":
            plano.juntas.append((_Item(tipo, meu, None, (meu.id, ""), []), [_Item(tipo, x, None, None, plano.tekla.origem[x.id])]))
        a = daqui.get((tipo, meu.id))
        macro = lm.da_peca(plano.e, meu.id)
        if a is None or not (_mudou(tipo, a, x, origem, macro is not None) or _chapa_andou(plano, meu)):
            continue
        nome = f"{ROTULO[tipo]} {meu.nome}"
        if macro is not None:
            plano.linhas.append(("Não veio", f"{nome}: mudou no Tekla, e aqui sai da ligação {macro.nome}; mude os parâmetros dela se for o caso"))
        elif _mudou_aqui(tipo, origem, plano, marcas):
            # a mudança de lá já foi aceita aqui
            if _ja_esta(plano, tipo, a, x):
                continue
            plano.conflitos += 1
            plano.linhas.append(("Conflito", f"{nome}: mudou no Tekla e também no Estructo depois do envio; fica o do Estructo"))
        else:
            _mudar(plano, tipo, meu, a, x, nome)
    _ausentes(plano, aqui, vistos)
    _dos_componentes(plano, trazidos)


def _componentes(plano, aqui, daqui, vistos, trazidos) -> dict:
    plano.componentes = atualizar_componentes.parear(plano)
    lidas = {x.id: (tipo, x, origem) for tipo, _i, x, origem in _lidos(plano.tekla)}
    delas = {}
    for par in plano.componentes:
        delas.update((i, par) for i in par.todas)
        meu, x = par.ligacao, par.lido.ligacao
        if meu is not None:
            vistos |= {k for k in aqui if k[1] in meu.criadas.values()}
        chapas = par.lido.feito.chapas
        mesmo_tipo = x is not None and meu is not None and x.tipo == meu.tipo
        if mesmo_tipo:
            trazidos.update((i, meu.criadas[k]) for k, i in x.criadas.items() if k in meu.criadas)
        mesmas = mesmo_tipo and x.criadas.keys() == meu.criadas.keys() and all(
            (a := daqui.get((lidas[i][0], meu.criadas[k]))) is not None and not _mudou(lidas[i][0], a, *lidas[i][1:], True) for k, i in x.criadas.items())
        paradas = bool(chapas) and all(d.get("vinculo") and d.get("base") and iguais(marca(d), d["base"]) for q in chapas for d in lidas[q.id][2])
        atualizar_componentes.comparar(plano, par, mesmas or paradas)
        vistos |= {("ChapaMetalica", i) for i in par.adotadas.values()}
        trazidos.update((x.criadas[k], i) for k, i in par.adotadas.items())
    return delas


def _segue_a_ligacao(plano, par, tipo: str, x) -> bool:
    """A peça do componente que não se compara sozinha: a da ligação e, quando ela fica como estava, todas menos as que já estão soltas aqui."""
    if par.ligacao is not None and x.id in par.ids and (par.nova is not None or par.igualada):
        return True
    if par.ligacao is not None and (par.nova is not None or par.igualada):
        return False
    return tipo != "ChapaMetalica" or not atualizar_componentes.soltas(plano, x)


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
def _em_dados(g: ps.ParafusosMetalicos) -> dict:
    return {"pontos": [[1000.0 * c for c in q] for q in g.lugares], "direcao": g.direcao}


def _mudou(tipo: str, a, b, origem, da_ligacao: bool = False) -> bool:
    """`a`: o que o Tekla devolveria se tudo estivesse como aqui; `b`: o que ele devolveu."""
    if tipo == "ChapaMetalica":
        gravada = origem[0].get("base")
        if gravada and origem[0].get("id") and not mudou_no_tekla(origem[0]):
            return False
        return not mesma_chapa(a, b, NA_ESPESSURA if da_ligacao else TOL) or not mesmos_furos(a, b) or a.aco != b.aco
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
        elif not mesmos_furos(meu, x):
            depois.furos = [(*(round(c, 6) for c in meu.no_plano(x.ponto(a, b))[:2]), d) for a, b, d in x.furos]
        if x.aco != meu.aco:
            mudou.append("aco")
    else:
        mudou = [c for c in MUDA[tipo] if getattr(meu, c) != getattr(x, c)]
        if tipo == "SoldaMetalica" and meu.uniao == ps.COMPOSTA and x.uniao == ps.FABRICA:
            mudou = [c for c in mudou if c != "uniao"]                     # a solda do Tekla não diz que a peça é composta
    if tipo == "ParafusosMetalicos" and meu.chumbador:
        novo = _chumbador(plano, meu, a, x)
        if isinstance(novo, str):
            plano.linhas.append(("Não veio", f"{nome}: {novo}"))
            return
        depois.lugares, depois.direcao, depois.embutimento = novo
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


def _ja_esta(plano, tipo: str, a, x) -> bool:
    if tipo == "ChapaMetalica":
        return False                                                       # `_mudou` já comparou
    if any(getattr(a, c) != getattr(x, c) for c in MUDA[tipo] if c not in ("lugares", "direcao", "embutimento")):
        return False
    if tipo == "SoldaMetalica":
        return True
    if not a.chumbador:
        return lt.mesmos_parafusos(_em_dados(a), _em_dados(x))
    novo = _chumbador(plano, a, a, x)
    return not isinstance(novo, str) and len(novo[0]) == len(a.lugares) and abs(novo[2] - a.embutimento) < 1000.0 * TOL and (
        float(np.dot(novo[1], a.direcao)) > 0.99999 and all(math.dist(p, q) < TOL for p, q in zip(novo[0], a.lugares)))


def _hastes(r, g) -> list[tuple[np.ndarray, np.ndarray]]:
    """(ponta de cima, fundo) de cada barra do grupo, na ordem dos ids."""
    return [(np.array(p), np.array(q)) for _i, p, q in sorted(r.hastes[g.id], key=lambda h: h[0])]


def _chumbador(plano, meu, a, x):
    """(lugares, direção, embutimento) do grupo mudado no Tekla, ou por que não vem. A leitura não diz o graute, que não muda: o lugar é onde a barra
    cruza o plano da chapa, e o embutimento varia com o que sobra dela dali para baixo."""
    eram, sao = _hastes(plano.daqui, a), _hastes(plano.tekla, x)
    if len(eram) != len(meu.lugares):
        return "está repetido em mais de um pavimento; mude aqui"
    topo, fundo = eram[0]
    w = (fundo - topo) / np.linalg.norm(fundo - topo)
    desce = [fim - ponta for ponta, fim in sao]
    if any(np.linalg.norm(v - desce[0]) > TOL or abs(float((p - sao[0][0]) @ w)) > TOL for v, (p, _f) in zip(desce, sao)):
        return "os chumbadores do grupo ficaram diferentes entre si; separe-os em grupos aqui"
    v = desce[0] / np.linalg.norm(desce[0])
    if float(v @ w) < 0.5:
        return "a inclinação passa de 60°"
    noutro = _da_chapa_presa(plano, meu, w)
    plana = float(np.array(meu.lugares[0]) @ w)
    nova = plana + (float((sao[0][0] - topo) @ w) if noutro is None else noutro)
    lugares = [p + v * (nova - float(p @ w)) / float(v @ w) for p, _f in sao]
    muda = float(np.linalg.norm(sao[0][1] - lugares[0])) - (float(fundo @ w) - plana)
    direcao = meu.direcao if float(v @ w) > 0.99999 else tuple(round(float(c), 9) + 0.0 for c in v)
    return [tuple(round(float(c), 6) for c in q) for q in lugares], direcao, round(meu.embutimento + 1000.0 * muda, 1)


def _chapa_andou(plano, g) -> bool:
    """O chumbador que ficou onde estava no Tekla, com a chapa mais alta ou mais baixa: muda o embutimento."""
    return isinstance(g, ps.ParafusosMetalicos) and g.chumbador and abs(_da_chapa_presa(plano, g, np.array(g.direcao)) or 0.0) > TOL


def _da_chapa_presa(plano, meu, w) -> float | None:
    """Quanto a chapa dos chumbadores anda aqui, no eixo deles, com o que já veio; None sem chapa, e então o lugar anda com a barra."""
    for c in plano.e.chapas_metalicas:
        q = c.no_plano(meu.lugares[0])
        if abs(float(w @ np.array(c.normal))) < 0.99 or abs(q[2]) > FORA_DA_CHAPA or not Polygon(c.contorno).buffer(TOL).covers(Point(q[:2])):
            continue
        if c.id not in plano.alterados:
            return 0.0
        era, vai = (np.array(k.ponto(*np.mean(np.array(k.contorno), axis=0), sum(k.faixa) / 2)) for k in (c, plano.alterados[c.id].depois))
        return float((vai - era) @ w)
    return None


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


def _dos_componentes(plano, trazidos) -> None:
    """A ligação que um componente do Tekla fez (TK.5b): a nova entra com as peças dela, já criadas."""
    novas = {c.id for c in plano.criados}
    nomes = [c.objeto.nome for c in plano.criados if c.tipo == "LigacaoMetalica"]
    ja = {p.guid for p in plano.componentes}
    for g, x in ((g, c.ligacao) for g, c in plano.tekla.componentes.items() if c.ligacao is not None and g not in ja):
        def aqui(i):
            return trazidos.get(i) or plano.daqui_do_lido(i)
        criadas = {k: aqui(i) for k, i in x.criadas.items()}
        if any(i and lm.da_peca(plano.e, i) is not None for i in criadas.values()):
            continue
        pecas = [aqui(i) for i in x.pecas]
        if not all(pecas) or not criadas or not all(i in novas for i in criadas.values()):
            continue                                                       # parte dela já estava aqui, solta: fica como está
        nova = copy.deepcopy(x)
        nova.nome = lm.proximo_nome(plano.e, x.tipo, nomes)
        nomes.append(nova.nome)
        nova.pecas, nova.criadas = pecas, criadas
        nova.cortes, nova.recortes, nova.desvios = ([(aqui(i), *resto) for i, *resto in q] for q in (x.cortes, x.recortes, x.desvios))
        for c in plano.criados:
            chave = next((k for k, i in criadas.items() if i == c.id), None)
            if chave is not None:
                c.objeto.nome = f"{nova.nome}.{chave}"
        plano.ligacoes_novas.append((g, nova.id, x))
        plano.criados.append(cmd.Entrada(nova.id, "LigacaoMetalica", "", len(plano.e.ligacoes_metalicas) + len(nomes) - 1, nova))
        dela = {f"{ROTULO[t]} {q.nome}" for t, campo in CAMPOS.items() for q in getattr(plano.tekla.e, campo) if q.id in x.criadas.values()}
        plano.linhas = [q for q in plano.linhas if not (q[0] == "Cria" and q[1] in dela)]
        plano.linhas.append(("Cria", f"ligação {nova.nome}: {x.tipo.lower()} feita com um componente do Tekla, com {len(criadas)} peça(s)"))


def _ausentes(plano, aqui, vistos) -> None:
    saem = {i for i, _t in plano.apagados}
    sumidas = [x for x in plano.e.ligacoes_metalicas if _sumiu(plano, x, vistos)]
    dela = {i for x in sumidas for i in x.criadas.values()}
    for x in sumidas:
        if saem.isdisjoint(x.pecas):                                       # com a viga apagada, a ligação já sai com ela
            plano.apagados.append((x.id, f"ligação {x.nome}, com as peças dela"))
    faltam = {k: x for k, x in aqui.items() if k not in vistos and k[1] not in dela}
    apagadas = {}
    for (tipo, ident), x in faltam.items():
        if tipo != "ChapaMetalica" or not _saiu(plano, ident):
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


def _saiu(plano, ident: str) -> bool:
    """A chapa esteve no modelo do Tekla e não está mais."""
    return any(g not in plano.no_modelo for g in plano.guids.get(ident, ()))


def _sumiu(plano, x, vistos) -> bool:
    """TK.5d: a ligação apagada inteira no Tekla: o componente e as peças. A do componente explodido, ou que ficou lá sem peças, não."""
    if any(p.ligacao is x for p in plano.componentes) or any(i in x.criadas.values() for _t, i in vistos):
        return False
    guardados = (plano.e.ponte_tekla.get("componentes") or {}) if plano.conhecidas else {}
    componentes = [g for g, c in guardados.items() if c["ligacao"] == x.id]
    if set(componentes) & set(plano.lido.get("componentes") or ()):
        return False
    chapas = [c.id for c in plano.e.chapas_metalicas if c.id in x.criadas.values()]
    # a chapa que a ligação ganhou aqui e ainda não foi enviada não conta
    return all(_saiu(plano, i) or not plano.guids.get(i) for i in chapas) and any(_saiu(plano, i) for i in chapas) if chapas else bool(componentes)
