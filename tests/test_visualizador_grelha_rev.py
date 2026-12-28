"""Revisão das telas (26/12/2026): o visualizador de grelha mostra as reações na envoltória, todas as cargas da combinação e só resultados do
modelo de agora.

Oráculos: a reação da envoltória é a maior (menor) das reações das combinações dela, somadas aqui caso a caso; a soma das cargas desenhadas é a soma
das cargas verticais do snapshot; o que a janela mostra depois de recalcular é o que uma janela aberta de novo mostra."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import visualizador_grelha as vg
from estructo.modelo import elementos as el
from estructo.vigas import processamento as vp
from test_fatia_laje_continuidade import caso_duas

pytestmark = pytest.mark.usefixtures("faixas_d444", "plastificado_antes_d2239")


@pytest.fixture
def caso():
    return caso_duas(hv=0.60, peso_vigas=True, carga=2.0)


@pytest.fixture
def abrir(qtbot, caso, monkeypatch):
    from estructo_ui.janelas import em_segundo_plano
    from estructo_ui.janelas.visualizador_grelha import VisualizadorGrelha
    monkeypatch.setattr(em_segundo_plano, "executar", lambda funcao, *_a, **_k: funcao())
    proj, ed, ter = caso

    def nova(resultado="M"):
        v = VisualizadorGrelha(proj, ed, ter.id, resultado)
        qtbot.addWidget(v)
        return v
    return nova


def _conferir(v):
    v._tempo_do_conteudo = 0.0
    v.conferir_modelo()
    v.conferir_modelo()


def test_reacoes_da_envoltoria(caso):
    proj, ed, ter = caso
    proc = vp.resolver_grelha(proj, ed, ter.id)
    for env in vg.envoltorias(proc.combinacoes):
        escolher = max if env.modo == vg.MAXIMOS else min
        for a in vg.cena(proc.snapshot, proc.resultados, env, "M").apoios:
            fz, giro = [], []
            for c in env.combinacoes:
                r = [sum(f * float(proc.resultados[k].reacoes[a.no][g]) for k, f in c.parcelas) for g in (2, 3, 4)]
                fz.append(r[0])
                giro.append(math.hypot(r[1], r[2]))
            assert a.fz == pytest.approx(escolher(fz)) and a.fz > 0.0
            assert math.hypot(a.mx, a.my) == pytest.approx(escolher(giro), abs=1e-9)


def test_cargas_em_trecho_concentradas_e_nodais_entram(caso):
    proj, ed, ter = caso
    snap = vp.resolver_grelha(proj, ed, ter.id).snapshot
    b = next(x for x in snap.barras if x.tipo == "grelha_viga")
    ni, nj = snap.no(b.no_i), snap.no(b.no_j)
    L = math.dist((ni.x, ni.y), (nj.x, nj.y))
    novas = (ct.CargaBarra("t", "PP", b.id, (0.0, 0.0, -5.0), (), trecho=(0.25 * L, 0.75 * L)),)
    ponto = ct.CargaConcentrada("c", "PP", b.id, 0.5 * L, (0.0, 0.0, -7.0), (0.0, 0.0, 0.0), ())
    nodal = ct.CargaNodal("n", "PP", b.no_j, (0.0, 0.0, -9.0), (0.0, 0.0, 0.0), ())
    cargas = vg.cargas_em_planta(replace(snap, cargas=novas, cargas_concentradas=(ponto,), cargas_nodais=(nodal,)), vg.combinacao_do_caso("PP"))
    assert [(c.tipo, round(c.valor, 9)) for c in cargas] == [("linha", 5.0), ("ponto", 7.0), ("ponto", 9.0)]

    def no_eixo(s):
        return (ni.x + s * (nj.x - ni.x), ni.y + s * (nj.y - ni.y))
    assert cargas[0].a == pytest.approx(no_eixo(0.25)) and cargas[0].b == pytest.approx(no_eixo(0.75))
    assert cargas[1].a == pytest.approx(no_eixo(0.5)) and cargas[2].a == pytest.approx(no_eixo(1.0))


def test_as_cargas_mostradas_equilibram_as_reacoes(caso):
    """Parede em parte da viga e pilar que nasce nela vão à grelha como forças no ponto: a soma do que aparece é a das reações do caso."""
    proj, ed, ter = caso
    ter.vigas[0].cargas.append(el.CargaAplicada(valor=12.0, trecho=(0.5, 2.0), descricao="parede"))
    proc = vp.resolver_grelha(proj, ed, ter.id)
    vistas = vg.cargas_em_planta(proc.snapshot, vg.combinacao_do_caso("Permanente"))
    total = sum(c.valor * (1.0 if c.tipo == "ponto" else math.dist(c.a, c.b)) for c in vistas)
    reacao = sum(a.fz for a in vg.apoios(proc.snapshot, proc.resultados, vg.combinacao_do_caso("Permanente")))
    assert any(c.tipo == "ponto" for c in vistas)
    assert total == pytest.approx(reacao, rel=1e-6)


def test_mesma_barra_soma_as_cargas_inteiras_com_os_fatores(caso):
    proj, ed, ter = caso
    proc = vp.resolver_grelha(proj, ed, ter.id)
    c = next(x for x in proc.combinacoes if len(x.parcelas) > 1)
    fatores = dict(c.parcelas)
    esperado: dict[str, float] = {}
    for q in proc.snapshot.cargas:
        if isinstance(q, ct.CargaBarra) and q.trecho is None:
            esperado[q.barra_id] = esperado.get(q.barra_id, 0.0) - fatores.get(q.caso, 0.0) * q.q[2]
    vistas = {x.barra_id: x.valor for x in vg.cargas_em_planta(proc.snapshot, c) if x.tipo == "barra"}
    assert vistas == pytest.approx({k: v for k, v in esperado.items() if v})


def test_avisa_que_o_modelo_mudou_e_recalcula(abrir, caso):
    proj, _ed, ter = caso
    v = abrir()
    v.escolher(ter.vigas[0].id)
    v.combinacao.setCurrentIndex(v.combinacao.count() - 1)
    antes, tabela, combinacao = v.proc, v.tabela.item(1, 1).text(), v.combinacao.currentText()
    _conferir(v)
    assert v.botao_recalcular.isHidden()
    ter.lajes[0].cargas[0].valor = 8.0
    proj.registrar_alteracao()
    _conferir(v)
    assert not v.botao_recalcular.isHidden() and v.proc is antes
    v.combinacao.setCurrentIndex(next(i for i in range(v.combinacao.count()) if "ELU" in v.combinacao.itemText(i)))
    tabela = v.tabela.item(1, 1).text()
    combinacao = v.combinacao.currentText()
    v.botao_recalcular.click()
    outra = abrir()
    outra.escolher(ter.vigas[0].id)
    outra.combinacao.setCurrentIndex(outra.combinacao.findText(combinacao))
    assert v.botao_recalcular.isHidden() and v.proc is not antes and v.combinacao.currentText() == combinacao
    assert v.tabela.item(1, 1).text() == outra.tabela.item(1, 1).text() != tabela


def test_desfeita_a_mudanca_o_aviso_some(abrir, caso):
    proj, _ed, ter = caso
    v = abrir()
    for valor, escondido in ((8.0, False), (2.0, True)):
        ter.lajes[0].cargas[0].valor = valor
        proj.registrar_alteracao()
        _conferir(v)
        assert v.botao_recalcular.isHidden() is escondido


def test_memoria_da_laje_e_do_modelo_recalculado(abrir, caso):
    proj, _ed, ter = caso
    v = abrir()
    v.escolher(ter.lajes[0].id)
    v.abas.setCurrentWidget(v.memoria)
    antes = v.memoria.toPlainText()
    ter.lajes[0].cargas[0].valor = 8.0
    proj.registrar_alteracao()
    v.carregar()
    assert v.memoria.toPlainText() and v.memoria.toPlainText() != antes


def _segundo_pavimento(ed, ter):
    import copy
    novo = copy.deepcopy(ter)
    novo.id, novo.nome, novo.cota = "outro-pavimento", "Cobertura", 6.0
    for e in (*novo.vigas, *novo.lajes):
        e.id = e.id + "-b"
        e.nome = e.nome + "0"
    ed.pavimentos.append(novo)
    for p in ed.pilares:
        p.morre_pavimento_id = novo.id
        el.sincronizar_lances(ed, p)
    return novo


def test_trocar_de_pavimento_solta_o_elemento_do_outro(abrir, caso):
    _proj, ed, ter = caso
    cob = _segundo_pavimento(ed, ter)
    v = abrir()
    v.escolher(ter.vigas[0].id)
    v.pavimento.setCurrentIndex(v.pavimento.findData(cob.id))
    assert v.pavimento.currentData() == cob.id, v.titulo_dados.text()
    assert v.area.selecionado == "" and v.tabela.rowCount() == 0
    assert ter.vigas[0].id not in v.titulo_dados.text() and "0 barra" not in v.titulo_dados.text()


def test_pavimento_que_nao_resolve_volta_a_lista(abrir, caso, monkeypatch):
    _proj, ed, ter = caso
    cob = _segundo_pavimento(ed, ter)
    v = abrir()
    antes, original = v.proc, vp.resolver_grelha

    def falhar(proj, e, pid, *a, **k):
        if pid == cob.id:
            raise ValueError("mecanismo na V10")
        return original(proj, e, pid, *a, **k)
    monkeypatch.setattr(vp, "resolver_grelha", falhar)
    v.pavimento.setCurrentIndex(v.pavimento.findData(cob.id))
    assert v.pavimento.currentData() == ter.id and v.proc is antes
    assert "mecanismo na V10" in v.titulo_dados.text()
