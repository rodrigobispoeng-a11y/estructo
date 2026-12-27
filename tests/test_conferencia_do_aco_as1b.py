"""AS.1b: aço × concreto, peças lidas de IFC, parafusos em viga inclinada, aviso na Central e pergunta na emissão."""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_conferencia_do_modelo_de_aco_as1 import EM_PE, chapa, edificio, parafusos
from test_macros_de_ligacao_met28 import fazer, galpao

from estructo import avisos as av
from estructo.aco import conferencia_modelo as cf
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.elementos import Laje, LancePilar, Pilar, Viga


def com_concreto(*pecas, viga=None, laje=None, pilar=False) -> Edificio:
    e = edificio(*pecas)
    f, t = Pavimento("Fundação", cota=0.0, pe_direito=0.0), Pavimento("Térreo", cota=3.0, pe_direito=3.0)
    e.pavimentos[:] = [f, t]
    if viga:
        t.vigas.append(viga)
    if laje:
        t.lajes.append(laje)
    if pilar:
        e.pilares.append(Pilar("P1", nasce_pavimento_id=f.id, morre_pavimento_id=t.id, lances=[LancePilar(t.id, 0.40, 0.40)]))
    return e


def dos_choques(e):
    return [c for c in cf.conferir(e) if c.tipo == cf.CHOQUE]


# --- aço × concreto -----------------------------------------------------------------------------------------------------
def test_chapa_que_entra_no_pilar_de_concreto():
    # o pilar vai de x = −200 a 200; a chapa de 10 × 100 começa em x = 150: 50 × 100 × 10 em comum.
    # V = 50.000 mm³, A = 2·(50·100 + 50·10 + 100·10) = 13.000 mm², 2V/A = 7,69 mm
    [c] = dos_choques(com_concreto(chapa("C1", 150, -50, 1000, 200, 100, 10), pilar=True))
    assert c.nomes == ("C1", "P1")
    assert c.medida == pytest.approx(100000 / 13000, abs=1e-2)
    assert c.ponto == pytest.approx((0.175, 0.0, 1.005), abs=1e-4)


def test_chapa_encostada_no_concreto_nao_e_choque():
    assert not dos_choques(com_concreto(chapa("C1", 200, -50, 1000, 200, 100, 10), pilar=True))


def test_barra_atravessa_a_viga_de_concreto():
    # viga de 200 × 500 com o topo em 3,00: de z = 2,50 a 3,00 e y = ±100. A barra em y, a z = 2,75, cruza os 200 mm
    e = com_concreto(bm.BarraMetalica("B1", inicio=(2.0, -1.0, 2.75), fim=(2.0, 1.0, 2.75), perfil="TQ 80 × 3,00"),
                     viga=Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    [c] = dos_choques(e)
    assert set(c.nomes) == {"B1", "V1"} and "200 mm" in c.texto
    e.barras_metalicas[0].inicio, e.barras_metalicas[0].fim = (2.0, -1.0, 2.40), (2.0, 1.0, 2.40)           # 60 mm abaixo dela
    assert not dos_choques(e)


def test_parafuso_no_concreto():
    # as duas chapas encostam na face do pilar (x = 200) e o parafuso, a 5 mm dela, não tem o raio de 9,5 mm livre
    e = com_concreto(chapa("C1", 200, -50, 1000, 200, 100, 10), chapa("C2", 200, -50, 1010, 200, 100, 10),
                     parafusos("PF1", (205, 0), (300, 0), z=1020), pilar=True)
    assert [c.nomes for c in dos_choques(e) if "PF1" in c.nomes] == [("P1", "PF1")]


def test_barra_que_termina_no_pilar_de_concreto_e_encontro():
    e = com_concreto(bm.BarraMetalica("B1", inicio=(0.0, 0.0, 1.5), fim=(3.0, 0.0, 1.5), perfil="TQ 80 × 3,00"), pilar=True)
    [c] = cf.conferir(e)
    assert c.tipo == cf.SEM_LIGACAO and set(c.nomes) == {"B1", "P1"}


def test_laje_sobre_a_viga_e_em_volta_do_pilar_de_aco_nao_e_choque():
    """D-3482: a laje do modelo tem o mesmo topo da viga de aço e não tem o furo do pilar. Um montante inclinado que a cruza é."""
    g = galpao()
    g.e.pavimentos[1].lajes.append(Laje("L1", contorno=[(0, 0), (6, 0), (6, 5), (0, 5)]))
    assert not [c for c in cf.conferir(g.e) if "L1" in c.nomes]
    g.e.barras_metalicas.append(bm.BarraMetalica("B9", inicio=(1, 1, 3), fim=(2, 2, 5), perfil="TQ 80 × 3,00"))
    assert [set(c.nomes) for c in dos_choques(g.e) if "L1" in c.nomes] == [{"B9", "L1"}]


def test_a_base_com_chumbadores_nao_se_choca_com_a_sapata():
    from estructo.aplicacao import catalogo as cat
    g = galpao()
    cm.aplicar(g.e, cat.criar_sapata(g.e, g.e.pavimentos[0].id, [g.p1.id], b=150.0, l=150.0))
    fazer(g, lgm.BASE, g.p1)
    casos = cf.conferir(g.e)
    assert not [c for c in casos if c.tipo != cf.SEM_LIGACAO]
    assert not [c for c in casos if any(n.startswith("S") for n in c.nomes)]


# --- viga inclinada -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("folga, tipos", [(0.0, set()), (6.0, {cf.PEGA, cf.CHOQUE})])
def test_parafuso_na_alma_da_viga_inclinada(folga, tipos):
    """A viga de 6 m desce 0,50 m: o parafuso horizontal pega a alma e a chapa encostada nela; com 6 mm de folga, prende só a
    chapa e a cabeça, de 0,63·19 = 12 mm, entra na alma."""
    from estructo.geometria import pecas_de_aco as pa
    from estructo.modelo.perfis_metalicos import catalogo
    g = galpao()
    g.v1.dfs_fim = 0.5
    with pa.lendo(g.e):
        x = cf._Conferencia(g.e).prismas[g.v1.id][0]
    assert math.degrees(math.asin(-x.R[2, 0])) == pytest.approx(math.degrees(math.atan2(0.25, 6.0)), abs=0.01)
    tw = catalogo()[g.v1.perfil].tw
    meio = 1000 * (x.origem + 3.0 * x.R[:, 0])
    y = -tw / 2 - folga                                                      # a chapa em pé cresce para −y a partir da alma
    g.e.chapas_metalicas.append(chapa("C1", meio[0] - 50, y, meio[2] - 50, 100, 100, 8, EM_PE))
    g.e.parafusos_metalicos.append(ps.ParafusosMetalicos("PF1", lugares=[(meio[0] / 1000, (y - 8) / 1000, meio[2] / 1000)], direcao=(0.0, -1.0, 0.0)))
    assert {c.tipo for c in cf.conferir(g.e) if "PF1" in c.nomes} == tipos


# --- peças lidas de IFC -------------------------------------------------------------------------------------------------
@pytest.fixture
def lido(tmp_path):
    import ifc_metalico_sintetico as si

    from estructo.bim import leitura_aco_ifc as la
    si.gravar(tmp_path / "p.ifc")
    return com_furos_no_pilar(la.edificio(str(tmp_path / "p.ifc"), "Lido")[0])


def com_furos_no_pilar(e, comprimento='2 1/4"') -> Edificio:
    """O arquivo sintético não fura a mesa do pilar e traz o parafuso de 2", curto (AS.1c): aqui o pórtico fica como se monta."""
    d = e.detalhamentos_metalicos[0]
    [b], pilar = d.parafusos, next(p for p in d.pecas if p.elemento == "Pilar")
    b.comprimento = comprimento
    x = pilar.lugares[0]
    R = np.column_stack([x.es, x.eu, x.ev])
    perto = [q for q in b.lugares if abs(q[0] - x.origem[0]) < 1000]
    pilar.partes[0].furos = [(*((np.array(q[:3]) - x.origem) @ R), *(np.array(q[3:6]) @ R), 21.0) for q in perto]
    return e


def test_o_portico_lido_de_ifc_nao_tem_caso(lido):
    casos, abertos = cf.conferir_tudo(lido)
    assert casos == [] and abertos == ()


def test_o_solido_lido_tem_o_volume_do_perfil(lido):
    from ifc_metalico_sintetico import TF, TW, B, H
    from estructo.modelo import pecas_detalhadas as pd
    area = 2 * B * TF + (H - 2 * TF) * TW                                    # mm², o I sem os raios
    d = lido.detalhamentos_metalicos[0]
    perfil = next(x for x in d.pecas[0].partes if x.tipo == pd.PERFIL)
    comprimento = max(p[0] for f in perfil.faces for p in f) - min(p[0] for f in perfil.faces for p in f)
    s = cf._das_faces(perfil.faces, perfil.vazios)
    assert s.volume() == pytest.approx(area * comprimento * 1e-9, rel=1e-3)


def test_chapa_que_atravessa_a_peca_lida(lido):
    """A chapa nova corta a peça do arquivo, e o caso leva a marca ou o nome dela."""
    p = lido.pilares[0]
    lido.chapas_metalicas.append(chapa("NOVA", 1000 * p.x - 300, 1000 * p.y - 300, 1500, 600, 600, 10))
    choques = [c for c in cf.conferir(lido) if c.tipo == cf.CHOQUE]
    assert [set(c.nomes) for c in choques] == [{"NOVA", p.nome}]


def test_ignorar_caso_com_peca_lida(lido):
    p = lido.pilares[0]
    lido.chapas_metalicas.append(chapa("NOVA", 1000 * p.x - 300, 1000 * p.y - 300, 1500, 600, 600, 10))
    [c] = dos_choques(lido)
    cm.Historico(Projeto(edificios=[lido])).executar(cf.ignorar(lido, [c]))
    assert [bool(x.ignorado) for x in cf.conferir(lido) if x.tipo == cf.CHOQUE] == [True]


# --- Central e emissão --------------------------------------------------------------------------------------------------
def _da_central(projeto, e) -> list:
    return av.montar_central(projeto, e).avisos()


def com_choque() -> Edificio:
    return edificio(chapa("C1", 0, 0, 0, 200, 200, 10), chapa("C2", 50, 100, 5, 100, 150, 10, EM_PE))


def test_texto_dos_abertos_e_a_linha_da_central():
    e = com_choque()
    projeto = Projeto(edificios=[e])
    assert cf.abertos(cf.conferir(e)).startswith("1 choque")
    [a] = [x for x in _da_central(projeto, e) if x.codigo == "ACO-10"]
    assert "1 choque" in a.mensagem
    cm.Historico(Projeto(edificios=[e])).executar(cf.ignorar(e, cf.conferir(e)))
    assert cf.abertos(cf.conferir(e)) == "" and not [x for x in _da_central(projeto, e) if x.codigo == "ACO-10"]


def test_encontro_sem_ligacao_nao_segura_a_emissao():
    casos = cf.conferir(galpao().e)
    assert casos and cf.abertos(casos) == ""


@pytest.mark.parametrize("escolha, segue", [("emitir", True), ("conferir", False), ("", False)])
def test_a_emissao_pergunta(qtbot, escolha, segue):
    from estructo.modelo.emissao import CONTEUDO_METALICA, Folha
    from estructo_ui.janela_principal import JanelaPrincipal
    e = com_choque()
    folha = Folha(conteudo=CONTEUDO_METALICA)
    e.folhas.append(folha)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(Projeto(edificios=[e]))
    perguntas, abertas = [], []
    j.perguntar_erros_do_aco = lambda texto: perguntas.append(texto) or escolha
    j.conferir_modelo_de_aco = lambda: abertas.append(1)
    assert j._conferir_aco_antes_de_emitir(e, {folha.id}) is segue
    assert "1 choque" in perguntas[0] and len(abertas) == (escolha == "conferir")
    assert j._conferir_aco_antes_de_emitir(e, set()) and len(perguntas) == 1                  # sem folha da metálica, não pergunta


# --- o que o modelo sobrepõe sem ser erro, e o que não fecha -------------------------------------------------------------
def com_laje(*furos, contorno=((0, 0), (6, 0), (6, 5), (0, 5))):
    g = galpao()
    g.e.pavimentos[1].lajes.append(Laje("L1", contorno=list(contorno), furos=[list(f) for f in furos]))
    return g


def test_piso_com_laje_e_vigas_ligadas_nao_tem_choque():
    g = com_laje()
    fazer(g, lgm.TOPO, g.v1, *g.e.pilares)
    fazer(g, lgm.SIMPLES, g.v3, g.v1)
    assert not dos_choques(g.e)


def test_diagonal_que_chega_ao_no_do_piso_nao_se_choca_com_a_laje():
    assert not dos_choques(com_laje().e)                                       # a D1 vai do pé do P1 ao topo do P2, no mezanino
    g = com_laje()
    g.e.barras_metalicas.append(bm.BarraMetalica("B9", inicio=(1.0, 2.5, 3.95), fim=(2.5, 2.5, 3.95), perfil="TQ 80 × 3,00"))
    assert not dos_choques(g.e)                                                # deitada, faz de viga de piso


@pytest.mark.parametrize("furos, contorno", [
    ([[(4, 4), (6, 4), (6, 5), (4, 5)]], ((0, 0), (6, 0), (6, 5), (0, 5))),                       # encostado na borda
    ([[(5, 4), (8, 4), (8, 8), (5, 8)]], ((0, 0), (6, 0), (6, 5), (0, 5))),                       # sai do contorno
    ([[(1, 1), (3, 1), (3, 3), (1, 3)], [(2, 2), (4, 2), (4, 4), (2, 4)]], ((0, 0), (6, 0), (6, 5), (0, 5))),         # um sobre o outro
    ([], ((0, 0), (6, 0), (6, 5), (0, 5), (0, 0))), ([], ((0, 0), (6, 5), (6, 0), (0, 5)))])
def test_laje_fora_do_comum_nao_para_a_central(furos, contorno):
    g = com_laje(*furos, contorno=contorno)
    assert cf.conferir_tudo(g.e)[1] == ()
    assert not [a for a in _da_central(g.projeto, g.e) if a.codigo == "ACO-10"]


def test_erro_da_conferencia_vira_aviso_e_nao_para_o_processamento(monkeypatch):
    def quebra(_e):
        raise ZeroDivisionError("teste")
    monkeypatch.setattr(cf, "conferir_tudo", quebra)
    e = com_choque()
    [a] = cf.avisos_da_central(None, e)
    assert "não terminou" in a.mensagem


def test_a_central_nao_confere_de_novo_o_mesmo_modelo(monkeypatch):
    e, vezes, original = com_choque(), [], cf.conferir_tudo
    monkeypatch.setattr(cf, "conferir_tudo", lambda x: vezes.append(1) or original(x))
    assert cf.avisos_da_central(None, e) == cf.avisos_da_central(None, e) and len(vezes) == 1
    e.chapas_metalicas.pop()
    cf.avisos_da_central(None, e)
    assert len(vezes) == 2


def _pilar_de_aco(*vigas) -> Edificio:
    e = com_concreto()
    p = Pilar("P1", nasce_pavimento_id=e.pavimentos[0].id, morre_pavimento_id=e.pavimentos[1].id, lances=[LancePilar(e.pavimentos[1].id, perfil="HP 250 × 62,0")])
    e.pilares.append(p)
    e.pavimentos[1].vigas += vigas
    return e


def test_viga_de_concreto_que_chega_ao_pilar_de_aco_e_encontro_e_a_que_o_atravessa_e_choque():
    e = _pilar_de_aco(Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    assert not dos_choques(e) and [c for c in cf.conferir(e) if c.tipo == cf.SEM_LIGACAO and set(c.nomes) == {"P1", "V1"}]
    e = _pilar_de_aco(Viga("V1", b=0.20, h=0.50, pontos=[(-4.0, 0.0), (4.0, 0.0)]))
    assert [set(c.nomes) for c in dos_choques(e)] == [{"P1", "V1"}]


def test_viga_de_aco_no_lance_de_concreto_do_pilar_misto():
    e = _pilar_de_aco()
    alto = Pavimento("Cobertura", cota=6.0, pe_direito=3.0)
    e.pavimentos.append(alto)
    [p] = e.pilares
    p.morre_pavimento_id = alto.id
    p.lances = [LancePilar(e.pavimentos[1].id, 0.40, 0.40), LancePilar(alto.id, perfil="HP 250 × 62,0")]
    e.barras_metalicas.append(bm.BarraMetalica("B1", inicio=(-2.0, 0.0, 1.5), fim=(2.0, 0.0, 1.5), perfil="TQ 80 × 3,00"))
    assert [set(c.nomes) for c in dos_choques(e)] == [{"B1", "P1 (concreto)"}]


def test_pilar_lido_sobre_a_sapata_nao_e_choque(lido):
    from estructo.aplicacao import catalogo as cat
    cm.aplicar(lido, cat.criar_sapata(lido, lido.pavimentos[0].id, [lido.pilares[0].id], b=150.0, l=150.0))
    assert not dos_choques(lido)


def test_barra_que_chega_a_peca_lida_sai_uma_vez(lido):
    p = lido.pilares[0]
    lido.barras_metalicas.append(bm.BarraMetalica("B9", inicio=(p.x, p.y, 1.5), fim=(p.x, p.y + 3.0, 1.5), perfil="TQ 80 × 3,00"))
    assert [c.tipo for c in cf.conferir(lido) if set(c.nomes) == {"B9", p.nome}] == [cf.SEM_LIGACAO]


def test_peca_lida_com_o_solido_aberto_fica_de_fora_com_o_nome(lido):
    from estructo.modelo import pecas_detalhadas as pd
    peca = lido.detalhamentos_metalicos[0].pecas[0]
    parte = next(x for x in peca.partes if x.tipo == pd.CHAPA)
    parte.faces = parte.faces[:-1]
    casos, abertas = cf.conferir_tudo(lido)
    assert casos == [] and len(abertas) == 1 and (peca.marca or "") in abertas[0]
    assert "1 peça ficou fora" in cf.avisos_da_central(None, lido)[0].mensagem
