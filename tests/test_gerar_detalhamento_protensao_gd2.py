"""GD.2 (Eng. Rodrigo, 11/12/2026): os cabos de protensão saem do processamento global e passam ao «Gerar
detalhamento», etapa Protensão (cabos das lajes pelas RPUs e vigas protendidas com os cabos, um desfazer). O global
arma a passiva da protendida com a tarja «CABOS NÃO GERADOS». D-1990: RPU mudada depois do global → aviso, sem
bloquear. Oráculo: as regras do pedido, conferidas à mão (que tipos o global detalha, que aviso sai)."""
from __future__ import annotations

from estructo import execucao_global as eg
from estructo import processamento as prc
from estructo.aplicacoes import vigas_do_modelo as vm
from estructo.desenho import etapas_detalhamento as ed_
from estructo.modelo import comandos as cm

from test_lajes_protendidas_cabos import _edificio_com_rpu


def test_global_nao_detalha_os_cabos():
    assert "cabos_lajes" not in eg.tipos_a_detalhar(("vigas", "lajes", "pilares", "fundacoes", "escadas"))
    assert "cabos_lajes" not in eg.DETALHES_DO_GRUPO["lajes"]


def test_viga_protendida_sem_cabos_no_bloco(monkeypatch):
    from estructo.protensao import desenho as pdes
    pedidos = []
    monkeypatch.setattr(pdes, "documento", lambda *a, com_cabos=None, **k: pedidos.append(com_cabos))
    desenhar = vm._desenho_protendida(None, None, False, {})
    desenhar("V1")
    with vm.sem_cabos():
        vm._desenho_protendida(None, None, False, {})("V1")
        desenhar("V1")                                   # o desenho já montado também obedece ao bloco
    vm._desenho_protendida(None, None, False, {})("V1")
    # fora do bloco: None (pelo `Viga.cabos_gerados`); dentro: False (passiva com a tarja)
    assert pedidos == [None, False, False, None]


def test_etapa_protensao_gera_os_cabos_num_desfazer_e_avisa_rpu_depois_do_global():
    proj, ed, pav, r = _edificio_com_rpu()
    # sem global conhecido: aviso D-1990 (conservador), cabos gerados assim mesmo
    res = ed_.protensao(proj, ed, assinaturas_do_global=None)
    assert any("D-1990" in a and pav.nome in a for a in res.avisos)
    assert pav.cabos_laje == []                                   # nada muda antes de executar
    h = cm.Historico(proj)
    h.executar(res.diferenca)
    assert len(pav.cabos_laje) == 4
    assert any(isinstance(d.aplicacao, dict) and d.aplicacao.get("tipo") == "cabos_laje" for d in ed.documentos)
    h.desfazer()
    assert pav.cabos_laje == []
    # global com o modelo de agora: sem aviso; RPU mexida depois: aviso
    agora = prc.assinaturas(ed, proj.criterios)
    assert not any("D-1990" in a for a in ed_.protensao(proj, ed, assinaturas_do_global=agora).avisos)
    h.executar(cm.alterar(ed, r.id, perfil=[(0.0, 10.0, 0.0), (100.0, 4.0, 0.0)]))
    assert any("depois do último" in a for a in ed_.protensao(proj, ed, assinaturas_do_global=agora).avisos)


def test_sem_protensao_a_etapa_nao_faz_nada():
    proj, ed, pav, r = _edificio_com_rpu()
    pav.rpus = []
    res = ed_.protensao(proj, ed)
    assert res.diferenca.vazia and res.avisos == []
