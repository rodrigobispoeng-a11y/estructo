"""PB.4 (T.13): a volta do TQS atualiza o edifício original (`estructo.tqs.atualizar_original`).

Oráculos à mão (unidades: o pacote em cm/tf, o Estructo em m/kN; 1 tf = 9,80665 kN, D-17):
- Volta pela pasta do TQS (LDF inventado no formato real, como em `test_tqs_conferir_ida`): no TQS, VC1 passou de
  20/50 para 20/60, LC1 de 12 para 15 cm e PA de 20/20 para 20/30 com BASE 10,15 (centro no nó 1, (0; 0)). O original
  fica com VC1 h = 0,60 m, LC1 espessura 0,15 m, PA lance da Cobertura 0,20 × 0,30 m e o centro em (0; 0).
- Três vias: no TQS VC1 b 20 → 25 cm e no Estructo, depois do envio, 20 → 22 cm: conflito, fica 0,22 m. LC1 rebaixo
  0 → 5 cm só no TQS: 0,05 m.
- Viga alinhada pela face inferior (b = 0,20 m: centroide 0,10 m à esquerda do eixo lançado (0; 0) → (5; 0), ou seja
  em y = 0,10): o TQS move o eixo do centroide para y = 20 cm; a linha lançada vai para y = 0,20 − 0,10 = 0,10 m, com
  o alinhamento mantido.
- Carga por área de 1 kN/m² = 0,101972 tf/m² volta 0,10 do TQS (duas casas, D-1110): não é mudança. Volta 0,20 tf/m²:
  0,20 × 9,80665 = 1,96133 kN/m².
"""
from __future__ import annotations

import copy

import pytest

from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import comandos as cmd
from estructo.modelo.elementos import (
    CargaAplicada,
    Laje,
    LancePilar,
    Pilar,
    Viga,
    _novo_id,
)
from estructo.tqs import atualizar_original as ao
from estructo.tqs import ida
from estructo.tqs.edificio_pasta import importar, ler_pasta
from tests.test_tqs_conferir_ida import LDF_COB, origem, pasta_montada


def _executar(e, dif):
    proj = Projeto()
    proj.edificios.append(e)
    return cmd.Historico(proj).executar(dif)


def _pav(e, nome):
    return next(p for p in e.pavimentos if p.nome == nome)


def _viga(e, nome):
    return next(v for p in e.pavimentos for v in p.vigas if v.nome == nome)


def _montado_de(e):
    """O «edifício lido do TQS» simulado: cópia com ids novos (o TQS não guarda os do Estructo)."""
    m = copy.deepcopy(e)
    m.id = _novo_id()
    for p in m.pavimentos:
        for x in (*p.vigas, *p.lajes):
            x.id = _novo_id()
    for x in m.pilares:
        x.id = _novo_id()
    return m


def test_volta_pela_pasta_do_tqs_atualiza_secoes_e_espessura(tmp_path):
    e = origem()
    base = ida.pacote(e)
    ldf = (LDF_COB.replace("VC1 S1 20.0/50.0", "VC1 S1 20.0/60.0").replace("LC1 12.000", "LC1 15.000")
           .replace("PA R 20.000/20.000 BASE 10.000000,10.000000", "PA R 20.000/30.000 BASE 10.000000,15.000000"))
    montado, _ = importar(ler_pasta(pasta_montada(tmp_path, ldf_cob=ldf)), 30.0)
    plano = ao.planejar(e, base, ida.pacote(montado), montado)
    assert plano.conflitos == 0 and not plano.diferenca.criados and not plano.diferenca.apagados
    _executar(e, plano.diferenca)
    assert _viga(e, "VC1").h == pytest.approx(0.60)
    assert _viga(e, "VB1").h == pytest.approx(0.50)                       # o TQS não mudou: intacta
    laje = _pav(e, "Cobertura").lajes[0]
    assert laje.espessura == pytest.approx(0.15)
    pa = next(p for p in e.pilares if p.nome == "PA")
    lance = pa.lances[0]
    assert (lance.b, lance.h) == (pytest.approx(0.20), pytest.approx(0.30))
    assert (pa.x, pa.y) == (pytest.approx(0.0, abs=1e-9), pytest.approx(0.0, abs=1e-9))
    textos = [t for r, t in plano.linhas if r == "Muda"]
    assert any("VC1: h (cm) 50 → 60" in t for t in textos) and any("LC1: espessura (cm) 12 → 15" in t for t in textos)


def test_tres_vias_conflito_fica_o_do_estructo_e_um_desfazer():
    e = origem()
    base = ida.pacote(e)
    montado = _montado_de(e)
    _viga(montado, "VC1").b = 0.25
    _pav(montado, "Cobertura").lajes[0].rebaixo = 0.05
    _viga(e, "VC1").b = 0.22                         # o usuário mexeu depois do envio
    plano = ao.planejar(e, base, ida.pacote(montado), montado)
    assert plano.conflitos == 1
    assert any(r == "Conflito" and "VC1: b (cm)" in t and "fica o do Estructo" in t for r, t in plano.linhas)
    proj = Projeto()
    proj.edificios.append(e)
    h = cmd.Historico(proj)
    h.executar(plano.diferenca)
    assert _viga(e, "VC1").b == pytest.approx(0.22)
    assert _pav(e, "Cobertura").lajes[0].rebaixo == pytest.approx(0.05)
    h.desfazer()
    assert _pav(e, "Cobertura").lajes[0].rebaixo == pytest.approx(0.0)


def test_novo_no_tqs_e_criado_e_apagado_no_tqs_e_apagado():
    e = origem()
    base = ida.pacote(e)
    montado = _montado_de(e)
    cob = _pav(montado, "Cobertura")
    cob.vigas.append(Viga("VC2", b=0.20, h=0.40, pontos=[(5.0, 0.0), (4.895, 4.0)]))
    _pav(montado, "Fundação").vigas.clear()           # VB1 apagada no TQS
    plano = ao.planejar(e, base, ida.pacote(montado), montado)
    tipos = sorted((x.tipo, x.objeto.nome) for x in plano.diferenca.criados)
    assert tipos == [("Viga", "VC2")]
    assert [x.objeto.nome for x in plano.diferenca.apagados] == ["VB1"]
    assert plano.sem_apagar().apagados == ()
    _executar(e, plano.diferenca)
    assert [v.nome for v in _pav(e, "Cobertura").vigas] == ["VC1", "VC2"] and _pav(e, "Fundação").vigas == []
    assert _viga(e, "VC2").id != _viga(montado, "VC2").id


def test_viga_renomeada_no_tqs_casa_pelo_eixo():
    """PB.2b: viga que não se chama V<n> vai com outro número e o nome como título; o LDF traz o número."""
    e = origem()
    base = ida.pacote(e)
    montado = _montado_de(e)
    v = _viga(montado, "VC1")
    v.nome, v.h = "V7", 0.55
    plano = ao.planejar(e, base, ida.pacote(montado), montado)
    assert not plano.diferenca.criados and not plano.diferenca.apagados
    _executar(e, plano.diferenca)
    assert _viga(e, "VC1").h == pytest.approx(0.55)


def test_eixo_do_tqs_volta_para_a_linha_lancada_pela_face():
    cob = Pavimento("Cobertura", cota=3.0, pe_direito=3.0, tipo="Cobertura")
    cob.vigas.append(Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)], alinhamento="Face inferior"))
    e = Edificio("E", pavimentos=[cob])
    base = ida.pacote(e)
    assert base["plantas"][0]["vigas"][0]["pontos"] == [[0.0, 10.0], [500.0, 10.0]]
    montado = _montado_de(e)
    tqs = ida.pacote(montado)
    tqs["plantas"][0]["vigas"][0]["pontos"] = [[500.0, 20.0], [250.0, 20.0], [0.0, 20.0]]   # outro sentido e nó
    plano = ao.planejar(e, base, tqs, montado)
    _executar(e, plano.diferenca)
    v = _viga(e, "V1")
    assert v.alinhamento == "Face inferior"
    assert v.pontos == [pytest.approx((0.0, 0.10)), pytest.approx((5.0, 0.10))]


def test_carga_por_area_duas_casas_nao_e_mudanca_e_mudanca_real_aplica():
    e = origem()
    laje = _pav(e, "Cobertura").lajes[0]
    laje.cargas.append(CargaAplicada("Permanente", 1.0))
    base = ida.pacote(e)
    montado = _montado_de(e)
    tqs = ida.pacote(montado)
    cob = next(p for p in tqs["plantas"] if p["nome"] == "Cobertura")
    cob["lajes"][0]["cargas"]["G"] = 0.10
    assert ao.planejar(e, base, tqs, montado).diferenca.vazia
    cob["lajes"][0]["cargas"]["G"] = 0.20
    plano = ao.planejar(e, base, tqs, montado)
    _executar(e, plano.diferenca)
    assert [c.valor for c in laje.cargas] == [pytest.approx(1.96133)]


def test_criterios_do_edificio_so_com_volta_json_e_tres_vias():
    e = origem()
    e.fck_pilares = 30.0
    base = ida.pacote(e)
    montado = _montado_de(e)
    montado.fck_pilares, montado.fck_fundacoes = 40.0, 35.0
    e.fck_fundacoes = 25.0                            # mudou no Estructo depois do envio
    sem = ao.planejar(e, base, ida.pacote(montado), montado)
    assert sem.criterios == [] and any("volta.json" in t for _, t in sem.linhas)
    com = ao.planejar(e, base, ida.pacote(montado), montado, com_criterios=True)
    assert com.criterios == [("fck_pilares", 40.0)] and com.conflitos == 1
    ao.aplicar_criterios(e, com.criterios)
    assert (e.fck_pilares, e.fck_fundacoes) == (40.0, 25.0)


def test_ida_sem_ids_ou_de_outro_edificio_recusa():
    e = origem()
    base = ida.pacote(e)
    velho = copy.deepcopy(base)
    del velho["edificio"]["id"]
    with pytest.raises(ValueError, match="anterior à PB.4"):
        ao.planejar(e, velho, base, e)
    with pytest.raises(ValueError, match="não deste"):
        ao.planejar(origem(), base, base, e)


def test_ida_leva_os_ids():
    e = origem()
    pac = ida.pacote(e)
    assert pac["edificio"]["id"] == e.id
    assert [p["id"] for p in pac["plantas"]] == [p.id for p in e.pavimentos]
    assert {p["id"] for p in pac["pilares"]} == {p.id for p in e.pilares}
    assert pac["plantas"][1]["vigas"][0]["id"] == _viga(e, "VC1").id
    assert pac["plantas"][1]["lajes"][0]["id"] == _pav(e, "Cobertura").lajes[0].id


def test_sem_mudanca_no_tqs_nada_a_fazer():
    e = origem()
    montado = _montado_de(e)
    plano = ao.planejar(e, ida.pacote(e), ida.pacote(montado), montado)
    assert plano.vazia and plano.linhas[0] == ("Resultado", "nada mudou no TQS em relação ao envio")


def test_pilar_movido_no_tqs_com_insercao_de_canto():
    """PA 0,20 × 0,20 inserido pelo canto 1 em (0; 0): centro (0,10; 0,10); o TQS move o centro para (15; 10) cm: x
    passa a 0,05 m, y fica 0."""
    e = origem()
    pa = next(p for p in e.pilares if p.nome == "PA")
    pa.insercao = "Canto 1"
    base = ida.pacote(e)
    assert next(p for p in base["pilares"] if p["nome"] == "PA")["lances"][0]["centro"] == [10.0, 10.0]
    montado = _montado_de(e)
    tqs = ida.pacote(montado)
    next(p for p in tqs["pilares"] if p["nome"] == "PA")["lances"][0]["centro"] = [15.0, 10.0]
    plano = ao.planejar(e, base, tqs, montado)
    _executar(e, plano.diferenca)
    assert (pa.x, pa.y) == (pytest.approx(0.05), pytest.approx(0.0, abs=1e-9))


def test_lance_pilar_criado_no_tqs():
    e = origem()
    base = ida.pacote(e)
    montado = _montado_de(e)
    fund, cob = _pav(montado, "Fundação"), _pav(montado, "Cobertura")
    montado.pilares.append(Pilar("PD", x=0.0, y=4.0, insercao="Centro", nasce_pavimento_id=fund.id,
                                 morre_pavimento_id=cob.id, lances=[LancePilar(cob.id, 0.2, 0.2)]))
    plano = ao.planejar(e, base, ida.pacote(montado), montado)
    _executar(e, plano.diferenca)
    pd = next(p for p in e.pilares if p.nome == "PD")
    assert pd.lances[0].pavimento_id == _pav(e, "Cobertura").id and pd.nasce_pavimento_id == _pav(e, "Fundação").id


def test_laje_nova_no_tqs():
    e = origem()
    base = ida.pacote(e)
    montado = _montado_de(e)
    cob = _pav(montado, "Cobertura")
    cob.vigas.append(Viga("VC2", b=0.20, h=0.50, pontos=[(5.0, 0.0), (4.895, 4.0)]))     # de PB a PC
    cob.lajes.append(Laje("LC2", contorno=[(5, 0), (8, 0), (8, 4), (4.895, 4)], espessura=0.10))
    plano = ao.planejar(e, base, ida.pacote(montado), montado)
    assert sorted((x.tipo, x.objeto.nome) for x in plano.diferenca.criados) == [("Laje", "LC2"), ("Viga", "VC2")]
    _executar(e, plano.diferenca)
    assert [lj.nome for lj in _pav(e, "Cobertura").lajes] == ["LC1", "LC2"]


def test_pilar_movido_no_estructo_e_secao_mudada_no_tqs_fica_no_lugar_do_estructo():
    """Revisor (PB.4): PA pelo canto 1 em (0; 0), 20 × 20; depois do envio o usuário o leva a x = 0,50 m; o TQS só muda a
    seção para 20 × 30 (centro do TQS (10; 15) cm, o da seção nova no mesmo canto). Fica o centro do Estructo: a seção
    nova com o mesmo centro (0,60; 0,10) → canto 1 em (0,60 − 0,10; 0,10 − 0,15) = (0,50; −0,05)."""
    e = origem()
    pa = next(p for p in e.pilares if p.nome == "PA")
    pa.insercao = "Canto 1"
    base = ida.pacote(e)
    montado = _montado_de(e)
    pm = next(p for p in montado.pilares if p.nome == "PA")
    pm.lances[0].h = 0.30
    tqs = ida.pacote(montado)
    assert next(p for p in tqs["pilares"] if p["nome"] == "PA")["lances"][0]["centro"] == [10.0, 15.0]
    pa.x = 0.50
    plano = ao.planejar(e, base, tqs, montado)
    _executar(e, plano.diferenca)
    assert pa.lances[0].h == pytest.approx(0.30)
    assert (pa.x, pa.y) == (pytest.approx(0.50), pytest.approx(-0.05))


def test_viga_pela_face_alargada_no_tqs_mantem_o_centroide_do_tqs():
    """Revisor (PB.4): V1 «Face inferior», b 0,20, linha em y = 0 → centroide em y = 0,10. O TQS alarga para 30 cm em volta
    do centroide (eixo igual). Linha nova = 0,10 − 0,30/2 = −0,05 m; centroide continua em 0,10."""
    cob = Pavimento("Cobertura", cota=3.0, pe_direito=3.0, tipo="Cobertura")
    cob.vigas.append(Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)], alinhamento="Face inferior"))
    e = Edificio("E", pavimentos=[cob])
    base = ida.pacote(e)
    montado = _montado_de(e)
    tqs = ida.pacote(montado)
    tqs["plantas"][0]["vigas"][0]["b"] = 30.0
    _executar(e, ao.planejar(e, base, tqs, montado).diferenca)
    v = _viga(e, "V1")
    assert v.b == pytest.approx(0.30)
    assert v.pontos == [pytest.approx((0.0, -0.05)), pytest.approx((5.0, -0.05))]
    assert ida.pacote(e)["plantas"][0]["vigas"][0]["pontos"] == [pytest.approx([0.0, 10.0]),
                                                                 pytest.approx([500.0, 10.0])]


def test_numeros_trocados_no_tqs_o_id_fica_com_a_peca_do_lugar():
    """Revisor (PB.4): o TQS chamou de VC1 a viga que era VB1 e vice-versa (mesmos eixos); a VC1 do lugar dela, com h 60
    no TQS, é a que muda: o id segue a posição, não o número."""
    e = origem()
    base = ida.pacote(e)
    montado = _montado_de(e)
    vb, vc = _viga(montado, "VB1"), _viga(montado, "VC1")
    vb.nome, vc.nome = "VC1", "VB1"
    vc.h = 0.60
    plano = ao.planejar(e, base, ida.pacote(montado), montado)
    assert not plano.diferenca.criados and not plano.diferenca.apagados
    _executar(e, plano.diferenca)
    assert (_viga(e, "VC1").h, _viga(e, "VB1").h) == (pytest.approx(0.60), pytest.approx(0.50))


def test_comando_atualizar_o_original_com_ctrl_z(qtbot, tmp_path, monkeypatch):
    """Enviar ao TQS → o TQS muda VC1 para 20/60 e o volta.json traz pilares em C40 → «Atualizar o original» aplica
    os dois; Ctrl+Z desfaz o dos elementos (os critérios ficam com os Dados do edifício)."""
    import json
    from pathlib import Path

    from estructo.modelo import Obra
    from estructo.tqs import volta as vt
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    cm_ = janela.comandos_modelador
    perguntas, mostrado = [], []
    cm_.confirmar_atualizacao_tqs = lambda titulo, linhas: perguntas.append(linhas) or True
    cm_.mostrar_consulta = lambda titulo, linhas, nota="": mostrado.append(linhas)
    cm_.escolher_pasta_trazer = lambda: ""
    assert cm_.atualizar_original_tqs() is False                        # sem projeto
    e = origem()
    janela.definir_projeto(Projeto(obra=Obra("x"), edificios=[e]))
    destino = Path(cm_.enviar_ao_tqs(str(tmp_path / "ida")))
    assert cm_.atualizar_original_tqs() is False                        # ainda não montado no TQS
    pasta = pasta_montada(tmp_path, ldf_cob=LDF_COB.replace("VC1 S1 20.0/50.0", "VC1 S1 20.0/60.0"))
    (destino / "tqs_edificio.json").write_text(json.dumps({"pasta": str(pasta), "processado": True}),
                                               encoding="utf-8")
    monkeypatch.setattr(vt, "PASTA_PADRAO", tmp_path / "volta")
    (tmp_path / "volta").mkdir()
    (tmp_path / "volta" / "EDIF.json").write_text(json.dumps(
        {"formato": vt.FORMATO, "materiais": {"fck_pilares": 40.0}}), encoding="utf-8")
    assert cm_.atualizar_original_tqs() is True
    assert perguntas[-1][0] == ("Resultado", "1 elemento(s) alterado(s), 0 criado(s), 0 apagado(s), 1 critério(s) "
                                             "do edifício, 0 conflito(s)")
    e = janela.projeto.edificios[0]
    assert _viga(e, "VC1").h == pytest.approx(0.60) and e.fck_pilares == 40.0
    janela.pilha_desfazer.undo()
    assert _viga(e, "VC1").h == pytest.approx(0.50)
    janela.pilha_desfazer.redo()
    assert cm_.atualizar_original_tqs() is True                         # de novo: já está como no TQS
    assert mostrado[-1][0] == ("Resultado", "nada mudou no TQS em relação ao envio") and len(perguntas) == 1


def test_carga_de_caso_do_usuario_que_a_volta_nao_le_fica():
    """Rodada PB.4 no TQS (06/12/2026): a laje tinha 0,98 kN/m² no caso do usuário «Paredes» (EST5 no TQS); o LDF lido
    não traz as cargas dos casos adicionais e a volta zerava a do original. Ausente na leitura ≠ zerada: fica 0,98."""
    from estructo.modelo.casos_carga import CasoCarga
    e = origem()
    caso = CasoCarga("Paredes", "Permanente")
    e.casos_carga.append(caso)
    laje = _pav(e, "Cobertura").lajes[0]
    laje.cargas.append(CargaAplicada("Permanente", 0.98, caso=caso.id))
    base = ida.pacote(e)
    montado = _montado_de(e)
    _pav(montado, "Cobertura").lajes[0].cargas.clear()      # o que o LDF devolve
    plano = ao.planejar(e, base, ida.pacote(montado), montado)
    assert plano.diferenca.vazia
    assert ("Aviso", "cargas dos casos Paredes não vieram na leitura do TQS; ficam como estão no Estructo") in plano.linhas
