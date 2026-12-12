"""GD.1 (Eng. Rodrigo, 11/12/2026): o «Gerar detalhamento» por etapas, uma, várias ou todas (fôrmas, fundações,
pilares, vigas, lajes, protensão, escadas, contenções, perspectivas, cortes). «Só protensão» é etapa própria: a planta
e a elevação dos cabos das lajes e as vigas protendidas saem das etapas Lajes e Vigas. Na planta de fôrmas da folha,
a arquitetura inserida como referência externa sai ao fundo, com liga e desliga nos critérios das pranchas."""
from __future__ import annotations

from types import SimpleNamespace as NS

from estructo.desenho import formas_entrega as fe
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import planta_dxf as pd
from estructo.modelo import emissao as em
from estructo.modelo.pranchas import CriteriosPranchas


def _doc(aplicacao):
    return NS(aplicacao=aplicacao)


def test_protensao_e_etapa_propria():
    assert ("protensao", "Protensão (cabos e vigas protendidas)") in gf.CATEGORIAS
    cabos, elevacao = _doc({"tipo": "cabos_laje"}), _doc({"tipo": "elevacao_cabos_laje"})
    viga_prot, laje, viga = _doc({"tipo": "viga", "protensao": {}}), _doc({"tipo": "laje"}), _doc({"tipo": "viga"})
    for d in (cabos, elevacao, viga_prot):
        assert gf.e_protensao(d)
    for d in (laje, viga, _doc(None)):
        assert not gf.e_protensao(d)
    # a protensão sai das pastas lajes e vigas e só entra na etapa Protensão
    assert gf._da_categoria(cabos, "protensao", "lajes") and not gf._da_categoria(cabos, "lajes", "lajes")
    assert gf._da_categoria(viga_prot, "protensao", "vigas") and not gf._da_categoria(viga_prot, "vigas", "vigas")
    assert gf._da_categoria(laje, "lajes", "lajes") and not gf._da_categoria(laje, "protensao", "lajes")
    assert gf._da_categoria(viga, "vigas", "vigas") and not gf._da_categoria(viga, "lajes", "vigas")


def test_gerar_so_protensao_e_so_lajes():
    """Pavimento com cabos de laje (LP.6/LP.6b): «só lajes» não põe os cabos em folha; «só protensão» põe a planta e a
    elevação na folha «Armação de lajes protendidas»."""
    from estructo.aplicacoes import detalhar as dt
    from tests.test_lajes_protendidas_prancha import _pavimento_com_cabos
    proj, ed, pav, _r = _pavimento_com_cabos()
    docs, _avisos = dt.gerar(proj, ed, ("cabos_lajes",), grelhas={})
    assert len(docs) == 2
    ed.documentos.extend(docs)
    so_lajes = gf.gerar(ed, {"lajes"}, [pav.id], proj.criterios_pranchas)
    assert so_lajes.novas == []
    so_prot = gf.gerar(ed, {"protensao"}, [pav.id], proj.criterios_pranchas)
    assert [f.conteudo for f in so_prot.novas] == [em.CONTEUDO_PROTENDIDAS]
    assert so_prot.nao_couberam == []
    assert any(r.startswith("Protensão") for r in so_prot.resumo)


def _referencia():
    from estructo.desenho import referencia_externa as rx
    conteudo = {"tamanho_real": True, "primitivas": [],
                "referencia": {**rx.CONFIG_PADRAO, "arquivo": "arq.dxf", "ambientes": [["Sala", 5.0, 5.0, 0.17]]}}
    return NS(id="ref1", tipo="Detalhe", pontos=[(0.0, 0.0)], conteudo=conteudo)


def test_arquitetura_ao_fundo_pelo_criterio():
    assert CriteriosPranchas().arquitetura_formas is True          # padrão: a arquitetura sai ao fundo
    pav = NS(id="p", nome="TÉRREO", desenhos=[_referencia()])
    viga = pd.Traco("Viga", "face", "linha", (((0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)),), True)
    parede = pd.Traco("Desenho", "linha", "linha", (((-20.0, 5.0), (40.0, 5.0)),), elemento_id="ref1")
    com = fe.arquitetura_ao_fundo(pav, [viga, parede], 50)
    assert any(t.elemento_id == "ref1" for t in com)               # ligada: a parede (cinza) e o ambiente
    sem = fe.arquitetura_ao_fundo(pav, [viga, parede], 50, arquitetura=False)
    assert sem == [viga]                                            # desligada: só a estrutura
