"""P.12e1c (24/12/2026, D-2831): o consolo no modelo: família, lugar no pilar e na viga, edição junto com o dono, arquivo e 3D.

Oráculo à mão, no pórtico da PRE.4a: pilares 40 × 40 em (0; 0) e (8; 0), viga 20 × 60 no eixo y = 0. Consolo de 40 × 40, 20 cm na
ponta e 20 de mísula: 40 cm na face; volume = 0,40 · 0,40 · (0,20 + 0,20/2) = 0,048 m³.
"""
import copy
import math

import pytest

from estructo import processamento as pr
from estructo.cena3d import Cena3D
from estructo.geometria import solidos as so
from estructo.modelo import Consolo, FamiliaConsolo, validar
from estructo.modelo import arquivo_provisorio as arq
from estructo.modelo import comandos as cmd
from estructo.modelo import consolos as cs
from estructo.modelo import elementos as el
from estructo.modelo.comandos import ComandoRecusado, Historico
from estructo.modelo.revisoes import calcular_hash
from tests.test_peca_pre_moldada_pre4 import portico


def com_consolo(**k):
    """O pórtico com um consolo na face direita (x = 0,20) do primeiro pilar, 61 cm abaixo do nível."""
    p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0), **k)
    pav = e.pavimentos[1]
    h = Historico(p)
    f = FamiliaConsolo("CS1")
    h.executar(cmd.criar(e, f))
    c = Consolo("C1", familia_id=f.id, rebaixo=0.61, **cs.no_ponto(e, pav, (0.21, 0.02)))
    h.executar(cmd.criar(e, c, pav.id))
    return p, e, pav, h, pav.consolos[0]


def erros(p):
    return [x.mensagem for x in validar(p) if x.severidade == "erro"]


def caixa(s):
    return [round(v, 4) for v in s.caixa]


def test_lugar_no_pilar_e_solido():
    p, e, pav, _h, c = com_consolo()
    assert c.hospedeiro_id == e.pilares[0].id and c.afastamento == 0.0 and math.cos(c.direcao + e.pilares[0].angulo) == pytest.approx(1.0)
    s, = so.solidos_do_elemento(e, c.id)
    assert caixa(s) == [0.2, -0.2, round(pav.cota - 1.01, 4), 0.6, 0.2, round(pav.cota - 0.61, 4)]
    assert s.volume == pytest.approx(0.048)
    from estructo.modelo.muros import volume_da_malha
    assert volume_da_malha(s.vertices, s.triangulos) == pytest.approx(0.048)
    assert not erros(p)


def test_clique_fora_do_meio_afasta_e_longe_nao_acha():
    _p, e, pav, _h, _c = com_consolo()
    lugar = cs.no_ponto(e, pav, (0.21, 0.15))
    assert lugar["afastamento"] == pytest.approx(0.15)
    assert cs.no_ponto(e, pav, (3.0, 2.0)) is None


@pytest.mark.parametrize("y,lado,x", ((0.11, cs.ESQUERDA, (0.1, 0.5)), (-0.11, cs.DIREITA, (-0.5, -0.1))))
def test_lugar_na_viga(y, lado, x):
    p, e, pav, h, c = com_consolo()
    lugar = cs.no_ponto(e, pav, (3.0, y))
    assert lugar == {"hospedeiro_id": pav.vigas[0].id, "posicao": 3.0, "lado": lado}
    h.executar(cmd.criar(e, Consolo("C2", familia_id=c.familia_id, rebaixo=0.1, **lugar), pav.id))
    s, = so.solidos_do_elemento(e, pav.consolos[1].id)
    assert caixa(s)[:2] == [2.8, x[0]] and caixa(s)[3:5] == [3.2, x[1]]
    assert not erros(p)


def test_pilar_circular_encosta_em_toda_a_largura():
    """D = 40, b = 20: no eixo a face está a 20 cm; a 10 cm dele, a √(20² − 10²) = 17,32 cm: entra 2,68 cm."""
    _p, e, pav, _h, c = com_consolo()
    secao = so.circulo_pilar(0.0, 0.0, 0.40)
    assert cs._no_pilar(secao, 0.0, 0.0, 0.20).recuo == pytest.approx(0.0268, abs=2e-3)


def test_acompanha_o_pilar_que_move_e_gira():
    p, e, pav, h, c = com_consolo()
    q = e.pilares[0]
    h.executar(cmd.mover(e, [q.id], 0.0, 0.5))
    assert caixa(so.solidos_do_elemento(e, c.id)[0])[:2] == [0.2, 0.3]
    h.desfazer()
    h.executar(cmd.girar(e, [q.id], (0.0, 0.0), math.pi / 2))
    x0, y0, _z, x1, y1, _z1 = caixa(so.solidos_do_elemento(e, c.id)[0])
    assert (x0, y0, x1, y1) == (-0.2, 0.2, 0.2, 0.6)


def test_mover_so_o_consolo_corre_na_face():
    _p, e, pav, h, c = com_consolo()
    h.executar(cmd.mover(e, [c.id], 0.3, 0.05))
    assert caixa(so.solidos_do_elemento(e, c.id)[0])[:2] == [0.2, -0.15]


@pytest.mark.parametrize("apagar", (True, False))
def test_espelhar_leva_o_consolo_para_o_outro_lado(apagar):
    _p, e, pav, h, c = com_consolo()
    h.executar(cmd.alterar(e, c.id, afastamento=0.05))
    h.executar(cmd.espelhar(e, [e.pilares[0].id], (2.0, 0.0), (2.0, 1.0), apagar_originais=apagar))
    s = so.solidos_do_elemento(e, pav.consolos[-1].id)[0]          # x → 4 − x; o y não muda
    assert caixa(s)[:2] == [3.4, -0.15] and caixa(s)[3:5] == [3.8, 0.25]
    assert len(pav.consolos) == (1 if apagar else 2)


def test_espelhar_a_viga():
    _p, e, pav, h, c = com_consolo()
    v = pav.vigas[0]
    h.executar(cmd.criar(e, Consolo("C2", familia_id=c.familia_id, rebaixo=0.1, hospedeiro_id=v.id, posicao=3.0), pav.id))
    h.executar(cmd.espelhar(e, [v.id], (4.0, 0.0), (4.0, 1.0), apagar_originais=True))
    s = so.solidos_do_elemento(e, pav.consolos[1].id)[0]           # x → 8 − x: 5 m
    assert caixa(s)[:2] == [4.8, 0.1]


def test_copiar_o_pilar_leva_o_consolo():
    _p, e, pav, h, c = com_consolo()
    h.executar(cmd.copiar(e, [e.pilares[0].id], 0.0, 4.0))
    novo = pav.consolos[1]
    assert novo.hospedeiro_id == e.pilares[-1].id and novo.nome != c.nome
    assert caixa(so.solidos_do_elemento(e, novo.id)[0])[:2] == [0.2, 3.8]


def test_dividir_e_unir_a_viga():
    _p, e, pav, h, c = com_consolo()
    v = pav.vigas[0]
    for nome, s in (("C2", 2.0), ("C3", 6.0)):
        h.executar(cmd.criar(e, Consolo(nome, familia_id=c.familia_id, rebaixo=0.1, hospedeiro_id=v.id, posicao=s), pav.id))
    antes = [caixa(so.solidos_do_elemento(e, x.id)[0]) for x in pav.consolos]
    h.executar(cmd.dividir_viga(e, v.id, 5.0, "V9"))
    assert pav.consolos[2].hospedeiro_id == pav.vigas[-1].id and pav.consolos[2].posicao == pytest.approx(1.0)
    assert [caixa(so.solidos_do_elemento(e, x.id)[0]) for x in pav.consolos] == antes
    h.executar(cmd.unir_vigas(e, v.id, pav.vigas[-1].id))
    assert [caixa(so.solidos_do_elemento(e, x.id)[0]) for x in pav.consolos] == antes


def test_apagar():
    p, e, pav, h, c = com_consolo()
    with pytest.raises(ComandoRecusado):
        cmd.apagar(e, [c.familia_id])
    with pytest.raises(ComandoRecusado):
        cmd.apagar(e, [e.pilares[0].id])
    pav.vigas[0].apoios = []
    h.executar(cmd.apagar(e, [e.pilares[0].id], propagar=True))
    assert not pav.consolos and len(e.familias_consolo) == 1
    h.desfazer()
    assert len(pav.consolos) == 1
    h.executar(cmd.apagar(e, [c.id]))
    h.executar(cmd.apagar(e, [e.familias_consolo[0].id]))
    assert not pav.consolos and not e.familias_consolo


def test_familia_muda_todos_e_a_cena_acompanha():
    _p, e, pav, h, c = com_consolo()
    cena = Cena3D()
    cena.carregar(e)
    dif = cmd.alterar(e, c.familia_id, comprimento=0.50)
    assert {x.id for x in dif.alterados} == {c.familia_id, c.id}
    h.executar(dif)
    cena.aplicar(dif)
    assert caixa(cena.por_elemento[c.id][0])[3] == 0.7
    dif = cmd.mover(e, [e.pilares[0].id], 0.0, 0.5)
    h.executar(dif)
    cena.aplicar(dif)
    assert caixa(cena.por_elemento[c.id][0])[1] == 0.3


def test_arquivo_ida_e_volta():
    p, e, pav, _h, c = com_consolo()
    lido = arq.de_dicionario(arq.para_dicionario(p))
    e2 = lido.edificios[0]
    assert e2.familias_consolo == e.familias_consolo and e2.pavimentos[1].consolos == pav.consolos


def test_religar_copia_do_edificio():
    _p, e, pav, _h, _c = com_consolo()
    novo = copy.deepcopy(e)
    el.religar_elementos(novo, {x.id: x.id for x in e.pavimentos})
    c = novo.pavimentos[1].consolos[0]
    assert c.familia_id == novo.familias_consolo[0].id and c.hospedeiro_id == novo.pilares[0].id
    assert c.id != pav.consolos[0].id


def test_validacao():
    p, e, pav, _h, c = com_consolo()
    c.familia_id = "nada"
    assert any("família do consolo não existe" in m for m in erros(p))
    c.familia_id = e.familias_consolo[0].id
    e.familias_consolo[0].b = 0.0
    assert any("largura" in m for m in erros(p))
    e.familias_consolo[0].b = 0.40
    c.hospedeiro_id = "x"
    assert any("não existe nesta planta" in m for m in erros(p))
    c.hospedeiro_id = e.pilares[0].id
    c.afastamento = 0.3
    assert any("não encosta" in m for m in erros(p))
    c.afastamento = 0.1
    assert any("passa da face" in x.mensagem for x in validar(p))


def test_sem_consolo_as_assinaturas_nao_mudam(monkeypatch):
    """O processamento gravado antes do consolo continua valendo: os campos vazios ficam fora do que se assina."""
    p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    vistos = []
    resumo = pr._resumo
    monkeypatch.setattr(pr, "_resumo", lambda d: vistos.append(repr(d)) or resumo(d))
    pr.assinaturas(e)
    pr.assinaturas_da_analise(e)
    pr.assinatura_do_detalhamento(e)
    assert vistos and not any("consolo" in t for t in vistos)


def test_consolo_muda_o_detalhamento_e_nao_a_analise():
    p, e, pav, h, c = com_consolo()
    analise, detalhe, revisao = pr.assinaturas_da_analise(e), pr.assinatura_do_detalhamento(e), calcular_hash(p, e)
    h.executar(cmd.alterar(e, c.familia_id, h_ponta=0.25))
    assert pr.assinaturas_da_analise(e) == analise
    assert pr.assinatura_do_detalhamento(e) != detalhe and calcular_hash(p, e) != revisao


def _pilares_da_planta(e, pav):
    from estructo.desenho.quantitativos_planta import quantitativos_por_elemento
    linhas = [q for q in quantitativos_por_elemento(e) if q.elemento_id in {c.id for c in pav.consolos}]
    return sum(q.concreto for q in linhas), sum(q.forma for q in linhas)


@pytest.mark.parametrize("b,rebaixo", ((0.20, 0.61), (0.20, 0.10), (0.40, 0.10)))
def test_quantitativo_nao_depende_da_viga_que_cobre_o_consolo(b, rebaixo):
    """0,048 m³; fôrma: duas laterais 2 · 0,12 + ponta 0,40 · 0,20 + fundo 0,40 · √(0,40² + 0,20²) = 0,4989 m²."""
    _p, e, pav, _h, c = com_consolo(b=b)
    c.rebaixo = rebaixo
    assert _pilares_da_planta(e, pav) == (pytest.approx(0.048), pytest.approx(0.4989, abs=1e-4))


def test_hash_sem_consolo_nao_muda():
    from estructo.modelo import revisoes as rv
    p, e = portico()
    limpo = rv._sem_revisao(rv.conteudo(p, e))["edificio"]
    assert all("consolos" not in x for x in limpo["pavimentos"]) and "familias_consolo" not in limpo


def test_consolo_acompanha_a_excecao_da_repeticao():
    """Viga 40 cm mais larga só na 2ª repetição: a face passa de y = 0,10 para 0,30."""
    from estructo.modelo import pavimento_tipo as pt
    _p, e, pav, _h, c = com_consolo(repeticoes=2)
    v = pav.vigas[0]
    c.hospedeiro_id, c.posicao, c.lado, c.rebaixo = v.id, 4.0, "Esquerda", 0.10
    i, j = (x.indice for x in e.instancias_de(pav.id))
    v.excecoes = {pt.chave(pav.id, j): {"b": 0.60}}
    assert [round(s.caixa[1], 4) for s in so.solidos_do_elemento(e, c.id)] == [0.10, 0.30]


def test_aviso_de_altura_com_nivel_auxiliar_e_base_do_pilar():
    from estructo.modelo import NivelAuxiliar
    p, e, pav, _h, c = com_consolo()
    pav.niveis_auxiliares = [NivelAuxiliar(1, 1.0)]
    v = pav.vigas[0]
    v.nivel_auxiliar = 1
    c.hospedeiro_id, c.posicao, c.lado, c.rebaixo = v.id, 4.0, "Esquerda", 1.10
    assert not [x for x in validar(p) if "sai da altura" in x.mensagem]
    c.rebaixo = 0.10
    assert [x for x in validar(p) if "sai da altura" in x.mensagem]


@pytest.mark.parametrize("x", (-0.19, -0.195, -0.20, -0.205))
def test_clique_na_face_de_dentro_do_l_nao_vai_para_outra(x):
    """L de 80 × 60 com abas de 20: a face de dentro fica em x = −0,20, atrás do centro da seção; a de fora, em x = −0,40."""
    _p, e = portico(pontos=((0.0, 5.0), (8.0, 5.0)), xs=(0.0, 8.0))
    pav, q = e.pavimentos[1], e.pilares[0]
    q.forma = "Em L"
    for lc in q.lances:
        lc.b, lc.h, lc.abas = 0.80, 0.60, [(0.80, 0.20), (0.60, 0.20)]
    secao = cs.secao_do_pilar(e, q, pav.id)
    assert any(abs(px + 0.20) < 1e-6 for px, _y in secao)
    assert cs.no_ponto(e, pav, (x, 0.12)) is None
    assert math.cos(cs.no_ponto(e, pav, (-0.41, 0.12))["direcao"]) == pytest.approx(-1.0)


@pytest.mark.parametrize("comando,destino", (
    (lambda e, i: cmd.espelhar(e, i, (2.0, 0.0), (2.0, 1.0)), {(4.2, -0.2), (3.8, -0.2)}),
    (lambda e, i: cmd.girar(e, i, (2.0, 0.0), math.pi, apagar_originais=False), {(4.2, 0.2), (3.8, 0.2)})))
def test_cota_copiada_com_o_pilar_mede_o_vertice_certo(comando, destino):
    """P1 40 × 40 em (0; 0), cota na base (y = −0,20): refletida em x = 2 fica em y = −0,20; girada de 180°, em +0,20."""
    from estructo.desenho.cotas import mapa_de_ancoras
    from estructo.modelo import DesenhoPlanta
    _p, e, pav, h, _c = com_consolo()
    p1 = e.pilares[0]
    mapa = {k: q for k, q in mapa_de_ancoras(e, pav).items() if k.startswith(p1.id + "|")}
    chave = lambda q: min(mapa, key=lambda k: math.dist(mapa[k], q))      # noqa: E731
    pontos = [(-0.2, -0.2), (0.2, -0.2)]
    cota = DesenhoPlanta("Cota linear", "CT1", pontos=[*pontos, (0.0, -0.7)], ancoras=[chave(q) for q in pontos])
    h.executar(cmd.criar(e, cota, pav.id))
    h.executar(comando(e, [p1.id, cota.id]))
    nova = pav.desenhos[-1]
    depois = mapa_de_ancoras(e, pav)
    assert nova.id != cota.id and {tuple(round(v, 6) for v in depois[k]) for k in nova.ancoras if k} == destino
    assert len(pav.consolos) == 2


@pytest.mark.parametrize("comando", (
    lambda e, i: cmd.espelhar(e, i, (0.0, -0.5), (8.0, -0.5)),
    lambda e, i: cmd.girar(e, i, (4.0, -0.5), math.pi, apagar_originais=False)))
def test_laje_copiada_com_o_pilar_vai_para_o_painel_vazio(comando):
    """Painéis de 8 × 4 dos dois lados da V1 (y = 0): a cópia da laje de cima fica presa às vigas do de baixo."""
    _p, e, pav, h, _c = com_consolo()
    for nome, a, b in (("V2", (0, 4), (8, 4)), ("V3", (0, 0), (0, 4)), ("V4", (8, 0), (8, 4)), ("V5", (0, -4), (8, -4)),
                       ("V6", (0, -4), (0, 0)), ("V7", (8, -4), (8, 0))):
        pav.vigas.append(el.Viga(nome, pontos=[a, b], b=0.20, h=0.60))
    pav.lajes.append(el.Laje("L1", contorno=[(0.1, 0.1), (7.9, 0.1), (7.9, 3.9), (0.1, 3.9)], espessura=0.12,
                             vigas_contorno=[v.id for v in pav.vigas[:4]]))
    h.executar(comando(e, [e.pilares[0].id, pav.lajes[0].id]))
    nomes = {v.id: v.nome for v in pav.vigas}
    assert sorted(nomes[i] for i in pav.lajes[-1].vigas_contorno) == ["V1", "V5", "V6", "V7"]
    assert len(pav.lajes) == len(pav.consolos) == 2
