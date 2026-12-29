"""AS.11n: o rodapé do guarda-corpo sem entrar na placa do montante, e o montante da escada helicoidal sem entrar no corrimão nem nas travessas.

As medidas esperadas são contas à mão, em mm."""
import copy
import math
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import conferencia_modelo as cf
from estructo.aco.fabricacao import fabricacao
from estructo.aplicacoes import catalogo_ligacoes as ct
from estructo.geometria.solidos import solidos_do_edificio, solidos_do_elemento
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.arquivo_provisorio import abrir, salvar
from estructo.modelo.ligacoes_modelo import dos_perfis
from estructo.modelo.macros_guarda_corpo import _sem_as_placas
from estructo_ui.vista_trabalho.figura_da_ligacao import exemplo, ligar

HELICOIDAIS = ["helicoidal", "helicoidal-horaria"]


def casos(e) -> list:
    return [(c.tipo, c.nomes) for c in cf.conferir(e) if c.tipo != cf.SEM_LIGACAO]


def guarda_corpo(ident: str, **parametros):
    m = ct.POR_ID[ident]
    projeto, e, ids = exemplo(m)
    cm.Historico(projeto).executar(cj.lancar(e, cj.ConjuntoMetalico("GC1", m.tipo, [], (1.0, 0.0, 0.0), (0.0, -1.0, 0.0), ids, {**m.parametros(), **parametros})))
    return e


def rodape(e) -> list[tuple[float, float]]:
    [c] = [x for x in e.chapas_metalicas if ".RD" in x.nome]
    return [(1000 * x, 1000 * y) for x, y in c.contorno]


@pytest.mark.parametrize("ident", ["guarda-corpo", "guarda-corpo-balaustres", *HELICOIDAIS])
def test_nada_se_choca_no_exemplo_da_figura(ident):
    assert casos(ligar(ct.POR_ID[ident])[0]) == []


def test_o_rodape_se_recorta_em_cada_placa_na_viga_em_nivel():
    """Placa de 12,5 e solda de 5 mm em volta do pé: o recorte vai a 12,5 + 5 + 5 de folga = 22,5 mm da viga. A placa tem 75 mm para cada lado do montante, e
    o recorte 80: 160 mm no do meio. Fora deles o rodapé segue a 10 mm do piso, com os 100 mm de altura."""
    e = guarda_corpo("guarda-corpo-balaustres")
    p = rodape(e)
    assert {round(y, 2) for _x, y in p} == {10.0, 22.5, 110.0}
    no_meio = sorted(x for x, y in p if y == pytest.approx(10.0))
    assert no_meio == pytest.approx([105.0, 1145.0, 1305.0, 2345.0])        # montantes a 25, 1225 e 2425 mm da ponta do rodapé


def test_sem_placa_o_rodape_fica_inteiro():
    e = guarda_corpo("guarda-corpo-balaustres", fixacao=cj.EM_CIMA)
    assert len(rodape(e)) == 4 and casos(e) == []


def test_placa_mais_alta_que_o_rodape_e_recusada():
    with pytest.raises((cj.ConjuntoInvalido, cm.ComandoRecusado), match="corta o rodapé"):
        guarda_corpo("guarda-corpo-balaustres", t_placa=50.0, rodape=45.0)


@pytest.mark.parametrize("ident", HELICOIDAIS)
def test_a_travessa_encosta_no_montante_em_volta_toda(ident):
    """A ponta da travessa fica na superfície do montante: nenhum canto dela entra nele, e a parede toca nele em cada geratriz (de fora ou de dentro)."""
    e, _ids = ligar(ct.POR_ID[ident])
    [c] = e.conjuntos_metalicos
    por_id = {b.id: b for b in e.barras_metalicas}
    raio, r_fora, r_dentro = 42.2 / 2, 33.7 / 2, 33.7 / 2 - 2.0
    for ponta, chave in enumerate(("MT5A", "MT6A")):
        montante, travessa = por_id[c.barras[chave]], por_id[c.barras["TV5A"]]
        [s] = solidos_do_elemento(e, travessa.id)
        v = 1000 * (np.array(s.vertices) - np.array(montante.inicio))
        fim = np.array(travessa.fim if ponta else travessa.inicio)
        v = v[np.linalg.norm(np.array(s.vertices) - fim, axis=1) < 0.05]
        longe = np.hypot(v[:, 0], v[:, 1])
        assert len(v) == 48
        assert longe.min() > raio - 0.05
        # na sela a aresta de dentro toca e a de fora fica a √(21,10² − 14,85²) ao longo do tubo, com 16,85 de lado
        assert longe.max() == pytest.approx(math.hypot(math.sqrt(raio ** 2 - r_dentro ** 2), r_fora), abs=0.3)


def test_travessa_mais_grossa_que_o_montante_sai_plana():
    m = ct.POR_ID["helicoidal"]
    projeto, e, _ids = exemplo(m)
    from estructo_ui.vista_trabalho.figura_da_ligacao import _escada
    c = _escada(m, "EH1")
    c.parametros.update(montante="TC 33,70 × 2,00", travessa="TC 42,20 × 2,00")
    cm.Historico(projeto).executar(cj.lancar(e, c))
    assert not e.conjuntos_metalicos[0].bocas and casos(e) == []


def test_as_bocas_se_gravam_e_vao_na_copia(tmp_path):
    projeto, e, _ids = exemplo(ct.POR_ID["helicoidal"])
    from estructo_ui.vista_trabalho.figura_da_ligacao import _escada
    cm.Historico(projeto).executar(cj.lancar(e, _escada(ct.POR_ID["helicoidal"], "EH1")))
    [c] = e.conjuntos_metalicos
    travessas = {i for k, i in c.barras.items() if k.startswith("TV")}
    assert len(c.bocas) == 2 * len(travessas) and {b[0] for b in c.bocas} == travessas
    salvar(projeto, tmp_path / "a.estructo")
    assert abrir(tmp_path / "a.estructo").edificios[0].conjuntos_metalicos[0].bocas == c.bocas
    copia = copy.deepcopy(c)
    cj.trocar_ids(copia, {i: "n" + i for i in c.barras.values()})
    assert [b[0] for b in copia.bocas] == ["n" + b[0] for b in c.bocas] and [b[1:] for b in copia.bocas] == [b[1:] for b in c.bocas]


def test_projeto_antigo_sem_bocas_abre_como_estava():
    from estructo.modelo.conjuntos_metalicos import ConjuntoMetalico
    assert ConjuntoMetalico().bocas == []


def test_na_chegada_o_montante_acaba_debaixo_dos_dois_corrimaos():
    """Onde o corrimão deixa de subir, o topo do montante fica abaixo do fundo do tubo inclinado e do que segue em nível."""
    e, _ids = ligar(ct.POR_ID["helicoidal"])
    [c] = e.conjuntos_metalicos
    por_id = {b.id: b for b in e.barras_metalicas}
    n = max(int(k[2:-1]) for k in c.barras if k.startswith("MT"))
    montante, chega, segue = (por_id[c.barras[k]] for k in (f"MT{n}A", f"CO{n - 1}", f"CO{n}"))
    assert segue.inicio[2] == pytest.approx(segue.fim[2]) and chega.fim[2] - chega.inicio[2] > 0.1
    [s] = solidos_do_elemento(e, montante.id)
    topo = [np.array(p) for p in s.vertices if p[2] > montante.fim[2] - 0.05]
    J, rc = np.array(segue.inicio), 0.0211
    for tubo, lado in ((chega, -1.0), (segue, 1.0)):
        d = np.array(tubo.fim) - np.array(tubo.inicio)
        u = d / np.linalg.norm(d)
        plano = u[:2] / np.linalg.norm(u[:2])
        for p in topo:
            if lado * float((p - J)[:2] @ plano) > 0.002:
                w = p - J
                assert np.linalg.norm(w - (w @ u) * u) > rc - 0.0012, tubo.nome


@pytest.mark.parametrize("nome, sai_plana", [("TC 33,70 × 3,00", False), ("TC 48,30 × 3,00", True), ("TC 60,30 × 3,00", True), ('L 2" × 1/8"', True)])
def test_travessa_com_o_perfil_trocado_a_mao_nao_derruba_o_modelo(nome, sai_plana):
    """O montante tem 42,2 mm: a de 33,7 segue em boca de lobo; a mais grossa e a cantoneira não têm essa curva e ficam planas."""
    e, _ids = ligar(ct.POR_ID["helicoidal"])
    [c] = e.conjuntos_metalicos
    ident = c.barras["TV5A"]
    cm.aplicar(e, cm.alterar(e, ident, perfil=nome))
    [s] = solidos_do_elemento(e, ident)
    travessa = next(b for b in e.barras_metalicas if b.id == ident)
    eixo = np.array(travessa.fim) - np.array(travessa.inicio)
    ao_longo = (np.array(s.vertices) - np.array(travessa.inicio)) @ (eixo / np.linalg.norm(eixo))
    da_ponta = ao_longo[ao_longo < np.linalg.norm(eixo) / 2]
    assert (np.ptp(da_ponta) < 1e-5) == sai_plana
    assert solidos_do_edificio(e) and fabricacao(e).marcas
    assert not sai_plana or ident not in {i for i, x in dos_perfis(e).items() if x.bocas}


def test_travessa_deslocada_para_o_lado_nao_derruba_o_modelo():
    """A 4,5 mm do eixo, a de 33,7 passa de lado: 16,85 + 4,5 > 21,1."""
    e, _ids = ligar(ct.POR_ID["helicoidal"])
    ident = e.conjuntos_metalicos[0].barras["TV5A"]
    cm.aplicar(e, cm.alterar(e, ident, desloc_lateral=0.0045))
    assert solidos_do_edificio(e) and fabricacao(e).marcas


@pytest.mark.parametrize("inclinacao", [0.0, 0.7])
def test_dois_recortes_que_se_juntam_viram_um_so(inclinacao):
    """Placas de 150 mm a cada 155: em nível os recortes de 160 mm se cobrem; inclinadas, cos 0,819, eles têm
    150·0,819 + 12,5·0,7·0,819 + 10 = 140 mm e sobraria um dente de 15. Viram um só, sem ponto repetido nem no meio de um lado reto."""
    e = guarda_corpo("guarda-corpo-balaustres")
    [gc] = e.conjuntos_metalicos
    apoio = SimpleNamespace(perfil=next(b.perfil for b in e.barras_metalicas if b.id in gc.base))
    contorno = [(x, y + inclinacao * x) for x, y in ((0.0, 10.0), (1000.0, 10.0), (1000.0, 160.0), (0.0, 160.0))]
    placas = [(s, 0.0125 + inclinacao * s, inclinacao, apoio) for s in (0.4, 0.555)]
    p = np.array(_sem_as_placas(contorno, placas, gc.parametros, 0.0, 0.0, 0.0))
    antes, depois = p - np.roll(p, 1, axis=0), np.roll(p, -1, axis=0) - p
    assert len(p) == 8 and np.linalg.norm(depois, axis=1).min() > 5.0
    assert np.abs(antes[:, 0] * depois[:, 1] - antes[:, 1] * depois[:, 0]).min() > 1.0


def test_rodape_com_uma_tira_fina_em_cima_da_placa_e_recusado():
    """Rodapé de 40 a 10 do piso acaba em 50; a placa de 25 com a solda de 8 e a folga corta até 38: ficariam 12 mm."""
    with pytest.raises((cj.ConjuntoInvalido, cm.ComandoRecusado), match="menos de 20 mm"):
        guarda_corpo("guarda-corpo-balaustres", t_placa=25.0, perna=8.0, rodape=40.0)
