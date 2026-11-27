"""Varredura automática do editor de armaduras (fila da frente do editor, item 3; revisão de 27/11/2026).

A revisão geral do editor achou as falhas com comandos sorteados sobre os detalhes do edifício-exemplo. Este teste
repete a varredura sobre os detalhes que o «Detalhar elementos» gera nos casos das fatias (viga contínua, pilar, bloco,
laje maciça, sapata, pilar inclinado, cortina de estacas e viga protendida), com semente fixa, e confere a cada comando:

- o comando só recusa em português (`ComandoRecusado`); nenhum outro erro do Python;
- o comando devolve a diferença sem mexer no documento; nenhum id repetido nem em dois grupos da diferença;
- depois de aplicado: o documento é válido (`documento.validar`), sem ids repetidos, a relação de ferros sai, e a ida e
  volta pelo arquivo (`para_dict` → `de_dict`) dá o mesmo documento;
- desfazer volta ao estado de antes (a ordem dos objetos pode mudar) e refazer repete o de depois;
- no fim, o DXF sai e desfazer tudo volta ao documento aberto.

Os avisos novos da relação de ferros (marca divergente, barra fora do padrão) não contam: são a resposta certa a uma
edição à mão. Lento (gera os detalhes de oito casos e roda cerca de 1.800 comandos, uns 50 s): só no CI da main.
"""
from __future__ import annotations

import copy
import json
import math
import random
import re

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
    return docs + _detalhes_novos()


def _detalhes_novos():
    """Pilar inclinado (D-576), cortina de estacas (P.6h3) e viga protendida (W.7), pedidos do mesmo dia da revisão."""
    from estructo.aplicacoes import detalhar as dt
    from estructo.protensao import desenho as pdes
    from estructo.protensao import processamento as pp
    from estructo.vigas import processamento as pr
    import test_cortina_p6h2
    import test_pilar_inclinado
    import test_protensao_w1_processamento
    docs = []
    proj, ed, p, *_ = test_pilar_inclinado._modelo()
    p.cobrimento, p.fck = 0.025, 25.0
    docs += dt.gerar(proj, ed, ("pilares",))[0]
    proj, ed, _c = test_cortina_p6h2._caso()
    test_cortina_p6h2._gama_na_ficha(proj, ed)
    docs += dt.gerar(proj, ed, ("cortinas",))[0]
    proj, ed, ter, v = test_protensao_w1_processamento._caso()
    v.b = 0.35
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    docs.append(pdes.documento(proc.vigas[v.id], v))
    return docs


@pytest.fixture(scope="module")
def detalhes():
    docs = _detalhes()
    tipos = {(d.aplicacao or {}).get("tipo") for d in docs}
    assert {"viga", "pilar", "bloco", "laje", "sapata", "cortina"} <= tipos, tipos
    assert any("inclinacao" in (d.aplicacao or {}) for d in docs)                 # o pilar inclinado
    assert any("protensao" in (d.aplicacao or {}) for d in docs)                  # a viga protendida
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


def test_vertice_levado_a_menos_de_meio_cm_do_outro_recusa():
    """Achado pela varredura (pilar inclinado, «mover vértice» alinhado): a ponta de uma barra reta levada a 0,4 cm da
    outra deixava um ferro com C = 0 cm (o C arredonda ao cm), e a relação de ferros quebrava com «comprimento_cm deve
    ser inteiro positivo». Agora o ferro sem comprimento é inválido e o comando recusa; a 1 cm ainda vale (C = 1)."""
    from estructo.desenho.ferro_desenho import Ferro, validar_ferro
    doc = dd.DocumentoDesenho(tipo="armadura_laje", nome="D", escala=50, niveis=[dd.NivelDesenho(220, "Armaduras")],
                              objetos=[dd.ObjetoDesenho(220, id="N1", ferro=Ferro(
                                  pontos=[(0.0, 0.0), (2.0, 0.0)], bitola=10.0, aco="50A", marca=1))])
    with pytest.raises(cd.ComandoRecusado):
        cd.mover_vertice(doc, "N1", 1, (0.004, 0.0), alinhado=False)
    assert validar_ferro(Ferro(pontos=[(0.0, 0.0), (0.004, 0.0)], bitola=10.0, aco="50A", marca=1))
    assert not validar_ferro(Ferro(pontos=[(0.0, 0.0), (0.01, 0.0)], bitola=10.0, aco="50A", marca=1))
    cd.mover_vertice(doc, "N1", 1, (0.01, 0.0), alinhado=False)


def test_ferro_em_corte_pelo_editor_entra_no_desenho(qtbot):
    """Achado pela varredura pela tela: o «Ferro em corte» do pilar punha `vinculo = None` no croqui copiado do
    longitudinal, e o editor (que valida a diferença) recusava sempre com «vínculo do ferro deve ser texto». Os testes
    do comando aplicavam a diferença direto, sem validar. Pelo editor, a barra e o croqui entram."""
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    from test_editor_secao_pilar import _centro_da_secao, _doc
    doc = _doc()
    v = VistaDocumento(doc)
    qtbot.addWidget(v)
    recusas = []
    v.comandoRecusado.connect(recusas.append)
    antes = len(v.doc.objetos)
    v.iniciar_ferramenta("Ferro em corte")
    v.clicar_ponto(_centro_da_secao(v.doc))
    assert not recusas, recusas
    assert len(v.doc.objetos) > antes and not dd.validar(v.doc)
    assert all(o.ferro.vinculo == "" for o in v.doc.objetos[antes:] if o.ferro is not None)


# --- a mesma varredura pela tela: as ferramentas de clique do editor (fila da frente do editor, item 5) ----------------
PASSOS_TELA = 60
# recusa que não é frase para o engenheiro: nome interno com sublinhado ou mensagem do Python
_RECUSA_DE_PROGRAMA = re.compile(r"\b[a-z]+_[a-z_]+\b|NoneType|object|has no attribute|index|not iterable|unpack")


def _varrer_pela_tela(d0, qtbot) -> list[str]:
    """PASSOS_TELA ferramentas sorteadas (todas as do editor), com seleção antes ou não, de 0 a 4 cliques perto dos
    objetos, Enter, U e Ctrl+Z/Ctrl+Y no meio; confere a cada passo o documento válido, os ids únicos e a relação de
    ferros, e que nenhuma recusa fala a língua do programa; no fim, desfazer tudo volta ao documento aberto."""
    from estructo.desenho import ferramentas_anotacao  # noqa: F401  (registra as ferramentas)
    from estructo.desenho import ferramentas_documento as fd
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    nomes = sorted(fd.FERRAMENTAS)
    rng = random.Random(f"tela:{d0.nome}:{(d0.aplicacao or {}).get('tipo')}")
    v = VistaDocumento(copy.deepcopy(d0))
    qtbot.addWidget(v)
    falhas, atual = [], [""]
    v.comandoRecusado.connect(lambda t: falhas.append(f"{atual[0]}: recusa «{t}»")
                              if _RECUSA_DE_PROGRAMA.search(t) else None)
    inicio = _objetos_em_qualquer_ordem(v.doc)
    for _ in range(PASSOS_TELA):
        ed = list(v.doc.editaveis())
        if not ed:
            break
        atual[0] = nome = rng.choice(nomes)
        try:
            v.selecionar([o.id for o in rng.sample(ed, min(len(ed), rng.randint(1, 2)))] if rng.random() < .6 else [])
            v.iniciar_ferramenta(nome)
            for _c in range(rng.randint(0, 4)):
                o = rng.choice(list(v.doc.editaveis()) or ed)
                if v._escolha is None:
                    v.clicar_ponto(_ponto_perto(rng, o, 0.3))
                else:                                          # o comando pede o objeto antes
                    v.selecionar([o.id], somar=True)
                if rng.random() < .1:
                    v.desfazer_ponto()
            r = rng.random()
            if r < .7:
                v.concluir_ferramenta()
            if r < .6:
                v.concluir_ferramenta()
            v.ativar_selecionar()
            if rng.random() < .15:
                v.desfazer()
            if rng.random() < .05:
                v.refazer()
        except Exception as erro:                            # noqa: BLE001
            falhas.append(f"{nome}: {type(erro).__name__}: {erro}")
            v.ativar_selecionar()
            continue
        if dd.validar(v.doc):
            falhas.append(f"{nome}: documento inválido: {dd.validar(v.doc)[:2]}")
        ids = [o.id for o in v.doc.objetos]
        if len(ids) != len(set(ids)):
            falhas.append(f"{nome}: ids repetidos no documento")
        try:
            rf.tabela(v.doc)
        except Exception as erro:                            # noqa: BLE001
            falhas.append(f"{nome}: relação de ferros: {type(erro).__name__}: {erro}")
    while v.historico.pode_desfazer:
        v.desfazer()
    if _objetos_em_qualquer_ordem(v.doc) != inicio:
        falhas.append("desfazer tudo não volta ao documento aberto")
    return falhas


@pytest.mark.lento
def test_ferramentas_da_tela_sorteadas_mantem_as_invariantes(detalhes, qtbot):
    quebras = {}
    for d0 in detalhes:
        falhas = _varrer_pela_tela(d0, qtbot)
        if falhas:
            quebras[f"{d0.nome} ({(d0.aplicacao or {}).get('tipo')})"] = list(dict.fromkeys(falhas))[:5]
    assert not quebras, json.dumps(quebras, ensure_ascii=False, indent=1)
