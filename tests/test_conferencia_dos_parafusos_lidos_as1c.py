"""AS.1c: os parafusos lidos de um IFC na conferência do modelo de aço, o sólido do arquivo que não fechava e as peças de fora na emissão.

O pórtico é o de `ifc_metalico_sintetico`: mesa do pilar de 9,7 mm e chapa de topo de 16 mm, com quatro parafusos de 3/4" em cada lado."""
from __future__ import annotations

import ifc_metalico_sintetico as si
import numpy as np
import pytest
from test_conferencia_do_aco_as1b import com_choque, com_furos_no_pilar
from test_conferencia_do_modelo_de_aco_as1 import EM_PE, chapa

from estructo.aco import conferencia_modelo as cf
from estructo.bim import leitura_aco_ifc as la
from estructo.modelo import Projeto
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_detalhadas as pd


@pytest.fixture
def cru(tmp_path):
    si.gravar(tmp_path / "p.ifc")
    return la.edificio(str(tmp_path / "p.ifc"), "Lido")[0]


@pytest.fixture
def lido(cru):
    return com_furos_no_pilar(cru)


def lugares(e) -> list:
    return e.detalhamentos_metalicos[0].parafusos[0].lugares


def por(e, tipo: str) -> list:
    return [c for c in cf.conferir(e) if c.tipo == tipo]


def test_o_arquivo_como_veio_tem_o_parafuso_curto_e_a_mesa_sem_furo(cru):
    # pega de 9,7 + 16 = 25,7 mm; com 29,5 mm de arruela, porca e fios (3/4") pede 55,2; 2" são 50,8: faltam 4,4
    casos = cf.conferir(cru)
    assert {(c.tipo, *c.nomes[:-1], c.lugares) for c in casos} == {(cf.PEGA, "P1", "V1", 4), (cf.PEGA, "P2", "V1", 4), (cf.CHOQUE, "P1", 4), (cf.CHOQUE, "P2", 4)}
    assert [c.medida for c in casos if c.tipo == cf.PEGA] == pytest.approx([4.4, 4.4], abs=0.05)
    assert all(c.nomes[-1] == 'Parafuso 3/4" × 2"' and "não tem o furo" in c.texto for c in casos if c.tipo == cf.CHOQUE)


def test_a_haste_do_corpo_vale_mais_que_o_comprimento_arredondado(cru):
    b = com_furos_no_pilar(cru, '2"').detalhamentos_metalicos[0].parafusos[0]
    b.faces.append([(0.0, 0.0, 55.5), (1.0, 0.0, 55.5), (0.0, 1.0, 55.5)])          # a ponta a 55,5 mm: passa dos 55,2
    assert cf.conferir(cru) == []


def test_cabeca_afastada_da_peca(lido):
    x = lugares(lido)[0]
    lugares(lido)[0] = (x[0] - 6.0 * x[3], *x[1:])
    [c] = por(lido, cf.PEGA)
    assert len(c.linhas) > 50                                # o parafuso e a chapa, que a vista não mostra, vão com o caso
    assert c.medida == pytest.approx(6.0, abs=0.05) and "entre a cabeça" in c.texto and c.lugares == 1


def test_parafuso_no_ar(lido):
    x = lugares(lido)[0]
    lugares(lido)[0] = (x[0], x[1] + 1000.0, *x[2:])
    assert [c.texto for c in por(lido, cf.PEGA)] == ["não atravessa peça nenhuma"]


def test_parafusos_proximos_e_repetido(lido):
    # 100 mm entre centros; um a mais no meio fica a 50, menos que 2,7 · 19,05 = 51,4
    x = next(q for q in lugares(lido) if q[1] < 0)
    lugares(lido).append((x[0], x[1] + 50.0, *x[2:]))
    c = max(por(lido, cf.ESPACAMENTO), key=lambda c: c.lugares)
    assert c.medida == pytest.approx(2.7 * 19.05 - 50.0, abs=0.05)
    lugares(lido)[-1] = tuple(x)
    [c] = por(lido, cf.REPETIDA)
    assert c.texto == "dois parafusos no mesmo furo" and len(c.nomes) == 3                    # o parafuso e as duas peças


def test_furo_perto_da_borda(lido):
    # a mesa e a chapa têm 165 mm: o parafuso a 65 do eixo fica a 82,5 − 65 = 17,5 da borda; a 3/4" pede 25
    k = next(k for k, q in enumerate(lugares(lido)) if q[1] > 0)
    x = lugares(lido)[k]
    lugares(lido)[k] = (x[0], 65.0, *x[2:])
    casos = por(lido, cf.BORDA)
    assert len(casos) == 2 and all("17" in c.texto or "18" in c.texto for c in casos)
    assert [c.medida for c in casos] == pytest.approx([7.5, 7.5], abs=0.1)


def test_chapa_nova_sem_furo_no_caminho_do_parafuso(lido):
    x = np.array(lugares(lido)[0], float)
    # em pé, normal a y; o parafuso anda em x: passa pelo meio dela
    lido.chapas_metalicas.append(chapa("NOVA", x[0] + 20 * x[3] - 60, x[1] + 4, x[2] - 40, 120, 80, 8, EM_PE))
    assert any(set(c.nomes) == {"NOVA", 'Parafuso 3/4" × 2 1/4"'} for c in por(lido, cf.CHOQUE))


def test_furo_oblongo_nao_e_choque(lido):
    """O oblongo fica nas faces do corpo lido: a haste passa no vazio, e a pega é a mesma."""
    parte = next(p for q in lido.detalhamentos_metalicos[0].pecas if q.elemento == pd.VIGA for p in q.partes if p.tipo == pd.CHAPA)
    maiores = [k for k, f in enumerate(parte.faces) if np.ptp(np.array(f)[:, 1:], axis=0).min() > 1.0]
    assert len(maiores) == 2
    s = [parte.faces[k][0][0] for k in maiores]
    [f, *resto] = parte.furos
    anel = [(f[1] + a, f[2] + b) for a, b in ((-10.5, -20.0), (10.5, -20.0), (10.5, 20.0), (-10.5, 20.0))]
    parte.furos = resto
    parte.vazios += [(k, [(z, *p) for p in anel]) for k, z in zip(maiores, s)]
    parte.faces += [[(s[0], *anel[i]), (s[1], *anel[i]), (s[1], *anel[(i + 1) % 4]), (s[0], *anel[(i + 1) % 4])] for i in range(4)]
    casos, fora = cf.conferir_tudo(lido)
    assert fora == () and not [c for c in casos if c.tipo in (cf.CHOQUE, cf.PEGA)]


def test_o_pilar_que_mudou_leva_os_parafusos_dele(cru):
    cru.pilares[0].x -= 0.5
    assert all("P1" not in c.nomes for c in cf.conferir(cru) if c.nomes[-1].startswith("Parafuso"))


def test_ignorar_caso_de_parafuso_lido(cru):
    casos = por(cru, cf.PEGA)
    cm.Historico(Projeto(edificios=[cru])).executar(cf.ignorar(cru, casos))
    assert all(c.ignorado for c in por(cru, cf.PEGA))
    lugares(cru)[0] = (lugares(cru)[0][0] - 60 * lugares(cru)[0][3], *lugares(cru)[0][1:])
    assert not all(c.ignorado for c in por(cru, cf.PEGA))


# --- o sólido do arquivo ------------------------------------------------------------------------------------------------
def _caixa(a: float, b: float, c: float) -> list:
    p = [(x, y, z) for x in (0.0, a) for y in (0.0, b) for z in (0.0, c)]
    return [[p[k] for k in f] for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))]


def test_canto_duplo_e_vertice_no_meio_da_aresta_fecham():
    faces = _caixa(300.0, 200.0, 10.0)
    faces[5] = [(0.0, 0.0, 10.0), (150.0, 0.0, 10.0), (300.0, 0.0, 10.0), (300.0, 200.0, 10.0), (0.1, 200.0, 10.0), (0.0, 199.9, 10.0)]
    assert cf._das_faces(faces, []).volume() == pytest.approx(300 * 200 * 10e-9, rel=1e-3)


def test_corpo_aberto_continua_fora():
    with pytest.raises(ValueError):
        cf._das_faces(_caixa(300.0, 200.0, 10.0)[:-1], [])


def test_o_parafuso_ao_lado_do_solido_aberto_nao_vira_caso(lido):
    for q in lido.detalhamentos_metalicos[0].pecas:
        for p in q.partes:
            if q.elemento == pd.VIGA and p.tipo == pd.CHAPA:
                p.faces = p.faces[:-1]
    casos, fora = cf.conferir_tudo(lido)
    assert fora and not [c for c in casos if c.tipo == cf.PEGA]


# --- a emissão ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("com_erro", [True, False])
def test_a_emissao_diz_o_que_ficou_fora(qtbot, monkeypatch, com_erro):
    from estructo.modelo.emissao import CONTEUDO_METALICA, Folha
    from estructo_ui.janela_principal import JanelaPrincipal
    e = com_choque()
    folha = Folha(conteudo=CONTEUDO_METALICA)
    e.folhas.append(folha)
    casos = cf.conferir(e) if com_erro else []
    monkeypatch.setattr(cf, "conferir_tudo", lambda *_a: (casos, ("ES1 (U)", "P73")))
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(Projeto(edificios=[e]))
    perguntas = []
    j.perguntar_erros_do_aco = lambda texto: perguntas.append(texto) or "emitir"
    assert j._conferir_aco_antes_de_emitir(e, {folha.id})
    fora = "2 peças ficaram fora da conferência, por terem o sólido aberto: ES1 (U), P73."
    assert (fora in perguntas[0]) if com_erro else (not perguntas and j.statusBar().currentMessage() == fora)


def test_texto_das_pecas_de_fora():
    assert cf.abertos([cf.Caso(cf.ESPACAMENTO, (), (), "", (0, 0, 0))]) == "1 par de furos próximos"
    assert cf.fora_da_conferencia(()) == ""
    assert cf.fora_da_conferencia(("P1",)) == "1 peça ficou fora da conferência, por ter o sólido aberto: P1"
    assert cf.fora_da_conferencia(tuple("ABCDEF")).endswith("A, B, C, D e mais 2")
