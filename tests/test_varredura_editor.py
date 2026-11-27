"""Varredura automática do editor de armaduras (fila da frente do editor, item 3; revisão de 27/11/2026).

A revisão geral do editor achou as falhas com comandos sorteados sobre os detalhes do edifício-exemplo. Este teste
repete a varredura sobre os detalhes que o «Detalhar elementos» gera nos casos das fatias (viga contínua, pilar, bloco,
laje maciça e sapata), com semente fixa, e confere a cada comando:

- o comando só recusa em português (`ComandoRecusado`); nenhum outro erro do Python;
- o comando devolve a diferença sem mexer no documento; nenhum id repetido nem em dois grupos da diferença;
- depois de aplicado: o documento é válido (`documento.validar`), sem ids repetidos, a relação de ferros sai, e a ida e
  volta pelo arquivo (`para_dict` → `de_dict`) dá o mesmo documento;
- desfazer volta ao estado de antes (a ordem dos objetos pode mudar) e refazer repete o de depois;
- no fim, o DXF sai e desfazer tudo volta ao documento aberto.

Os avisos novos da relação de ferros (marca divergente, barra fora do padrão) não contam: são a resposta certa a uma
edição à mão. Lento (gera os detalhes de cinco casos e roda cerca de 1.300 comandos, uns 25 s): só no CI da main.
"""
from __future__ import annotations

import copy
import json
import math
import random

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import dxf_documento as dxd
from estructo.desenho import ferramentas_ferro as ff
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import mover_ponta as mp
from estructo.desenho import relacao_ferros as rf

PASSOS = 40                                     # comandos por documento
SEMENTES = (1, 2, 3)


def _detalhes():
    """Os documentos que o Detalhar elementos gera nos casos das fatias (sem processamento: a armação de partida)."""
    from estructo.aplicacoes import detalhar as dt
    import test_fatia_bloco
    import test_fatia_laje
    import test_fatia_pilar
    import test_fatia_sapata
    import test_fatia_viga_continua
    casos = ((test_fatia_viga_continua.caso()[:2], ("vigas",)), (test_fatia_pilar.caso(), ("pilares",)),
             (test_fatia_bloco._caso(), ("blocos",)), (test_fatia_laje.caso()[:2], ("lajes",)),
             (test_fatia_sapata._caso(), ("sapatas",)))
    docs = []
    for (proj, ed), tipos in casos:
        docs += dt.gerar(proj, ed, tipos)[0]
    return docs


@pytest.fixture(scope="module")
def detalhes():
    docs = _detalhes()
    tipos = {(d.aplicacao or {}).get("tipo") for d in docs}
    assert {"viga", "pilar", "bloco", "laje", "sapata"} <= tipos, tipos
    return docs


def _ponto_perto(rng, o, esp):
    """Um ponto perto de um vértice do objeto; uma vez em quatro, o próprio vértice (o caso que o grip e o «Mover
    ponta» com captura produzem e que antes dava erro do Python: ponta no vértice vizinho)."""
    pts = (o.ferro.pontos if o.ferro is not None else
           getattr(o.primitiva, "pontos", None) or getattr(o.anotacao, "pontos", None) or [(0.0, 0.0)])
    p = rng.choice(list(pts))
    if rng.random() < .25:
        return (float(p[0]), float(p[1]))
    return (p[0] + rng.uniform(-esp, esp), p[1] + rng.uniform(-esp, esp))


def _comando(rng, doc):
    """(nome, função que devolve a diferença) sorteado entre os comandos do editor; None se o documento não tem ferro."""
    ed = list(doc.editaveis())
    fs = [o for o in ed if o.ferro is not None]
    if not fs:
        return None
    o = rng.choice(fs)
    f = o.ferro
    outro = rng.choice([x for x in fs if x.id != o.id] or [o])
    k = rng.randrange(20)
    if k == 0:
        i = rng.randrange(len(fdz.pontos_do_grip(f)))
        return "mover_vertice", lambda: cd.mover_vertice(doc, o.id, i, _ponto_perto(rng, o, 0.6),
                                                         alinhado=rng.random() < .7)
    if k == 1:
        ids = [o.id] + [x.id for x in rng.sample(ed, min(2, len(ed)))]
        return "mover", lambda: cd.mover(doc, ids, rng.uniform(-1, 1), rng.uniform(-1, 1))
    if k == 2:
        return "apagar_conjunto", lambda: cd.apagar_conjunto(doc, [rng.choice(ed).id])
    if k == 3:
        b = rng.choice([5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 25.0])
        return "bitola", lambda: cd.editar_forma_ferro(doc, o.id, bitola=b)
    if k == 4:
        if f.faixa is None:
            return "quantidade", lambda: cd.editar_ferro(doc, o.id, quantidade=rng.randint(1, 9))
        if rng.random() < .5:
            return "espacamento_faixa", lambda: cd.espacamento_da_faixa(doc, o.id, rng.choice([0.05, 0.1, 0.2]))
        return "quantidade_faixa", lambda: cd.quantidade_da_faixa(doc, o.id, rng.randint(1, 40))
    if k == 5:
        return "duplicar", lambda: cd.duplicar_ferros(doc, [o.id], rng.uniform(-1, 1), rng.uniform(-1, 1))
    if k == 6:
        return "juntar", lambda: ff.juntar_no_documento(doc, o.id, outro.id, rng.random() < .5)
    if k == 7:
        return "quebrar", lambda: ff.quebrar_no_documento(doc, o.id, _ponto_perto(rng, o, 0.3))
    if k == 8:
        return "dividir", lambda: ff.dividir_no_documento(doc, o.id, _ponto_perto(rng, o, 0.3), rng.choice([None, .5]))
    if k == 9:
        ponta, alvo = rng.choice(f.pontos), _ponto_perto(rng, o, 0.5)
        if len(f.pontos) >= 3 and rng.random() < .3:            # a ponta até o vértice vizinho (zera o trecho)
            ponta, alvo = rng.choice(((f.pontos[0], f.pontos[1]), (f.pontos[-1], f.pontos[-2])))
        if rng.random() < .5:
            return "mover_ponta", lambda: mp.mover_ponta(doc, o.id, ponta, alvo)
        return "mover_ponta_traspasse", lambda: mp.mover_ponta_com_traspasse(doc, o.id, ponta, alvo)[0]
    if k == 10:
        if not cd.dobras_do_ferro(f):
            c = _ponto_perto(rng, o, .1)
            return "rodar", lambda: cd.rodar(doc, [o.id], c, rng.choice([math.pi / 2, math.pi]))
        return "editar_dobras", lambda: cd.editar_ferros(doc, [o.id], dobra_cm=rng.choice([10.0, 20.0, 40.0]))
    if k == 11:
        return "renumerar", lambda: cd.renumerar_ferros(doc)
    if k == 12:
        return "copiar", lambda: cd.copiar(doc, [o.id], rng.uniform(-1, 1), rng.uniform(-1, 1))
    if k == 13:
        c = _ponto_perto(rng, o, .2)
        return "espelhar", lambda: cd.espelhar(doc, [o.id], c, (c[0], c[1] + 1.0), apagar_originais=rng.random() < .5)
    if k == 14:
        xs, ys = [p[0] for p in f.pontos], [p[1] for p in f.pontos]
        janela = ((min(xs) + max(xs)) / 2, min(ys) - .1, max(xs) + .1, max(ys) + .1)
        return "estender", lambda: cd.estender(doc, [o.id], janela, rng.uniform(-.5, .5), 0.0)
    if k == 15:
        vazias = [x for x in doc.objetos if cd.pontas_da_faixa_vazia(x) is not None]
        faixas = [x for x in fs if x.ferro.faixa is not None and x.id != o.id]
        if vazias or faixas:
            alvo = rng.choice(vazias or faixas)
            return "atribuir_faixa", lambda: cd.atribuir_faixa(doc, o.id, alvo.id)
        a = _ponto_perto(rng, o, .3)
        b = (a[0] + rng.uniform(.3, 2), a[1])
        nv = cd.nivel_do_usuario(doc) or o.nivel
        return "criar_faixa_vazia", lambda: cd.criar(doc, cd.objetos_da_faixa_vazia(a, b, doc.escala, nv))
    if k == 16:
        return "unir", lambda: ff.unir_no_documento(doc, o.id, outro.id)
    if k == 17:
        dobra = (rng.choice(["inicio", "fim"]), rng.choice([90.0, 45.0, 135.0]), rng.choice([10.0, 25.0]))
        return "dobra_nova", lambda: cd.editar_forma_ferro(doc, o.id, dobras=[dobra])
    if k == 18:
        return "marca", lambda: cd.editar_ferro(doc, o.id, marca=rng.randint(1, 12))
    tx = [x for x in ed if x.anotacao is not None and getattr(x.anotacao, "texto", "")]
    if not tx:
        return None
    t = rng.choice(tx)
    return "quebrar_tag", lambda: ff.quebrar_tag_no_ponto(doc, t.id, _ponto_perto(rng, t, .05))


def _estado(doc) -> str:
    return json.dumps(dd.para_dict(doc), sort_keys=True, default=str)


def _objetos_em_qualquer_ordem(doc) -> list:
    return sorted(json.dumps(o, sort_keys=True, default=str) for o in dd.para_dict(doc)["objetos"])


def _varrer(d0, semente) -> list[str]:
    """As quebras de invariante de PASSOS comandos sorteados sobre uma cópia de `d0`."""
    rng = random.Random(f"{semente}:{d0.nome}:{(d0.aplicacao or {}).get('tipo')}")
    doc = copy.deepcopy(d0)
    cd.aplicar(doc, cd.travar_niveis_do_editor(doc))         # o editor trava os níveis ao abrir
    falhas = []
    if dd.validar(doc):
        return [f"inválido ao abrir: {dd.validar(doc)[:2]}"]
    hist = cd.HistoricoDocumento(doc)
    inicio = _objetos_em_qualquer_ordem(doc)
    for _ in range(PASSOS):
        c = _comando(rng, doc)
        if c is None:
            break
        nome, fn = c
        antes, antes_objs = _estado(doc), _objetos_em_qualquer_ordem(doc)
        try:
            dif = fn()
        except cd.ComandoRecusado:
            continue
        except Exception as erro:                            # noqa: BLE001 (a varredura junta todas as quebras)
            falhas.append(f"{nome}: {type(erro).__name__}: {erro}")
            continue
        if _estado(doc) != antes:
            falhas.append(f"{nome}: mexeu no documento sem aplicar a diferença")
        grupos = {g: [e.id for e in getattr(dif, g)] for g in ("criados", "alterados", "apagados")}
        if any(len(ids) != len(set(ids)) for ids in grupos.values()):
            falhas.append(f"{nome}: id repetido na diferença")
        if set(grupos["alterados"]) & (set(grupos["criados"]) | set(grupos["apagados"])):
            falhas.append(f"{nome}: id em dois grupos da diferença")
        try:
            if not hist.executar(dif):                       # diferença vazia: nada a desfazer
                continue
        except cd.ComandoRecusado as erro:
            falhas.append(f"{nome}: diferença recusada ao aplicar: {erro}")
            continue
        depois = _estado(doc)
        if dd.validar(doc):
            falhas.append(f"{nome}: documento inválido: {dd.validar(doc)[:2]}")
        ids = [o.id for o in doc.objetos]
        if len(ids) != len(set(ids)):
            falhas.append(f"{nome}: ids repetidos no documento")
        try:
            rf.tabela(doc)
            rf.resumo(doc)
        except Exception as erro:                            # noqa: BLE001
            falhas.append(f"{nome}: relação de ferros: {type(erro).__name__}: {erro}")
        if _estado(dd.de_dict(dd.para_dict(doc))) != depois:
            falhas.append(f"{nome}: gravar e ler muda o documento")
        hist.desfazer()
        if _objetos_em_qualquer_ordem(doc) != antes_objs:
            falhas.append(f"{nome}: desfazer não volta")
        hist.refazer()
        if _estado(doc) != depois:
            falhas.append(f"{nome}: refazer não repete")
    try:
        dxd.exportar(doc)
    except Exception as erro:                                # noqa: BLE001
        falhas.append(f"DXF: {type(erro).__name__}: {erro}")
    while hist.pode_desfazer:
        hist.desfazer()
    if _objetos_em_qualquer_ordem(doc) != inicio:
        falhas.append("desfazer tudo não volta ao documento aberto")
    return falhas


@pytest.mark.lento
@pytest.mark.parametrize("semente", SEMENTES)
def test_comandos_sorteados_mantem_as_invariantes(detalhes, semente):
    quebras = {}
    for d0 in detalhes:
        falhas = _varrer(d0, semente)
        if falhas:
            quebras[f"{d0.nome} ({(d0.aplicacao or {}).get('tipo')})"] = list(dict.fromkeys(falhas))[:5]
    assert not quebras, json.dumps(quebras, ensure_ascii=False, indent=1)


def test_juntar_ou_unir_o_ferro_com_ele_mesmo_recusa():
    """Achado pela varredura (bloco B1, «juntar» depois de apagar os outros ferros): juntar o ferro com ele mesmo
    devolvia uma diferença que apagava e alterava o mesmo objeto, e o editor a recusava com «objeto … não existe»."""
    from estructo.desenho.ferro_desenho import Ferro
    doc = dd.DocumentoDesenho(tipo="armadura_laje", nome="D", escala=50, niveis=[dd.NivelDesenho(220, "Armaduras")],
                              objetos=[dd.ObjetoDesenho(220, id="N1", ferro=Ferro(
                                  pontos=[(0.0, 0.0), (2.0, 0.0)], bitola=10.0, aco="50A", marca=1))])
    for comando in (lambda: ff.juntar_no_documento(doc, "N1", "N1", True),
                    lambda: ff.juntar_no_documento(doc, "N1", "N1", False),
                    lambda: ff.unir_no_documento(doc, "N1", "N1")):
        with pytest.raises(cd.ComandoRecusado, match="dois ferros diferentes"):
            comando()
