"""AS.2b: marca digitada à mão, avisos na Central e no «Gerar detalhamento», e nomes fixos dos nós, das bases e das torres.

O galpão da MET.21b tem quatro nós de cada ligação da cobertura; trocar o perfil de uma viga muda um de cada."""
from __future__ import annotations

import copy

import pytest

from estructo import avisos as av
from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nu
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_escala as ms
from estructo.aplicacoes import metalica_nomes as nm
from estructo.aplicacoes import numerar_pecas as np_
from estructo.desenho import etapas_detalhamento as etapas
from estructo.modelo import comandos as cm
from estructo.modelo import duplicar_edificio
from estructo.modelo import marcas_fixas as mf
from tools.bench.capturar_met21b import galpao


@pytest.fixture
def numerado():
    p, e = galpao()
    h = cm.Historico(p)
    h.executar(np_.numerar(e, p.criterios))
    return p, e, h


def _nos(p, e):
    """{nome: quantos nós}."""
    return {t.nome: t.quantidade for t in md.montar(e, p.criterios).ligacoes}


# os nós de viga e pilar, as chapas de nó dos contraventamentos (MET.22b: 4 + 4 × 2 pontas) e os cruzamentos dos X (2 + 2)
TODOS = {"DET. 01": 4, "DET. 02": 4, "DET. 03": 4, "DET. 04": 4, **{f"DET. {k:02d}": 2 for k in range(5, 11)}}


def _mudar_uma(e):
    return cm.alterar(e, e.pavimentos[-1].vigas[0].id, perfil="W 310 × 52,0")


# --- os nós -------------------------------------------------------------------------------------------------------------
def test_mudar_uma_viga_nao_troca_o_nome_dos_outros_nos(numerado):
    p, e, h = numerado
    assert _nos(p, e) == TODOS
    h.executar(_mudar_uma(e))
    solta = copy.deepcopy(e)
    solta.numeracao_metalica.clear()
    assert _nos(p, solta)["DET. 03"] == 1                                        # como era: o nó 03 passava a ser outro
    assert _nos(p, e) == {"DET. 01": 3, "DET. 02": 3, "DET. 03": 3, "DET. 04": 4, "DET. 05": 1, "DET. 06": 1, **{f"DET. {k:02d}": 2 for k in range(7, 11)},
                          **{f"DET. {k}": 1 for k in range(11, 16)}}         # os três da viga e as duas chapas de nó que ela recebe
    obra = md.montar(e, p.criterios)
    assert "DET. 11, DET. 12, DET. 13, DET. 14, DET. 15" in " ".join(obra.nomes.avisos())
    assert any("DET. 11" in a for a in md.documentos(e, p.criterios, md.Escolha())[1])
    h.executar(np_.numerar(e, p.criterios))
    assert not md.montar(e, p.criterios).nomes.avisos()
    h.executar(cm.alterar(e, e.pavimentos[-1].vigas[0].id, perfil="W 310 × 38,7"))
    assert _nos(p, e) == TODOS              # voltou ao que era
    h.executar(np_.numerar(e, p.criterios))
    h.executar(cm.alterar(e, e.pavimentos[-1].vigas[1].id, perfil="W 360 × 44,6"))
    assert min(int(n[5:]) for n in _nos(p, e).keys() - TODOS.keys()) == 16       # 11 a 15 já foram usados


def test_chapa_de_no_tipica_fica_com_a_marca_quando_muda(numerado):
    """A chapa de nó dos contraventamentos não está no modelo e nasce em cada montagem: o lugar dela é que segura a marca. Mais grossa, ela muda de forma e
    continua ch1, ch2…"""
    from estructo.aco import fabricacao as fb
    from estructo.modelo import Criterio
    p, e, h = numerado
    antes = fb.fabricacao(e, p.criterios)
    das_tipicas = {m: c.t for c, m in antes.chapas.items() if m in antes.chapas_de_no}
    assert len(das_tipicas) >= 4 and set(das_tipicas.values()) == {9.5}
    p.criterios = [*p.criterios, Criterio("metalicas_detalhe_chapa_simples", 12.5)]
    depois = fb.fabricacao(e, p.criterios)
    assert {m: c.t for c, m in depois.chapas.items() if m in depois.chapas_de_no} == {m: 12.5 for m in das_tipicas}


def test_chapa_de_no_tipica_fica_com_a_marca_na_copia_do_edificio():
    """Os ids de dentro do lugar da chapa trocam todos com os do edifício copiado."""
    from estructo.aco import fabricacao as fb
    p, e = galpao()
    lugares = set(fb.nos_da_fabricacao(e, p.criterios).onde.values())
    ids = sorted({i for x in lugares for i in x.split("/") if len(i) == 36})
    n = mf.NumeracaoMetalica([mf.MarcaFixa("ch1", mf.CHAPA, "", sorted(lugares))])
    mf.trocar_ids(n, {i: f"novo{k}" for k, i in enumerate(ids)})
    assert ids and lugares and not any(i in x for x in n.marcas[0].pecas for i in ids)


def test_calco_do_x_fica_com_o_nome_depois_de_numerar():
    """O calço das cantoneiras em X não está no modelo e nasce em cada montagem: numerada a obra, os nomes ficam e não há o que numerar de novo."""
    from test_macros_metalicas_met20d import _completo
    p, e, *_x = _completo()
    h = cm.Historico(p)
    antes = _nos(p, e)
    h.executar(np_.numerar(e, p.criterios))
    assert _nos(p, e) == antes and not md.montar(e, p.criterios).nomes.avisos()
    with pytest.raises(cm.ComandoRecusado):
        np_.numerar(e, p.criterios)


def test_desenho_do_no_e_nome_na_planta_sao_o_mesmo(numerado):
    p, e, h = numerado
    h.executar(_mudar_uma(e))
    docs, _avisos = md.documentos(e, p.criterios)
    nomes = {d.nome for d in docs}
    assert {f"Detalhe {k:02d}" for k in range(1, 7)} <= nomes and "Base 01" in nomes


def test_nomes_vao_na_copia_do_edificio(numerado):
    p, e, h = numerado
    h.executar(_mudar_uma(e))
    h.executar(np_.numerar(e, p.criterios))
    novo = duplicar_edificio(p, e, "Cópia")
    assert _nos(p, novo) == _nos(p, e) and not md.montar(novo, p.criterios).nomes.avisos()


def test_do_zero_recomeca_os_nos(numerado):
    p, e, h = numerado
    h.executar(_mudar_uma(e))
    solta = copy.deepcopy(e)
    solta.numeracao_metalica.clear()
    h.executar(np_.numerar(e, p.criterios, do_zero=True))
    assert _nos(p, e) == _nos(p, solta)


class _Coisa:
    def __init__(self, **campos):
        self.__dict__.update(campos)


def _peca(i):
    return _Coisa(elemento_id=i, elementos=(), perfil="W")


def test_torre_nova_nao_toma_o_numero_de_um_no(numerado):
    """A torre vem antes dos nós na sequência; lançada depois da numeração, leva o próximo número livre, o 11."""
    p, e, _h = numerado
    obra = md.montar(e, p.criterios)
    torre = _Coisa(pilares=[_peca("t1"), _peca("t2")], vigas=[], numero=1)
    ligacoes = md.ml.detalhes(md.mc.nos(obra.cena), 2)
    assert [t.numero for t in ligacoes] == list(range(2, 12))                            # sem numeração guardada, seriam estes
    nm.fixar(e, [torre], ligacoes, [])
    assert torre.numero == 11 and [t.numero for t in ligacoes] == list(range(1, 11))


def test_torre_que_ganha_um_pilar_fica_com_o_numero():
    guardada = [mf.MarcaFixa("DETALHE 01", mf.TORRE, "", ["a", "b", "c", "d"])]
    g = [nm.Grupo(mf.TORRE, None, ["a", "b", "c", "e", "f"], "")]
    nm._resolver(g, guardada, {1})
    assert g[0].numero == 1 and not g[0].mudou


def test_obra_numerada_antes_dos_nomes_dos_nos_avisa(numerado):
    p, e, h = numerado
    n = e.numeracao_metalica[0]
    n.marcas = [m for m in n.marcas if m.classe in (mf.PECA, mf.CHAPA)]
    obra = md.montar(e, p.criterios)
    assert obra.nomes.faltam and "provisórios" in obra.nomes.avisos()[0]
    h.executar(np_.numerar(e, p.criterios))
    assert not md.montar(e, p.criterios).nomes.faltam


def test_escala_escolhida_segue_o_nome(numerado):
    """O detalhe 03 em 1:7; em cada mudança de viga ele continua com quem ficou com o nome."""
    p, e, h = numerado
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    doc = next(d for d in e.documentos if d.nome == "Detalhe 03")
    h.executar(ms.diferenca(e, doc, ms.na_escala(e, p.criterios, doc, 7)))
    for pav in e.pavimentos[1:]:
        for v in pav.vigas[:4]:
            h.executar(cm.alterar(e, v.id, perfil="W 310 × 52,0" if v.perfil != "W 310 × 52,0" else "W 310 × 38,7"))
            obra = md.montar(e, p.criterios)
            assert "DET. 03" not in {t.nome for t in obra.ligacoes} or obra.o.escalas == {"Detalhe 03": 7}
            h.desfazer()


def test_grupo_dividido_ao_meio_fica_com_a_parte_que_nao_mudou():
    """Quatro nós; dois mudam de forma: o número fica com os dois de forma guardada, mesmo vindo depois na lista."""
    guardada = [mf.MarcaFixa("DET. 01", mf.NO, "a", ["1", "2", "3", "4"])]
    novos = [nm.Grupo(mf.NO, None, ["1", "2"], "b"), nm.Grupo(mf.NO, None, ["3", "4"], "a")]
    nm._resolver(novos, guardada, {1})
    assert [(g.numero, g.novo, g.mudou) for g in novos] == [(2, True, False), (1, False, False)]
    todos = [nm.Grupo(mf.NO, None, ["1", "2", "3", "4"], "b")]
    nm._resolver(todos, guardada, {1})
    assert (todos[0].numero, todos[0].mudou) == (1, True)


# --- a marca à mão --------------------------------------------------------------------------------------------------------
def test_trocar_marca_leva_o_desenho_junto(numerado):
    p, e, h = numerado
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    desenho = next(d for d in e.documentos if d.nome == "VM.1")
    h.executar(np_.trocar_marca(e, mf.PECA, "VM.1", "V-10A", p.criterios))
    marcas = {x.marca: x for x in np_.linhas(e, p.criterios)}
    assert marcas["V-10A"].situacao == nu.FIXA and marcas["VM.1"].situacao == np_.FORA and marcas["VM.2"].situacao == nu.FIXA
    achado = next(d for d in e.documentos if d.id == desenho.id)
    assert achado.nome == "V-10A" and achado.desatualizado
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    achado = next(d for d in e.documentos if d.id == desenho.id)                 # o mesmo desenho, refeito no lugar
    assert not achado.desatualizado and "V-10A" in repr(achado.objetos) and "VM.1" not in repr(achado.objetos)
    h.executar(np_.trocar_marca(e, mf.PECA, "V-10A", "VM.1", p.criterios))        # arrependimento
    assert {x.marca: x.situacao for x in np_.linhas(e, p.criterios)}["VM.1"] == nu.FIXA


def test_a_marca_a_mao_continua_depois_de_mudar_e_numerar(numerado):
    p, e, h = numerado
    h.executar(np_.trocar_marca(e, mf.PECA, "VM.1", "V-10A", p.criterios))
    h.executar(_mudar_uma(e))
    h.executar(np_.numerar(e, p.criterios))
    marcas = {x.marca: x.situacao for x in np_.linhas(e, p.criterios)}
    assert marcas["V-10A"] == nu.FIXA and marcas["VM.1"] == np_.FORA


def test_trocar_marca_leva_a_peca_simples_e_recusa_nome_de_outro_desenho(numerado):
    p, e, h = numerado
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    simples = md.peca_simples(e, p.criterios, "VM.1")
    h.executar(cm.criar(e, simples))
    h.executar(np_.trocar_marca(e, mf.PECA, "VM.1", "V-10A", p.criterios))
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    achado = next(d for d in e.documentos if d.id == simples.id)
    # o perfil tem a marca dele (AS.2w): o desenho guarda o nome e passa a dizer o conjunto com a marca nova
    assert achado.nome == simples.nome != "V-10A" and "V-10A" in repr(achado.objetos) and "VM.1" not in repr(achado.objetos)
    copia = copy.deepcopy(next(d for d in e.documentos if d.nome == "VM.2"))
    copia.id, copia.nome = "copia", "V-20"
    e.documentos.append(copia)
    with pytest.raises(cm.ComandoRecusado, match="já existe um desenho"):
        np_.trocar_marca(e, mf.PECA, "VM.2", "V-20", p.criterios)


def test_peca_unica_que_muda_e_guarda_a_marca_nao_passa_em_silencio(numerado):
    """A marca é só dela: avisa na Central e, depois de numerar de novo, o desenho antigo fica com ⚠ até ser refeito."""
    p, e, h = numerado
    v = e.pavimentos[1].vigas[0]
    h.executar(cm.alterar(e, v.id, perfil="W 410 × 38,8"))
    h.executar(np_.numerar(e, p.criterios))
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    h.executar(cm.alterar(e, v.id, perfil="W 410 × 46,1"))
    mudou = [a.mensagem.split()[0] for a in np_.avisos_da_central(p, e) if a.codigo == "ACO-05"]
    assert "VM.3" in mudou
    h.executar(np_.numerar(e, p.criterios))
    velhos = {d.nome for d in e.documentos if d.desatualizado}
    assert "VM.3" in velhos and "VM.1" not in velhos
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    assert not any(d.desatualizado for d in e.documentos)


def test_desenho_ja_refeito_perde_o_sinal_na_geracao_seguinte(numerado):
    p, e, h = numerado
    for v in (v for pav in e.pavimentos for v in pav.vigas if v.perfil == "W 310 × 38,7"):
        h.executar(cm.alterar(e, v.id, perfil="W 310 × 52,0"))
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    h.executar(np_.numerar(e, p.criterios))
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    assert not any(d.desatualizado for d in e.documentos)


def test_so_a_caixa_das_letras(numerado):
    p, e, h = numerado
    h.executar(np_.trocar_marca(e, mf.PECA, "VM.1", "Vm.1", p.criterios))
    marcas = [x.marca for x in np_.linhas(e, p.criterios)]
    assert "Vm.1" in marcas and "VM.1" not in marcas


@pytest.mark.parametrize(("classe", "marca", "nova", "motivo"), [
    (mf.PECA, "VM.1", "VM.2", "já é a marca"), (mf.PECA, "VM.1", "tp1", "já é a marca"), (mf.PECA, "VM.1", "10", "começa com letra"),
    (mf.PECA, "VM.1", "V 1", "começa com letra"), (mf.PECA, "VM.1", "VM.1", "a mesma"), (mf.PECA, "XX9", "V9", "não é uma marca")])
def test_marca_a_mao_recusada(numerado, classe, marca, nova, motivo):
    p, e, _h = numerado
    with pytest.raises(cm.ComandoRecusado, match=motivo):
        np_.trocar_marca(e, classe, marca, nova, p.criterios)


def test_marca_que_ja_saiu_em_outra_peca_e_recusada(numerado):
    p, e, h = numerado
    h.executar(np_.trocar_marca(e, mf.PECA, "VM.1", "V-10A", p.criterios))
    with pytest.raises(cm.ComandoRecusado, match="já saiu"):
        np_.trocar_marca(e, mf.PECA, "VM.2", "VM.1", p.criterios)


def test_antes_de_numerar_nao_se_troca():
    p, e = galpao()
    with pytest.raises(cm.ComandoRecusado, match="numere"):
        np_.trocar_marca(e, mf.PECA, "VM.1", "V-1", p.criterios)


def test_trocar_marca_de_chapa_pela_ia(numerado):
    from estructo.aplicacao import catalogo as cat
    _p, e, h = numerado
    h.executar(cat.CATALOGO["trocar_marca"].funcao(e, "tp1", "CT-1", chapa=True))
    assert "CT-1" in fb.fabricacao(e).chapas.values()


# --- os avisos ----------------------------------------------------------------------------------------------------------
def test_central_so_fala_da_obra_numerada():
    p, e = galpao()
    h = cm.Historico(p)

    def daqui():
        return [a for a in av.montar_central(p, e).avisos(origem=av.ESTRUTURA_METALICA) if a.codigo in ("ACO-05", "ACO-06", "ACO-07")]
    assert not daqui()
    h.executar(np_.numerar(e, p.criterios))
    assert not daqui()
    viga = e.pavimentos[-1].vigas[0]
    h.executar(_mudar_uma(e))
    codigos = {a.codigo for a in daqui()}
    assert "ACO-06" in codigos and any(a.elemento_id == viga.id and "era VM.1" in a.mensagem for a in daqui())
    assert len({a.chave for a in daqui()}) == len(daqui())


def test_gerar_detalhamento_avisa_e_numera(qapp):
    from estructo_ui.janelas.gerar_metalica import EscolhaMetalica
    p, e = galpao()
    h = cm.Historico(p)

    def painel():
        return EscolhaMetalica(e, md.montar(e, p.criterios), p.criterios_pranchas)
    w = painel()
    assert "provisórias" in w.aviso_das_marcas.text() and not w.numerar.isHidden() and not w.numerar.isChecked()
    h.executar(np_.numerar(e, p.criterios))
    w = painel()
    assert w.aviso_das_marcas.isHidden() and w.numerar.isHidden()
    h.executar(_mudar_uma(e))
    assert "desde a última numeração" in painel().aviso_das_marcas.text()


def test_trocar_marca_na_tela(qapp, numerado, monkeypatch):
    from PySide6.QtWidgets import QInputDialog

    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
    p, e, h = numerado
    j = JanelaPecasEConjuntos(p, e, lambda d: (h.executar(d), True)[1], marcas=True)
    m = j.marcas
    assert not m.botao_marca.isEnabled()
    m.tabela.selectRow(next(k for k, x in enumerate(m.linhas) if x.marca == "VM.1"))
    assert m.botao_marca.isEnabled()
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("VM.2", True))
    assert not m.pedir_marca() and "já é a marca" in m.lembrete.text()
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("V-1", True))
    assert m.pedir_marca() and any(x.marca == "V-1" for x in m.linhas)
