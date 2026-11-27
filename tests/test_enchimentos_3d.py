"""P.14b: enchimentos e cubetas na vista 3D (só desenho; o peso próprio segue `cargas.somatorios`).

Oráculo independente (conta à mão): laje 5,0 × 4,0 m com a cubeta de teste T80 (pegada 0,70 × 0,70, altura 0,20,
capa 0,05, afastamento 0,10) tem 24 vazios (6 × 4, `test_enchimentos_lajes.test_retangulo_centralizado`). Por
ocorrência: capa 5,0 · 4,0 · 0,05 = 1,000 m³; nervuras (20,0 − 24 · 0,49) · 0,20 = 8,24 · 0,20 = 1,648 m³; vazios
24 · 0,49 · 0,20 = 2,352 m³; soma 5,000 m³ = 20,0 · 0,25 (a laje maciça de mesma espessura).
"""
from __future__ import annotations

import pytest

from estructo.cena3d import Cena3D
from estructo.estilo3d import EstiloVisualizacao
from estructo.geometria import solidos as so
from estructo.modelo import comandos as cm
from estructo.modelo import enchimentos as en
from tests.test_enchimentos_lajes import ITEM, _projeto
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def _distribuida(peso=0.0):
    projeto, ed, laje = _projeto()
    hist = cm.Historico(projeto)
    item = ITEM if not peso else en.ItemEnchimento(ITEM.nome, ITEM.fabricante, ITEM.tipo_laje, ITEM.forma, capa=0.05)
    hist.executar(en.distribuir_nas_lajes(ed, [laje.id], item, 0.05, 0.0, en.CriteriosDistribuicao(0.10)))
    if peso:
        laje.nervura.peso_enchimento = peso
    pav = next(p for p in ed.pavimentos if laje in p.lajes)
    return hist, ed, pav, laje


def test_capa_nervuras_e_vazios_por_ocorrencia():
    _, ed, pav, laje = _distribuida()
    assert len(laje.nervura.vazios) == 24
    macica = so.solidos_da_laje(ed, laje, pav.id, pav.aberturas)
    vista = so.solidos_da_laje_na_vista(ed, laje, pav.id, pav.aberturas)
    for base in macica:
        dela = [p for p in vista if p.ocorrencia == base.ocorrencia]
        capa = [p for p in dela if p.tipo == "Laje" and p.id == base.id]
        nervuras = [p for p in dela if p.tipo == "Laje" and p.id != base.id]
        vazios = [p for p in dela if p.tipo == "Cubeta"]
        assert len(capa) == 1 and capa[0].z1 == pytest.approx(base.z1) and capa[0].altura == pytest.approx(0.05)
        assert capa[0].volume == pytest.approx(1.000)
        assert sum(p.volume for p in nervuras) == pytest.approx(1.648)
        assert all(p.z0 == pytest.approx(base.z0) and p.altura == pytest.approx(0.20) for p in nervuras)
        assert len(vazios) == 24 and sum(p.volume for p in vazios) == pytest.approx(2.352)
        assert sum(p.volume for p in dela) == pytest.approx(base.volume) == pytest.approx(5.000)
        # o elemento do vazio é a cubeta: a seleção do 3D é a da planta
        assert sorted(p.elemento_id for p in vazios) == sorted(en.id_da_cubeta(laje.id, k) for k in range(24))


def test_peso_proprio_nao_muda_e_sem_vazios_fica_a_laje_de_sempre():
    _, ed, pav, laje = _distribuida()
    assert [p.volume for p in so.solidos_da_laje(ed, laje, pav.id)] == pytest.approx(
        [5.0] * len(so.solidos_da_laje(ed, laje, pav.id)))
    laje.nervura.vazios = []
    assert so.solidos_da_laje_na_vista(ed, laje, pav.id) == so.solidos_da_laje(ed, laje, pav.id)


def test_enchimento_com_material_e_trelicada_ficam_opacos():
    _, ed, pav, laje = _distribuida(peso=0.15)
    assert {p.tipo for p in so.solidos_dos_enchimentos(ed, laje, pav.id)} == {"Enchimento"}
    laje.nervura.peso_enchimento = 0.0
    assert {p.tipo for p in so.solidos_dos_enchimentos(ed, laje, pav.id)} == {"Cubeta"}
    estilo = EstiloVisualizacao()
    assert estilo.opacidade("Enchimento") == 1.0 and estilo.opacidade("Cubeta") < 1.0
    assert estilo.cor("Enchimento") != estilo.cor("Laje") and not estilo.validar()


def test_cena_refaz_os_vazios_ao_mover_e_apagar_cubetas():
    hist, ed, pav, laje = _distribuida()
    cena = Cena3D()
    cena.carregar(ed)
    ocorrencias = len(so.solidos_da_laje(ed, laje, pav.id))
    c0 = en.id_da_cubeta(laje.id, 0)
    assert len([p for p in cena.prismas() if p.elemento_id == c0]) == ocorrencias
    antes = next(p for p in cena.prismas() if p.elemento_id == c0).contorno
    dif = hist.executar(cm.mover(ed, [c0], 0.05, 0.0))
    cena.aplicar(dif)
    depois = next(p for p in cena.prismas() if p.elemento_id == c0).contorno
    assert depois[0][0] == pytest.approx(antes[0][0] + 0.05)
    assert {p.id for p in cena.exibidos.values() if p.elemento_id == c0} == \
        {p.id for p in cena.prismas() if p.elemento_id == c0}
    dif = hist.executar(en.apagar_cubetas(ed, [en.id_da_cubeta(laje.id, k) for k in range(24)]))
    cena.aplicar(dif)
    assert not [p for p in cena.prismas() if p.tipo == "Cubeta"]
    assert not [p for p in cena.exibidos.values() if p.tipo == "Cubeta"]


# --- copiar, espelhar e o painel (P.14b) ------------------------------------------------------------------------------
def test_copiar_cubeta_fica_na_laje_e_recusa_fora():
    # a cubeta 0 tem centro (0,50; 0,80) (malha à mão do teste_retangulo_centralizado); copiada de (+0,40; +0,40) vai a
    # (0,90; 1,20), dentro da laje 5 × 4; copiada de (+5,0; 0) cairia em x = 5,5, fora
    hist, ed, pav, laje = _distribuida()
    c0 = en.id_da_cubeta(laje.id, 0)
    assert tuple(laje.nervura.vazios[0].centro) == pytest.approx((0.5, 0.8))
    dif = hist.executar(cm.copiar(ed, [c0], 0.40, 0.40))
    assert len(laje.nervura.vazios) == 25 and tuple(laje.nervura.vazios[24].centro) == pytest.approx((0.9, 1.2))
    assert tuple(laje.nervura.vazios[0].centro) == pytest.approx((0.5, 0.8))
    assert en.ids_novos(dif, [c0]) == [en.id_da_cubeta(laje.id, 24)]
    with pytest.raises(cm.ComandoRecusado):
        cm.copiar(ed, [c0], 5.0, 0.0)
    hist.desfazer()
    assert len(laje.nervura.vazios) == 24


def test_espelhar_cubeta_pela_reta():
    # reta vertical x = 2,5 (meio da laje): (0,50; 0,80) → (4,50; 0,80). Reta a 45° pela origem: (x, y) → (y, x)
    hist, ed, pav, laje = _distribuida()
    c0 = en.id_da_cubeta(laje.id, 0)
    hist.executar(cm.espelhar(ed, [c0], (2.5, 0.0), (2.5, 4.0)))
    assert len(laje.nervura.vazios) == 25 and tuple(laje.nervura.vazios[24].centro) == pytest.approx((4.5, 0.8))
    hist.executar(cm.espelhar(ed, [c0], (0.0, 0.0), (1.0, 1.0), apagar_originais=True))
    assert len(laje.nervura.vazios) == 25 and tuple(laje.nervura.vazios[0].centro) == pytest.approx((0.8, 0.5))
    assert en._refletir((3.0, 1.0), (0.0, 0.0), (1.0, 1.0)) == pytest.approx((1.0, 3.0))


def test_alterar_cubeta_posicao_e_medida_pelo_comando():
    hist, ed, pav, laje = _distribuida()
    ids = [en.id_da_cubeta(laje.id, k) for k in (0, 1)]
    hist.executar(en.alterar_cubetas(ed, ids, medida_x=0.35))
    assert [v.medida_x for v in laje.nervura.vazios[:3]] == [0.35, 0.35, 0.0]
    hist.executar(en.alterar_cubetas(ed, ids[:1], x=1.0, y=1.5))
    assert tuple(laje.nervura.vazios[0].centro) == (1.0, 1.5)
    for ruim in ({"medida_x": -0.1}, {"medida_y": 0.71}):          # pegada da T80: 0,70 × 0,70
        with pytest.raises(cm.ComandoRecusado):
            en.alterar_cubetas(ed, ids, **ruim)
    hist.desfazer()
    hist.desfazer()
    assert laje.nervura.vazios[0].medida_x == 0.0 and tuple(laje.nervura.vazios[0].centro) == pytest.approx((0.5, 0.8))


def test_painel_da_cubeta_mostra_e_altera_pelo_dominio(janela_planta):
    from estructo_ui.janelas import elementos as jel
    janela, planta, ed, tipo = janela_planta
    laje = next(x for x in tipo.lajes if len(x.contorno) >= 3)
    janela._executar_dominio(en.distribuir_nas_lajes(ed, [laje.id], ITEM, 0.05, 0.0, en.CriteriosDistribuicao(0.10)))
    assert laje.nervura.vazios
    c0 = en.id_da_cubeta(laje.id, 0)
    janela._selecionar_do_3d(frozenset({c0}))
    assert janela.inspector.descricao is jel.DESCRICAO_CUBETA
    o = janela.inspector.objetos[0]
    assert o.get("pegada") == "70,0 × 70,0 cm" and o.get("forma") == "T80"
    x0 = laje.nervura.vazios[0].centro[0]
    janela._aplicar_propriedades({"x": x0 + 0.05, "medida_y": 0.30})
    assert laje.nervura.vazios[0].centro[0] == pytest.approx(x0 + 0.05) and laje.nervura.vazios[0].medida_y == 0.30
    janela.pilha_desfazer.undo()
    assert laje.nervura.vazios[0].centro[0] == pytest.approx(x0) and laje.nervura.vazios[0].medida_y == 0.0


def test_solido_sob_a_capa_sem_arestas_que_atravessam_a_capa():
    # quadrado de 4 vértices: prisma comum tem 4 (baixo) + 4 (cima) + 4 (verticais) = 12 arestas; vazio sob a capa só
    # as 4 de baixo; nervuras (tipo Laje) com um furo: 4 + 4 de baixo e as 4 verticais do contorno, sem as do furo
    from estructo.geometria.solidos import Prisma
    from estructo_ui.vista3d.malha import _peca
    q = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
    furo = ((0.25, 0.25), (0.75, 0.25), (0.75, 0.75), (0.25, 0.75))
    z = {p: _peca(p)[2] for p in (Prisma("a", "a", "Laje", "p", 1, q, (), 0.0, 1.0),
                                  Prisma("b", "b", "Cubeta", "p", 1, q, (), 0.0, 1.0, topo_coberto=True),
                                  Prisma("c", "c", "Laje", "p", 1, q, (furo,), 0.0, 1.0, topo_coberto=True))}
    a, b, c = z.values()
    assert (len(a), len(b), len(c)) == (12, 4, 12)
    pontos = _peca(Prisma("b", "b", "Cubeta", "p", 1, q, (), 0.0, 1.0, topo_coberto=True))[0]
    assert all(pontos[i][2] == 0.0 and pontos[j][2] == 0.0 for i, j in b)
    _, ed, pav, laje = _distribuida()
    vista = so.solidos_da_laje_na_vista(ed, laje, pav.id, pav.aberturas)
    assert all(p.topo_coberto for p in vista if p.tipo == "Cubeta" or ":nervuras:" in p.id)
    assert not any(p.topo_coberto for p in vista if p.tipo == "Laje" and ":nervuras:" not in p.id)
