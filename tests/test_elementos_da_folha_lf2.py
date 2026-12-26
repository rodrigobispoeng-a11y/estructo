"""LF.2: a folha da estrutura metálica mostra os conjuntos, as peças, as chapas, as ligações e as vistas dela."""
import pytest

from estructo.desenho.documento import DocumentoDesenho
from estructo.desenho.elementos_da_folha import OUTROS_DESENHOS, ElementosDasFolhas
from estructo.modelo import Edificio
from estructo.modelo.emissao import Folha, VistaFolha
from estructo.modelo.vistas_desenho import (
    CORTE,
    LIGACAO,
    PERSPECTIVA,
    PLANTA,
    VistaDesenho,
)


def _met(nome, folha, **aplicacao):
    return DocumentoDesenho(tipo="estrutura_metalica", nome=nome,
                            aplicacao={"tipo": "estrutura_metalica", "folha_lajes": folha, **aplicacao})


def _lidos(e, *docs):
    folha = Folha("Metálica")
    e.folhas.append(folha)
    for d in docs:
        e.documentos.append(d)
        e.vistas_folha.append(VistaFolha(folha.id, d.id))
    return {g.rotulo: g.nomes for g in ElementosDasFolhas(e).da_folha(folha)}


def test_conjuntos_com_as_pecas_e_as_chapas():
    lidos = _lidos(Edificio("E"), _met("Chapa TP1", "met_chapas", marca="TP1", quantidade=12),
                   _met("Lista de material", "met_chapas"), _met("Simbologia dos furos", "met_chapas"),
                   _met("Perfil PL1", "met_conjuntos", marca="PL1", quantidade=4, peca_simples=True, pecas=["P1"]),
                   _met("VG1", "met_conjuntos", marca="VG1", quantidade=3, pecas=["V1", "V1", "V2"]),
                   _met("PL1", "met_conjuntos", marca="PL1", quantidade=4, pecas=["P4", "P2", "P1", "P3"]),
                   _met("ES1", "met_conjuntos", marca="ES1", quantidade=1, pecas=["ES1"]))
    assert lidos == {"Conjuntos": ("ES1 (1×)", "PL1 (4×)", "VG1 (3×)"), "Peças": ("P1 a P4", "V1", "V2"),
                     "Perfis dos conjuntos": ("PL1 (4×)",), "Chapas": ("TP1 (12×)",),
                     OUTROS_DESENHOS: ("Lista de material",)}
    assert list(lidos) == ["Conjuntos", "Peças", "Perfis dos conjuntos", "Chapas", OUTROS_DESENHOS]


def test_so_a_sequencia_sem_falha_e_encurtada():
    lidos = _lidos(Edificio("E"), _met("PL1", "met_conjuntos", marca="PL1", quantidade=8,
                                       pecas=["P9", "P10", "P11", "P13", "P14", "T1-1.1", "T1-1.2", "T1-1.3", "P20A"]))
    assert lidos["Peças"] == ("P9 a P11", "P13", "P14", "P20A", "T1-1.1 a T1-1.3")
    zeros = _lidos(Edificio("E"), _met("PL1", "met_conjuntos", marca="PL1", quantidade=6,
                                       pecas=["P1", "P02", "P3", "V08", "V09", "V10"]))
    assert zeros["Peças"] == ("P1", "P02", "P3", "V08 a V10")                 # não existe P2


def test_peca_com_o_nome_do_conjunto_nao_some_no_meio_das_outras():
    lidos = _lidos(Edificio("E"), _met("TS1", "met_conjuntos", marca="TS1", quantidade=4, pecas=["TS1", "TS2", "TS3", "TS4"]))
    assert lidos["Peças"] == ("TS1 a TS4",)


def test_vistas_criadas_pelo_tipo_e_ligacoes_e_bases():
    e = Edificio("E")
    e.vistas_desenho = vistas = [VistaDesenho(nome=f"Minha {t}", tipo=t) for t in (PLANTA, CORTE, PERSPECTIVA, LIGACAO)]
    lidos = _lidos(e, *(_met(v.nome, "met_ligacoes" if v.tipo == LIGACAO else "met_montagem", vista_id=v.id) for v in vistas),
                   _met("Detalhe 01", "met_ligacoes", no="DET. 01", quantidade=8),
                   _met("Base 01", "met_ligacoes", pecas=["*PL10", "*PL2"]))
    assert lidos == {"Plantas": ("Minha Planta",), "Cortes": ("Minha Corte",), "Vistas": ("Minha Vista 3D",),
                     "Bases": ("Base 01 (PL2, PL10)",), "Ligações": ("DET. 01 (8×)", "Minha Ligação")}


@pytest.fixture(scope="module")
def do_galpao():
    from estructo.aplicacoes import metalica_desenho as md
    from tests.test_macros_metalicas_met20d import _completo
    e = _completo()[1]
    return md, md.montar(e), md.documentos(e)[0]


def test_cada_desenho_gerado_cai_no_grupo_do_inventario(do_galpao):
    """Quem muda o nome ou a `aplicacao` de um desenho da metálica quebra aqui, e não na lista do Rodrigo."""
    md, obra, docs = do_galpao
    vazio = ElementosDasFolhas(Edificio("E"))
    grupos = {d.nome: [r for r, _n in vazio._do_documento(d)] for d in docs}
    por_item = {md.PERSPECTIVA: ["Vistas"], md.LOCACAO: ["Plantas"], md.PLANTAS: ["Plantas"], md.ELEVACOES: ["Elevações"]}
    for d in docs:
        if (item := d.aplicacao.get("item")) in por_item:
            assert grupos[d.nome] == por_item[item], d.nome
    do_inventario = {md.GRUPO_CONJUNTOS: ["Conjuntos", "Peças"], md.GRUPO_CHAPAS: ["Chapas"]}
    for x in md.inventario(obra):
        if x.grupo in do_inventario:
            assert grupos[x.nome] == do_inventario[x.grupo], x.nome
    assert grupos["Base 01"] == ["Bases"] and grupos["Detalhe 01"] == ["Ligações"]
    assert grupos[md.LISTA] == grupos["Quadro de nós"] == [OUTROS_DESENHOS] and grupos[md.SIMBOLOGIA] == []


def test_desenhos_da_torre_no_grupo_dela():
    lidos = _lidos(Edificio("E"), *(_met(n, "met_montagem") for n in (
        "Detalhe 01 - estrutura da escada", "Detalhe 01 - corte 1-1", "Perspectiva - detalhe 01")))
    assert lidos == {"Torres e escadas": ("Detalhe 01 - corte 1-1", "Detalhe 01 - estrutura da escada", "Perspectiva - detalhe 01")}
