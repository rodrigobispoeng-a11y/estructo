"""AS.2z3: cada tipo de desenho da estrutura metálica na folha dele (Eng. Rodrigo, 01/01/2027: «Não misture as pranchas: perspectivas deve
ficar em uma folha, locação em outra, elevações e cortes em outra, etc» e «Siga a mesma sequência e lógica do detalhe da quadra»).
Oráculo: a sequência das folhas do detalhamento aprovado por ele em 01/01/2027, escrita aqui à mão."""
from __future__ import annotations

import re
from types import SimpleNamespace

import numpy as np
import pytest
from test_fabricacao_metalica_met22 import galpao

from estructo.aplicacoes.metalica_folha import CHAPAS, CONJUNTOS, LIGACOES, MONTAGEM
from estructo.desenho import etapas_detalhamento as etapas
from estructo.desenho import folhas_metalicas as fm
from estructo.desenho import gerar_folhas as gf
from estructo.modelo import comandos as cm
from estructo.modelo import vistas_desenho as vd
from estructo.modelo.pranchas import INDIVIDUAL, VARIAS

SEQUENCIA = ["perspectivas", "locação dos pilares e bases", "plantas de montagem", "elevações e cortes", "ligações", "conjuntos", "chapas",
             "lista de material"]


def _folhas(p, e):
    """[(assunto do título, nomes dos desenhos)] de cada folha gerada."""
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    cm.aplicar(e, g.diferenca)
    nomes = {d.id: d.nome for d in e.documentos}
    assert not g.nao_couberam
    return [(f.titulo.split(" - ", 1)[1].rstrip(" 0123456789"), [nomes[v.documento_id] for v in e.vistas_folha if v.folha_id == f.id])
            for f in g.novas]


@pytest.fixture
def obra():
    p, e = galpao()
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    return p, e


def _tipo(nome: str) -> str:
    return next(t for comeco, t in (("Perspectiva", "perspectivas"), ("Locação", "locação dos pilares e bases"), ("Planta", "plantas de montagem"),
                                    ("Elevação", "elevações e cortes"), ("Base", "locação dos pilares e bases"), ("Detalhe", "ligações"),
                                    ("Quadro", "ligações"), ("Chapa", "chapas"), ("Chumbador", "locação dos pilares e bases"), ("Simbologia", "chapas"),
                                    ("Lista", "lista de material"), ("", "conjuntos")) if nome.startswith(comeco))


def test_cada_tipo_na_folha_dele_e_na_sequencia_aprovada(obra):
    folhas = _folhas(*obra)
    assert list(dict.fromkeys(t for t, _n in folhas)) == SEQUENCIA
    for titulo, nomes in folhas:
        assert nomes and {_tipo(n) for n in nomes} == {titulo}, (titulo, nomes)
    assert folhas[0][1] == [f"Perspectiva {k}" for k in (1, 2, 3, 4)] and folhas[1][1] == ["Locação dos pilares", "Base 01", "Chumbador CB1"]


def test_uma_chapa_por_folha_deixa_a_simbologia_com_a_lista(obra):
    p, e = obra
    p.criterios_pranchas.arranjo_metalicas = {CHAPAS: (INDIVIDUAL, "A3")}
    folhas = _folhas(p, e)
    assert folhas[-1] == ("lista de material", ["Lista de material", "Simbologia dos furos"])
    assert [n for t, n in folhas if t.startswith("Chapa ")] and all(len(n) == 1 for t, n in folhas if t.startswith("Chapa "))


def _doc(grupo, nome, **dados):
    return SimpleNamespace(nome=nome, aplicacao={"folha_lajes": grupo, **dados})


@pytest.mark.parametrize("grupo, nome, dados, esperado", [
    (MONTAGEM, "Planta de telhamento - TL1", {}, fm.TELHAS), (MONTAGEM, "Fechamento da parede - TP1", {}, fm.TELHAS),
    (MONTAGEM, "Paginação dos painéis - PN1", {}, fm.TELHAS), (MONTAGEM, "Laje de steel deck - LS1", {}, fm.PISOS),
    (MONTAGEM, "Pinos da laje de steel deck - LS1", {}, fm.PISOS),
    (MONTAGEM, "Perspectiva - detalhe 1", {"item": "Detalhes das torres e escadas"}, fm.TORRES),
    (LIGACOES, "Detalhes do telhamento - TL1", {}, fm.DETALHES_DAS_TELHAS), (LIGACOES, "Chapas recortadas - TP1", {}, fm.DETALHES_DAS_TELHAS),
    (LIGACOES, "Cortes da laje de steel deck", {}, fm.DETALHES_DOS_PISOS), (LIGACOES, "Vigas mistas", {}, fm.DETALHES_DOS_PISOS),
    (LIGACOES, "Lista de telhas e painéis", {}, fm.DAS_LISTAS), (LIGACOES, "Nó do meu jeito", {"item": "Detalhe 03"}, fm.DAS_LIGACOES),
    (LIGACOES, "Base do portão", {"pecas": ["PM.1"]}, fm.LOCACAO),
    (MONTAGEM, "Planta que é corte", {"vista_id": "x", "tipo_da_vista": vd.CORTE}, fm.ELEVACOES),
    (MONTAGEM, "Canto norte", {"vista_id": "x", "tipo_da_vista": vd.PERSPECTIVA}, fm.PERSPECTIVAS),
    (MONTAGEM, "Nível 2", {"vista_id": "x", "tipo_da_vista": vd.PLANTA}, fm.PLANTAS), (CONJUNTOS, "PM.1", {"marca": "PM.1"}, fm.DOS_CONJUNTOS),
    ("negativa", "L1", {}, "")])
def test_assunto_de_cada_desenho(grupo, nome, dados, esperado):
    assert fm.assunto(_doc(grupo, nome, **dados)) == esperado


def test_os_nomes_das_regras_sao_os_dos_desenhos():
    """Um nome trocado no desenho, sem trocar a regra, mandaria a folha de telhas para as elevações sem aviso."""
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import metalica_steel_deck as dk
    from estructo.aplicacoes import metalica_telhamento as mtl
    from estructo.aplicacoes import metalica_viga_mista as vm
    for grupo, esperado in ((MONTAGEM, {md.PERSPECTIVA: fm.PERSPECTIVAS, md.LOCACAO: fm.LOCACAO, md.PLANTAS: fm.PLANTAS, md.TORRES: fm.TORRES,
                                        md.ELEVACOES: fm.ELEVACOES, mtl.COBERTURA: fm.TELHAS, mtl.PAREDE: fm.TELHAS, mtl.PAINEIS: fm.TELHAS,
                                        dk.PLANTA: fm.PISOS, dk.PINOS: fm.PISOS}),
                            (LIGACOES, {mtl.CORTES: fm.DETALHES_DAS_TELHAS, mtl.RECORTADAS: fm.DETALHES_DAS_TELHAS, mtl.LISTA: fm.DAS_LISTAS,
                                        dk.CORTES: fm.DETALHES_DOS_PISOS, dk.TIPICOS: fm.DETALHES_DOS_PISOS, vm.NOME: fm.DETALHES_DOS_PISOS})):
        for nome, a in esperado.items():
            assert fm.assunto(_doc(grupo, nome)) == a, nome
    assert set(fm._DA_VISTA) == {vd.PERSPECTIVA, vd.PLANTA}


def test_a_folha_de_antes_fica_como_esta(obra):
    """A obra com a perspectiva, a locação e uma elevação juntas na folha «montagem»: nada sai de lá nem entra."""
    from estructo.desenho import folha as fl
    from estructo.modelo import emissao as em
    p, e = obra
    antiga = em.Folha("Estrutura metálica - montagem", em.CONTEUDO_METALICA, "A1", "")
    e.folhas.append(antiga)
    juntos = {"Perspectiva 1", "Locação dos pilares", "Elevação do eixo 1"}
    for d in [d for d in e.documentos if d.nome in juntos]:
        cm.aplicar(e, fl.inserir_vista(e, antiga.id, d.id, criterios=p.criterios_pranchas))
    antes = [(v.id, v.documento_id, v.posicao) for v in e.vistas_folha if v.folha_id == antiga.id]
    assert len(antes) == 3
    folhas = _folhas(p, e)
    assert [(v.id, v.documento_id, v.posicao) for v in e.vistas_folha if v.folha_id == antiga.id] == antes
    assert ("perspectivas", ["Perspectiva 2", "Perspectiva 3", "Perspectiva 4"]) in folhas and not juntos & {n for _t, ns in folhas for n in ns}


@pytest.mark.parametrize("grupo", [CHAPAS, LIGACOES])
def test_em_formato_menor_a_numeracao_comeca_no_um(obra, grupo):
    """A folha A4 em que nada cabe sai, e a do formato maior fica com o título dela, sem começar no 2."""
    p, e = obra
    p.criterios_pranchas.arranjo_metalicas = {grupo: (VARIAS, "A4")}
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    titulos = [f.titulo for f in g.novas]
    assert len(set(titulos)) == len(titulos)
    for a in {re.sub(r" \d+$", "", t) for t in titulos}:
        da_folha = [t for t in titulos if re.sub(r" \d+$", "", t) == a]
        assert da_folha == [a, *(f"{a} {k}" for k in range(2, len(da_folha) + 1))]


@pytest.mark.parametrize("lado, altura, escala", [
    # olhado a 60° do lado, o prédio de lado L em planta tem L (sen 60° + cos 60°) = 1,366 L de largura, e de altura H cos 19° + 1,366 L sen 19°. A folha tem 794 mm de largura até 365 mm do alto e
    # 619 mm daí até 562 mm; entre vistas, 20 mm, e mais 16 mm do título
    (10.0, 5.0, 50),          # 273 × 200 em 1:50: duas fileiras de duas, 566 × 420
    (12.0, 9.0, 75),          # 328 em 1:50: duas ao lado do carimbo pedem 676. Em 1:75, 219 × 201: três em cima, 696, e uma embaixo
    (20.0, 6.0, 100)])        # 364 em 1:75: duas ao lado do carimbo pedem 748. Em 1:100, 273 cada, 566
def test_a_maior_escala_em_que_as_quatro_perspectivas_cabem(lado, altura, escala):
    from estructo.aplicacoes import metalica_plantas as mp
    caixa = SimpleNamespace(caixa=(np.zeros(3), np.array([lado, lado, altura]) * 1000))
    assert next((x for x in mp.ESCALAS_MAIORES_DOS_CANTOS if mp._cabem_os_cantos([caixa], x)), 100) == escala


def test_as_quatro_perspectivas_na_mesma_folha(obra):
    """O galpão de exemplo, 307 mm de largura em 1:50, não cabe aos pares ao lado do carimbo (634 > 619): sai em 1:75, numa folha só."""
    p, e = obra
    assert {d.escala for d in e.documentos if d.nome.startswith("Perspectiva ")} == {75}
    assert sum(t == "perspectivas" for t, _n in _folhas(p, e)) == 1
