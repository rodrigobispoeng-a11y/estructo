"""Organizador da vista 3D (28/11/2026).

Oráculos à mão: quatro prismas — P1 no térreo (T) e no tipo (A), V1 no tipo, L1 no tipo. Regra «Pilar»: as duas
peças do P1. Regra «Tipo»: P1@A, V1@A, L1@A. Regra «Pilar» E «Tipo»: só P1@A. Texto «v»: só V1. Regra vazia: nada.
"""
from __future__ import annotations

import pytest

from estructo.cena3d import Cena3D, peca_de
from estructo.geometria.solidos import Prisma
from estructo.modelo.organizador import (GrupoOrganizador, cores_dos_grupos, escondidos_dos_grupos, membros,
                                         nome_livre, validar_grupos)

Q = ((0, 0), (1, 0), (1, 1), (0, 1))
PRISMAS = [Prisma("P1:T:1", "P1", "Pilar", "T", 1, Q, z0=0, z1=3), Prisma("P1:A:1", "P1", "Pilar", "A", 1, Q, z0=3, z1=6),
           Prisma("V1:A:1", "V1", "Viga", "A", 1, Q, z0=5, z1=6), Prisma("L1:A:1", "L1", "Laje", "A", 1, Q, z0=5.9, z1=6)]
NOMES = {"P1": "P1", "V1": "V1", "L1": "L1"}
K = {p.id: peca_de(p) for p in PRISMAS}


def test_regras_e_manual():
    assert membros(GrupoOrganizador("Pilares", tipos=["Pilar"]), PRISMAS, NOMES) == {K["P1:T:1"], K["P1:A:1"]}
    assert membros(GrupoOrganizador("Tipo", pavimentos=["A"]), PRISMAS, NOMES) == {K["P1:A:1"], K["V1:A:1"],
                                                                                   K["L1:A:1"]}
    assert membros(GrupoOrganizador("x", tipos=["Pilar"], pavimentos=["A"]), PRISMAS, NOMES) == {K["P1:A:1"]}
    assert membros(GrupoOrganizador("x", texto=" v "), PRISMAS, NOMES) == {K["V1:A:1"]}
    assert membros(GrupoOrganizador("x"), PRISMAS, NOMES) == frozenset()
    manual = GrupoOrganizador("m", chaves=["V1", K["P1:T:1"], "apagado", "apagado@A#1"], tipos=["Laje"])
    assert not manual.por_regra and membros(manual, PRISMAS) == {"V1", K["P1:T:1"]}    # manual ignora a regra


def test_cor_e_olho_dos_grupos():
    g1 = GrupoOrganizador("Pilares", tipos=["Pilar"], cor=(1.0, 0.0, 0.0))
    g2 = GrupoOrganizador("Tipo", pavimentos=["A"], cor=(0.0, 0.0, 1.0))
    g3 = GrupoOrganizador("Lajes", tipos=["Laje"], visivel=False, cor=(0.0, 1.0, 0.0))
    cores = cores_dos_grupos([g1, g2, g3], PRISMAS, NOMES)
    assert cores == {K["P1:T:1"]: (1.0, 0.0, 0.0), K["P1:A:1"]: (0.0, 0.0, 1.0), K["V1:A:1"]: (0.0, 0.0, 1.0),
                     K["L1:A:1"]: (0.0, 0.0, 1.0)}              # o de baixo vence; o escondido não pinta
    assert escondidos_dos_grupos([g1, g2, g3], PRISMAS, NOMES) == {K["L1:A:1"]}


def test_cena_esconde_e_a_cor_propria_vence():
    cena = Cena3D()
    cena.carregar_solidos(PRISMAS)
    cena.definir_grupos({K["P1:T:1"]: (1.0, 0.0, 0.0), K["V1:A:1"]: (0.0, 0.0, 1.0)}, {K["L1:A:1"]})
    assert {p.id for p in cena.mostrados()} == {"P1:T:1", "P1:A:1", "V1:A:1"}
    cena.definir_cor(["P1"], (0.5, 0.5, 0.5))
    assert cena.cores_efetivas() == {"P1": (0.5, 0.5, 0.5), K["V1:A:1"]: (0.0, 0.0, 1.0)}
    assert cena.renderer.cores == cena.cores_efetivas()
    cena.mostrar_tudo()                                         # o «mostrar tudo» não abre o olho dos grupos
    assert "L1:A:1" not in {p.id for p in cena.mostrados()}
    cena.definir_grupos({}, ())
    assert len(cena.mostrados()) == 4


def test_validacao_nome_livre_e_arquivo(tmp_path):
    grupos = [GrupoOrganizador("Grupo 1"), GrupoOrganizador("grupo 1 ", cor=(2.0, 0, 0)), GrupoOrganizador("")]
    erros = validar_grupos(grupos)
    assert any("cor" in e for e in erros) and any("Dois grupos" in e for e in erros) and any("sem nome" in e
                                                                                              for e in erros)
    assert nome_livre(grupos[:1]) == "Grupo 2"
    from estructo.modelo import arquivo
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    e = projeto.edificios[0]
    e.grupos_3d = [GrupoOrganizador("Pilares do tipo", tipos=["Pilar"], pavimentos=[e.pavimentos[0].id],
                                    cor=(1.0, 0.5, 0.0)), GrupoOrganizador("Escolhidos", chaves=["x"], visivel=False)]
    caminho = tmp_path / ("org" + arquivo.EXTENSAO)
    arquivo.salvar(projeto, caminho)
    lido = arquivo.abrir(caminho).edificios[0].grupos_3d
    assert [(g.nome, g.tipos, g.cor, g.chaves, g.visivel) for g in lido] == [
        ("Pilares do tipo", ["Pilar"], (1.0, 0.5, 0.0), [], True), ("Escolhidos", [], None, ["x"], False)]
    from estructo.processamento import FORA_DA_ASSINATURA
    assert "grupos_3d" in FORA_DA_ASSINATURA
