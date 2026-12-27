"""Vistas salvas da vista 3D (pedido do Eng. Rodrigo de 28/11/2026, painel «Vistas» do Trimble Connect).

Oráculos: o estado guardado é o da cena (conferido campo a campo contra o que o teste montou), volta igual do arquivo
JSON e aplicado numa cena nova reproduz o mesmo corte (distância de um ponto conhecido ao plano, calculada à mão),
a mesma visibilidade e a mesma câmera.
"""
from __future__ import annotations

import json
import math

import pytest

from estructo.cena3d import MODOS, CaixaCorte, Cena3D, PlanoCorte, RegiaoCorte
from estructo.modelo.anotacoes import Anotacao, Marcacao, validar_anotacao
from estructo.modelo.estado_vista import (MODOS_3D, camera_de_dados, completar, corte_de_dados, corte_para_dados,
                                          estado_da_cena, validar_estado)
from estructo.modelo.vistas_salvas import VistaSalva, mover, nome_livre, validar_vista_salva, validar_vistas

CAM = {"foco": (1.0, 2.0, 3.0), "posicao": (11.0, -8.0, 13.0), "cima": (0.0, 0.0, 1.0), "ortogonal": True,
       "campo": 49.0, "escala": 12.5}


def test_modos_iguais_aos_da_cena():
    assert set(MODOS_3D) == set(MODOS)


@pytest.mark.parametrize("corte", [
    None,
    PlanoCorte((1.0, 2.0, 3.0), (0.0, 0.0, -1.0)),
    CaixaCorte((-1.0, -2.0, 0.0), (4.0, 5.0, 6.0)),
    RegiaoCorte((PlanoCorte((0.0, 0.0, 0.0), (0.0, 1.0, 0.0)), PlanoCorte((3.0, 0.0, 0.0), (-1.0, 0.0, 0.0))),
                "A", (0.0, 1.0, 0.0)),
])
def test_corte_vai_e_volta(corte):
    dados = json.loads(json.dumps(corte_para_dados(corte, "Z")))
    assert validar_estado({"corte": dados}) == []
    from estructo.modelo.estado_vista import estado_do_arquivo
    assert corte_de_dados(estado_do_arquivo({"corte": dados})["corte"]) == corte


def test_plano_guarda_o_botao_e_a_distancia():
    # plano z = 3 mantendo o lado de baixo (normal −Z): o ponto (0, 0, 1) está 2 m do lado mantido (à mão: (3 − 1)·1)
    d = corte_para_dados(PlanoCorte((1.0, 2.0, 3.0), (0.0, 0.0, -1.0)), "Z")
    assert d["direcao"] == "Z"
    assert corte_de_dados(d).distancia((0.0, 0.0, 1.0)) == pytest.approx(2.0)
    assert corte_para_dados(PlanoCorte((0, 0, 0), (1, 0, 0)), "qualquer")["direcao"] == "Livre"


@pytest.mark.parametrize("estado, trecho", [
    ({"corte": {"tipo": "caixa", "minimo": (0, 0, 0), "maximo": (1, 0, 1)}}, "caixa de corte vazia"),
    ({"corte": {"tipo": "plano", "ponto": (0, 0, 0), "normal": (0, 0, 0)}}, "normal nula"),
    ({"corte": {"tipo": "outro"}}, "corte inválido"),
    ({"modo": "andar"}, "modo do 3D desconhecido"),
    ({"opacidades": {"p1": 0.0}}, "opacidades inválidas"),
    ({"cores": {"p1": (1.2, 0, 0)}}, "cores inválidas"),
    ({"isolados": "p1"}, "isolados inválidos"),
    ({"zoom": 2}, "campos desconhecidos"),
])
def test_estado_invalido(estado, trecho):
    assert any(trecho in e for e in validar_estado(estado))


def test_estado_vazio_e_completo():
    assert validar_estado({}) == [] and validar_estado(None) == []
    c = completar({"modo": "isolado"})
    assert c["modo"] == "isolado" and c["corte"] == {} and c["isolados"] is None and c["ifc_ocultos"] == []


def test_camera_de_dados_em_graus():
    c = camera_de_dados(CAM)
    assert c.alvo == (1.0, 2.0, 3.0) and c.ortogonal and c.escala_ortogonal == 12.5
    assert c.campo_visao == pytest.approx(math.radians(49.0))


def test_estado_da_cena_e_aplicar_numa_cena_nova():
    from estructo.modelo import arquivo
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    e = projeto.edificios[0]
    cena = Cena3D()
    cena.carregar(e)
    ids = sorted(cena.por_elemento)
    assert len(ids) >= 3
    a, b, c = ids[:3]
    pav = sorted(e.pavimentos, key=lambda p: p.cota)[0].id
    cena.definir_modo("vizinhos", pav)
    cena.ocultar([a])
    cena.definir_transparencia([b], True, 0.4)
    cena.definir_cor([c], (1.0, 0.0, 0.5))
    cena.cortar(CaixaCorte((-1.0, -1.0, -1.0), (5.0, 5.0, 2.0)))
    estado = estado_da_cena(cena, ifc_ocultos=["ifc2", "ifc1"])
    assert estado == {"corte": {"tipo": "caixa", "minimo": (-1.0, -1.0, -1.0), "maximo": (5.0, 5.0, 2.0)},
                      "modo": "vizinhos", "pavimento": pav, "ocultos": [a], "isolados": None,
                      "transparentes": [b], "opacidades": {b: 0.4}, "cores": {c: [1.0, 0.0, 0.5]},
                      "ifc_ocultos": ["ifc1", "ifc2"], "fantasma": False, "opacidade_modelos": 1.0,
                      "exibicao": "opaco"}
    assert validar_estado(estado) == []
    cena.isolar([b, c])
    assert estado_da_cena(cena)["isolados"] == sorted([b, c])


def test_nome_livre_e_mover():
    vistas = [VistaSalva("Vista 1", CAM), VistaSalva("Fachada", CAM), VistaSalva("vista 3", CAM)]
    assert nome_livre(vistas) == "Vista 4"
    assert nome_livre([]) == "Vista 1"
    assert mover(vistas, vistas[2].id, -1) and [v.nome for v in vistas] == ["Vista 1", "vista 3", "Fachada"]
    assert not mover(vistas, vistas[0].id, -1)
    assert not mover(vistas, "nao-existe", 1)


def test_validar_vista_salva():
    ok = VistaSalva("Fachada", CAM, {"modo": "edificio"}, [Marcacao("Seta", [(0, 0, 0), (1, 1, 1)])])
    assert validar_vista_salva(ok) == []
    assert any("sem nome" in e for e in validar_vista_salva(VistaSalva("  ", CAM)))
    assert any("sem câmera" in e for e in validar_vista_salva(VistaSalva("X")))
    assert any("modo do 3D" in e for e in validar_vista_salva(VistaSalva("X", CAM, {"modo": "voo"})))
    assert any("Duas vistas" in e for e in validar_vistas([VistaSalva("A", CAM), VistaSalva("a ", CAM)]))


def test_vista_salva_e_estado_da_anotacao_vao_e_voltam_do_arquivo():
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto, validar
    from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
    estado = {"corte": {"tipo": "plano", "ponto": (1.0, 2.0, 3.0), "normal": (0.0, 1.0, 0.0), "direcao": "Y"},
              "modo": "edificio", "pavimento": "", "ocultos": ["v1@p#1"], "isolados": None, "transparentes": [],
              "opacidades": {}, "cores": {"p1": (0.2, 0.4, 0.6)}, "ifc_ocultos": ["m1"]}
    e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    e.vistas_salvas.append(VistaSalva("Fachada norte", CAM, estado, [Marcacao("Nuvem", [(0, 0, 0), (2, 0, 3)])],
                                      miniatura="iVBORw0KGgo=", autor="Rodrigo", data="28/11/2026"))
    e.anotacoes.append(Anotacao("Furo na viga", origem="Vista 3D", disciplina="EST × HID", camera=CAM, estado=estado))
    p = Projeto(obra=Obra("X", autores=["Rodrigo"]), edificios=[e])
    lido = de_dicionario(json.loads(json.dumps(para_dicionario(p)))).edificios[0]
    v = lido.vistas_salvas[0]
    assert (v.nome, v.camera, v.estado, v.miniatura, v.autor) == ("Fachada norte", CAM, estado, "iVBORw0KGgo=",
                                                                   "Rodrigo")
    assert v.marcacoes[0].pontos[1] == (2, 0, 3)
    assert lido.anotacoes[0].estado == estado and validar_anotacao(lido.anotacoes[0]) == []
    assert not [x for x in validar(de_dicionario(para_dicionario(p))) if "vistas_salvas" in x.caminho]


def test_vistas_salvas_fora_da_assinatura_e_do_template():
    from estructo.processamento import FORA_DA_ASSINATURA
    assert "vistas_salvas" in FORA_DA_ASSINATURA
