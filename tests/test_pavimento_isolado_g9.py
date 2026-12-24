"""G.9: processar e detalhar um pavimento isolado (lajes, vigas e pilares) com os esforços do global (PRC-02).

Oráculo: o próprio global do edifício inteiro (motores já validados nos testes de cada frente). O isolado tem de dar os
mesmos detalhes dele nessa planta, e nenhum das outras. Quem passa pela planta é escrito à mão: P1 a P4 sobem até a
Cobertura e P5 e P6 morrem no Térreo; o lance da planta é o que chega nela (D-590), então a Cobertura só tem P1 a P4.
"""
from __future__ import annotations

import contextlib
import copy

import pytest
from test_fatia_laje_continuidade import _pilar

from estructo import execucao_global as eg
from estructo.aplicacoes import detalhar as dt
from estructo.desenho import verificacao as vf
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.processamento import SOMENTE_ESFORCOS

ARMADURAS = ("lajes", "vigas", "pilares")
GLOBAL = (*SOMENTE_ESFORCOS, *ARMADURAS, "fundacoes")


def _caso():
    ed = Edificio("Isolado", "Residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo"),
        Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, ter, cob = ed.pavimentos
    xs = [0.0, 3.0, 6.0]
    for i, (x, y) in enumerate(((x, y) for x in xs for y in (0.0, 4.0)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, ter if i <= 4 else fund)
    for pav, n, carga in ((ter, 3, 2.0), (cob, 2, 1.0)):
        for k, y in enumerate((0.0, 4.0), start=1):
            pav.vigas.append(el.Viga(f"V{k}", b=0.15, h=0.40, pontos=[(x, y) for x in xs[:n]]))
        for k, x in enumerate(xs[:n], start=3):
            pav.vigas.append(el.Viga(f"V{k}", b=0.15, h=0.40, pontos=[(x, 0.0), (x, 4.0)]))
        for k in range(n - 1):
            laje = el.Laje(f"L{k + 1}", espessura=0.10,
                           contorno=[(xs[k], 0.0), (xs[k + 1], 0.0), (xs[k + 1], 4.0), (xs[k], 4.0)])
            laje.cargas.append(el.CargaAplicada(valor=carga, descricao="revestimento"))
            pav.lajes.append(laje)
    return proj, ed


@pytest.fixture(scope="module")
def rodadas(tmp_path_factory):
    """(projeto, edifício, global, isolado da Cobertura, isolado só das lajes do Térreo), com a memória do global ligada."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed = _caso()
    _fund, ter, cob = ed.pavimentos
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("ESTRUCTO_MEMORIA_GLOBAL", str(tmp_path_factory.mktemp("memoria")))
        inteiro = eg.executar(proj, ed, GLOBAL, detalhar=True)
        assert inteiro.ok, (inteiro.erros, inteiro.erros_vigas)
        isolado = eg.executar(proj, ed, (*SOMENTE_ESFORCOS, *ARMADURAS), detalhar=True, pavimento=cob.id)
        # só lajes: com as grelhas na memória, o pórtico não é resolvido nem lido
        mp.setattr(pm, "portico_resolvido", lambda *a, **k: pytest.fail("resolveu o pórtico"))
        from estructo import memoria_global as mg
        mp.setattr(mg, "ler_portico", lambda *a, **k: pytest.fail("leu o pórtico"))
        lajes = eg.executar(proj, ed, (*SOMENTE_ESFORCOS, "lajes"), detalhar=True, pavimento=ter.id)
    return proj, ed, inteiro, isolado, lajes


def _iguais(docs, esperados):
    a, b = ({dt.chave(d): d for d in x} for x in (docs, esperados))
    assert set(a) == set(b) and a
    for k, d in a.items():
        assert dt.mesmo_desenho(d, b[k]), k


def test_isolado_da_os_mesmos_detalhes_do_global(rodadas):
    _proj, ed, inteiro, isolado, lajes = rodadas
    _fund, ter, cob = ed.pavimentos
    assert isolado.ok and lajes.ok
    passam = {"P1", "P2", "P3", "P4"}
    _iguais(isolado.detalhes, [d for d in inteiro.detalhes if d.pavimento_id == cob.id
                               or d.tipo == "armadura_pilar" and d.nome.split(" ")[0] in passam])
    assert {"armadura_laje", "armadura_viga", "armadura_pilar"} <= {d.tipo for d in isolado.detalhes}
    _iguais(lajes.detalhes, [d for d in inteiro.detalhes if d.pavimento_id == ter.id
                             and d.tipo in ("armadura_laje", "puncao")])
    assert list(isolado.lajes) == [cob.id] and list(lajes.lajes) == [ter.id]


def _com_detalhes(rodadas):
    proj, ed, inteiro, *_ = rodadas
    proj = copy.deepcopy(proj)
    ed = proj.edificios[0]
    h = cmd.Historico(proj)
    h.executar(dt.detalhar(proj, ed, inteiro.tipos_detalhados, docs=inteiro.detalhes).diferenca)
    return proj, ed, h


def test_aplicar_o_isolado_nao_mexe_nas_outras_plantas(rodadas):
    proj, ed, h = _com_detalhes(rodadas)
    isolado = rodadas[3]
    cob = ed.pavimentos[2]

    def aplicar():
        return dt.detalhar(proj, ed, isolado.tipos_detalhados, docs=isolado.detalhes, pavimentos=frozenset({cob.id}))
    res = aplicar()
    assert res.diferenca.vazia and not res.sem_elemento and len(res.iguais) == len(isolado.detalhes)
    # nem a planta de lajes verificada fica ⚠ com o mesmo cálculo
    laje = next(d for d in ed.documentos if d.tipo == "armadura_laje" and d.pavimento_id == cob.id)
    laje.verificacao = vf.VERIFICADA
    assert aplicar().diferenca.vazia
    # um detalhe apagado e um mudado em cada planta: só os da Cobertura e o do P1 voltam; os do Térreo e o do P6 ficam
    for d in ed.documentos:
        if d.nome == "V1" or d.nome.split(" ")[0] in ("P1", "P6"):
            d.escala += 1
    ed.documentos[:] = [d for d in ed.documentos if d.nome != "V2"]
    res = aplicar()
    assert res.novos == ["V2"] and sorted(n.split(" ")[0] for n in res.refeitos) == ["P1", "V1"]
    h.executar(res.diferenca)
    assert [d.pavimento_id for d in ed.documentos if d.nome == "V2"] == [cob.id]


@pytest.mark.parametrize("estado", ["verificada", "otimizada", "sem a armadura gravada"])
def test_mudanca_so_de_bitola_na_planta_de_lajes_aparece(estado):
    """A carga maior muda φ6,3 c/12 para φ8,0 c/12 no mesmo lugar: a planta verificada fica ⚠ e a otimizada é refeita."""
    from estructo.aplicacoes import laje_desenho as ld
    proj, ed = _caso()
    ter = ed.pavimentos[1]

    def gerar(carga):
        for laje in ter.lajes:
            laje.cargas[0].valor = carga
        return dt.gerar(proj, ed, ("lajes",), grelhas={}, pavimentos=frozenset({ter.id}))[0]
    ed.documentos += gerar(8.0)
    doc = next(d for d in ed.documentos if "positiva" in d.nome)
    if estado != "otimizada":
        doc.verificacao = vf.VERIFICADA
    if estado == "sem a armadura gravada":            # projeto de antes do G.9: não dá para saber, fica ⚠
        del doc.aplicacao[ld.ARMADURA_CALCULADA]
    with ld.textos_rapidos() if estado == "otimizada" else contextlib.nullcontext():
        mesma, outra = gerar(8.0), gerar(14.0)

    def bitolas(docs):
        return {o.ferro.bitola for d in docs if d.nome == doc.nome for o in d.objetos if o.ferro is not None}
    assert bitolas(mesma) != bitolas(outra)
    antes = dt.detalhar(proj, ed, ("lajes",), docs=mesma)
    depois = dt.detalhar(proj, ed, ("lajes",), docs=outra)
    if estado == "sem a armadura gravada":
        assert doc.nome in antes.desatualizados
    else:
        assert doc.nome in antes.iguais
    assert doc.nome in (depois.refeitos if estado == "otimizada" else depois.desatualizados)


def test_pilares_do_pavimento_com_os_do_mesmo_detalhe(rodadas):
    proj, ed, _h = _com_detalhes(rodadas)
    _fund, ter, cob = ed.pavimentos
    assert dt.pilares_do_pavimento(ed, {cob.id}) == {"P1", "P2", "P3", "P4"}
    assert dt.pilares_do_pavimento(ed, {ter.id}) == {f"P{k}" for k in range(1, 7)}
    # P5 igualado ao P1, e P6 no detalhe do P5: o grupo é refeito inteiro
    por_nome = {p.nome: p for p in ed.pilares}
    por_nome["P5"].igualado = por_nome["P1"].id
    assert dt.pilares_do_pavimento(ed, {cob.id}) == {"P1", "P2", "P3", "P4", "P5"}
    next(d for d in ed.documentos if d.nome.split(" ")[0] == "P6").nome = "P5=P6"
    assert dt.pilares_do_pavimento(ed, {cob.id}) == {f"P{k}" for k in range(1, 7)}


def test_completar_mantem_o_resto_do_edificio(rodadas):
    _proj, ed, inteiro, isolado, _lajes = rodadas
    _fund, ter, cob = ed.pavimentos
    antes, r = copy.copy(inteiro), copy.copy(isolado)
    antes.sapatas = "sapatas do global"
    antes.piscinas, antes.escadas = {"p": "piscina do global"}, {"e": "escada do global"}
    lj, pl = dt.ROTULOS["lajes"], dt.ROTULOS["pilares"]
    antes.avisos_detalhes = [f"{lj}: Cobertura L1: velho", f"{lj}: Térreo L1: fica", f"{pl}: P1: velho", f"{pl}: P6: fica",
                             f"{dt.ROTULOS['sapatas']}: S1: fica"]
    r.avisos_detalhes = [f"{lj}: Cobertura L1: novo"]
    eg.completar(ed, r, antes)
    assert r.sapatas == "sapatas do global" and set(r.lajes) == {ter.id, cob.id}
    assert r.lajes[cob.id] is isolado.lajes[cob.id] and r.pilares is isolado.pilares
    assert r.piscinas == antes.piscinas and r.escadas == antes.escadas      # R.9: ficam nos Relatórios
    assert [a.split(": ", 1)[1] for a in r.avisos_detalhes] == ["Térreo L1: fica", "P6: fica", "S1: fica",
                                                                 "Cobertura L1: novo"]
    assert set(r.tipos_detalhados) == set(inteiro.tipos_detalhados)


def test_tela_processa_so_o_pavimento(qtbot, monkeypatch):
    """Do Processar aceito em «Só o pavimento» aos detalhes no projeto; os Relatórios seguem os do edifício inteiro."""
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import andamento as ja
    from estructo_ui.janelas.processamento import JanelaProcessamento
    monkeypatch.setattr(ja.JanelaAndamento, "exec", ja.JanelaAndamento.executar_aqui)
    monkeypatch.setattr(eg, "processos_disponiveis", lambda fixo=0: 1)
    proj, ed = _caso()
    _fund, ter, cob = ed.pavimentos
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    monkeypatch.setattr(j, "consistencia_da_planta", lambda: ([], []))
    assert j.processar_global(GLOBAL, edificio=ed, detalhar=True).ok
    registro = copy.deepcopy(ed.processamento.grupos)
    n = len(ed.documentos)
    ed.documentos[:] = [d for d in ed.documentos if d.tipo != "armadura_laje"]

    def aceitar(self):
        assert self.marcas["lajes"].isEnabled() and self.barra.botao_aplicar.isEnabled(), self.resumo.text()
        self.planta.setCurrentIndex(self.planta.findData(cob.id))
        return 1
    monkeypatch.setattr(JanelaProcessamento, "exec", aceitar)
    j.processar(so_pavimento=True)
    assert {d.pavimento_id for d in ed.documentos if d.tipo == "armadura_laje"} == {cob.id} and len(ed.documentos) < n
    assert ed.processamento.grupos == registro
    _id, r, titulo, _d = j.resultado_global
    assert titulo == "Processamento do pavimento Cobertura" and set(r.lajes) == {ter.id, cob.id}
    # o isolado cancelado não troca o resultado do edifício
    guardado = j.resultado_global
    monkeypatch.setattr(eg, "executar", lambda *a, pavimento="", **k: eg.ResultadoGlobal((), cancelado=True,
                                                                                         pavimento=pavimento))
    j.processar(so_pavimento=True)
    assert j.resultado_global is guardado
