"""AS.7c na tela: a ferramenta «Furo oblongo» nos perfis e nas chapas de ligação."""
from __future__ import annotations

import pytest
from test_ajuste_na_tela_met34 import j  # noqa: F401
from test_chapas_na_tela_as7 import k  # noqa: F401
from test_macros_de_ligacao_met28 import chapa, fazer, g  # noqa: F401

from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import trabalho_em_chapas as tc
from estructo_ui.vista_trabalho import chapas as ch


@pytest.fixture
def topo(k, g):  # noqa: F811
    """A janela com a V1 ligada ao P1 por chapa de topo; devolve (janela, obra, ligação)."""
    assert k.edificio is g.e
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=16.0, linhas=2, borda=70.0, passos="80")
    k.recarregar()
    return k, g, x


def grupo(g, x):  # noqa: F811
    return next(p for p in g.e.parafusos_metalicos if p.id == x.criadas["PF"])


def clicar_no_furo(k, ident):  # noqa: F811
    k.quadro.onde_clicou = k.quadro._ponto_na_tela(pa.furos_dos_grupos(k.edificio, ident)[0][1])  # noqa: SLF001
    k._pecas_do_ajuste([ident])  # noqa: SLF001


def test_clique_no_pilar_muda_o_grupo(topo):
    k, g, x = topo  # noqa: F811
    k.usar(ch.OBLONGO)
    p = k.painel_chapas
    p.todos_os_furos.setChecked(False)
    assert "perfil" in p.como.text() and not p.botao.isEnabled()
    clicar_no_furo(k, g.p1.id)
    assert f"{g.p1.nome}: 1 furo" in p.escolha.text() and p.botao.isEnabled()
    assert f"{g.p1.nome}: 4 furos de 21 × 25 mm, ao longo da peça" in p.resumo.text() and ch.AVISO_DO_OBLONGO in p.resumo.text()
    assert len(k.quadro_3d.previa) >= 4 * 16
    assert k.aplicar_ajuste() and grupo(g, x).oblongos == [(g.p1.id, 25.0, False)]
    p.furo.definir_valor(tc.REDONDO)
    p._ao_mudar()  # noqa: SLF001
    clicar_no_furo(k, g.p1.id)
    assert "4 furos redondos de 21 mm" in p.resumo.text() and k.aplicar_ajuste() and grupo(g, x).oblongos == []


def test_chapa_de_ligacao_e_propriedades(topo):
    k, g, x = topo  # noqa: F811
    from estructo_ui.janelas import elementos as el
    k.usar(ch.OBLONGO)
    p = k.painel_chapas
    p.todos_os_furos.setChecked(True)
    c = chapa(g, x, "CH")
    k._pecas_do_ajuste([c.id])  # noqa: SLF001
    p.furo.definir_valor(tc.POR_MEDIDA)
    p.comprimento.definir_valor(0.04)
    p._ao_mudar()  # noqa: SLF001
    assert f"{c.nome}: 4 furos de 21 × 40 mm, na horizontal da chapa" in p.resumo.text() and k.aplicar_ajuste()
    assert el.AtributosChapaMetalica(chapa(g, x, "CH"), g.e).get("oblongos").startswith("4 de 21 × 40")
    assert el.AtributosParafusosMetalicos(grupo(g, x), g.e).get("oblongos") == f"{c.nome}: 40 mm a 0°"


def test_viga_sem_furos_nao_serve(topo):
    k, g, _x = topo  # noqa: F811
    k.usar(ch.OBLONGO)
    k._pecas_do_ajuste([g.v1.id])  # noqa: SLF001
    assert "Nenhuma chapa ou perfil" in k.painel_chapas.escolha.text()
