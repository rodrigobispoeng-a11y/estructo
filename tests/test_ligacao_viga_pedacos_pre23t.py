"""PRE.23t (28/12/2026, D-4211): a ligação da viga que passa por um vazio entre os pedaços da laje de painéis. Oráculos: contas à mão nas docstrings."""
import copy
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from shapely.geometry import LineString, Polygon
from test_diafragma_pre23i import galpao

from estructo.aplicacoes import diafragma_desenho as dgd
from estructo.desenho import documento as dd
from estructo.geometria.solidos import solidos_do_pilar
from estructo.lajes import diafragma_armadura as da
from estructo.lajes import diafragma_pre as dg
from estructo.lajes import diafragma_viga as dv
from estructo.modelo import alveolares as al
from estructo.modelo.comandos import Historico

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools" / "bench"))
from capturar_pre23j import montar  # noqa: E402

FYD = 500.0 / 1.15                                           # MPa


def _galpao_partido(vao=1, capa=0.05):
    projeto, e, pav = galpao()
    for v in pav.vigas:
        v.capa_h = capa
    del pav.lajes[vao]
    return projeto, e, pav


def _armar(projeto, e, ocupadas=None):
    lista = dg.verificar(projeto, e)
    return lista, da.do_edificio(projeto, e, lista, ocupadas)


@pytest.fixture(scope="module")
def dois_pisos():
    """23,55 × 9 m, pilares de 50 (a primeira linha, paredes de 80), sem a laje do meio nos dois pisos."""
    projeto, e = montar(parede=0.80)
    for pav in e.pavimentos[1:]:
        del pav.lajes[1]
    return (projeto, e, *_armar(projeto, e))


def test_forca_e_barras_da_cobertura():
    """N é o binário das duas vigas do `test_vao_do_meio_sem_laje`: F/2 · 4,80/15,20/2 · 10/8, vezes 1,4. As = N/43,478 cm²; bastam 2 ø10.
    No pedaço: traspasse do ø10 (C30: lb = 333,5 mm, vezes 2, de 5 em 5 cm) 0,70 m, mais a distância de través. As duas da borda ficam a 44 e 49 cm da
    borda, 24 e 29 cm do eixo; da face da capa do outro lado, a −20, são 49 cm: 1,19, que arredonda para 1,20 m. De 9,80 − 1,20 a 20,20 + 1,20 são 12,80 m:
    11,50 + 2,00 com 0,70 de emenda. Os pilares acabam no fundo da capa: as barras passam por cima, sem bainha."""
    projeto, e, _pav = _galpao_partido()
    lista, (arm,) = _armar(projeto, e)
    n = max(d.viga_kn for d in lista)
    forca = next(d for d in dg.verificar(*galpao()[:2]) if d.graus == 90).forca
    assert n == pytest.approx(1.4 * forca / 2 * 4.80 / 15.20 / 2 * 10 / 8, rel=0.01)
    assert [x.nome for x in arm.vigas] == ["V1", "V2"] or [x.nome for x in arm.vigas] == ["V2", "V1"]
    for x in arm.vigas:
        assert not x.motivo and x.n_kn == pytest.approx(n, rel=1e-3) and x.v_kn == pytest.approx(0.0, abs=1e-6)
        assert x.necessaria == pytest.approx(x.n_kn / (FYD / 10.0)) and (x.n, x.phi) == (2, 10.0)
        assert x.nos_pedacos == pytest.approx((1.20, 1.20)) and x.traspasse == pytest.approx(0.70)
        assert (x.a[0], x.b[0]) == pytest.approx((8.60, 21.40))
        assert x.pecas == ((0.0, 11.5), (10.8, 2.0)) and not x.bainhas and x.bainha == 0.0
        assert x.largura == pytest.approx(0.40)
    assert not any("vigas que ligam" in a for a in arm.avisos)


def test_bainhas_no_piso_que_segue(dois_pisos):
    """P2 e P3 de 50 × 50 seguem acima do Piso 1. A viga de 60 é centrada neles: barras a 10 cm das faces do pilar, a 15 e 45 da face da viga. Bainhas no meio da
    capa: 4,50 − 0,025."""
    _p, e, _l, (piso, cob) = dois_pisos
    assert len(piso.vigas) == 2 and all(x.bainhas for x in piso.vigas) and not any(x.bainhas for x in cob.vigas)
    v1 = next(x for x in piso.vigas if x.nome == "V1")
    assert v1.pilares == ("P2", "P3") and v1.posicoes == pytest.approx((0.15, 0.45))
    assert all(b.cota == pytest.approx(4.475) and b.cabe and b.eixo == "u" for b in v1.bainhas)
    assert sorted(b.posicao for b in v1.bainhas) == pytest.approx([0.10, 0.10, 0.40, 0.40])
    por_id = {q.id: q for q in e.pilares}
    todas = da.bainhas([piso])
    for ident, bainhas in todas.items():                     # com as da ligação do pilar: 2,5 cm de concreto entre duas do mesmo eixo, e nenhuma cruza outra
        assert len({b.eixo for b in bainhas}) == 1
        ps = sorted(b.posicao for b in bainhas)
        assert all(q - p >= 0.038 + 0.025 - 1e-3 for p, q in zip(ps, ps[1:]))
        assert por_id[ident].nome in {x.nome for x in piso.ligacoes}
    assert sum(len(v) for v in todas.values()) == sum(x.n for x in piso.ligacoes) + 8


def test_barras_dentro_do_concreto_do_local(dois_pisos):
    _p, e, _l, armaduras = dois_pisos
    for arm in armaduras:
        pav = next(p for p in e.pavimentos if p.id == arm.pavimento_id)
        tudo = dg.Piso(e, pav, 1).tudo
        for x in arm.vigas:
            v = next(v for v in pav.vigas if v.id == x.viga_id)
            faixa = LineString(v.pontos).buffer(0.30, cap_style=2)
            pilares = [Polygon(p.contorno) for q in e.pilares for p in solidos_do_pilar(e, q)[:1]]
            for q in x.posicoes:
                y = v.pontos[0][1] - 0.30 + q
                barra = LineString([(x.a[0], y), (x.b[0], y)]).buffer(0.005 + da.COBRIMENTO - 1e-3)
                assert faixa.contains(barra.difference(tudo)) and any(barra.intersects(p) for p in pilares)


def test_viga_que_acaba_num_pilar_longe_da_laje():
    """Sem a última laje, a V1 leva a força da laje ao P4: as barras entram na laje e acabam a 3 cm da face de fora do P4, em 23,55 + 0,25 − 0,03 = 23,77.
    Na cobertura ele termina no piso e não há onde pôr a bainha."""
    projeto, e = montar(parede=0.80)
    for pav in e.pavimentos[1:]:
        del pav.lajes[2]
    _l, (piso, cob) = _armar(projeto, e)
    for x in piso.vigas:
        assert not x.motivo and x.nos_pedacos[1] == 0.0 and x.b[0] == pytest.approx(23.77)
        assert x.pilares in (("P3", "P4"), ("P7", "P8"))
    assert {x.motivo for x in cob.vigas} == {dv.NO_FIM.format("P4"), dv.NO_FIM.format("P8")}
    assert sum("ligação delas não detalhada" in a for a in cob.avisos) == 2


def test_viga_sem_concreto_no_local():
    projeto, e, _pav = _galpao_partido(capa=0.0)
    _l, (arm,) = _armar(projeto, e)
    assert all("tem de ter os 5 cm da capa da laje" in x.motivo and not x.n for x in arm.vigas) and len(arm.vigas) == 2
    assert sum("(V1, V2)" in a or "(V2, V1)" in a for a in arm.avisos) == 1


def test_desvia_das_bainhas_da_capa_da_viga(dois_pisos):
    """Com uma bainha da armadura da viga a 10 cm do canto do P2, onde iria uma das barras, elas saem de lá: 6,3 cm ou mais entre eixos."""
    projeto, e, lista, _a = dois_pisos
    p2 = next(q for q in e.pilares if q.nome == "P2").id
    da_viga = da.BainhaDaCapa(p2, 4.475, "u", 0.10, 0.038, 16.0, "V1", 0.10, 1.0, 4.5)
    piso = da.do_edificio(projeto, e, lista, {p2: [da_viga]})[0]
    v1 = next(x for x in piso.vigas if x.nome == "V1")
    assert v1.n == 2 and all(abs(b.posicao - 0.10) >= 0.063 - 1e-6 for b in v1.bainhas if b.pilar_id == p2)


def test_no_pedaco_a_borda_e_a_capa():
    """Sem barra da borda perto, C30 com capa de 5 cm: 0,15 · 1,448 · 50 = 10,86 kN/m. Para 43,40 kN, 4,00 m; para 2 kN manda lb = 33,4 cm, que vai a 35.
    Com 2 ø8 (1,01 cm², 43,7 kN) a 45 e 50 cm do eixo, até 80 da face da faixa: 40 kN passam em 0,70 + 0,80 = 1,50 m; de 70 kN, os 26,3 kN que passam da força
    delas vão à capa em 2,42 m, que sobe a 2,45; e 200 kN não se apoiam nelas por 1,50 m, mas por 14,40."""
    piso, linha = SimpleNamespace(fck=30.0), dv._Linha((0.0, 0.0), (1.0, 0.0), 10.0, ())
    borda = SimpleNamespace(a=(0.0, 0.45), b=(10.3, 0.45), dentro=(0.0, 1.0), n=2, phi=8.0, adotada=1.0053)

    def entra(n, bordas=()):
        return dv._no_pedaco(10.0, -1.0, piso, 0.05, bordas, (-0.3, 0.3), 10.0, n, linha, False)
    assert entra(43.40) == pytest.approx(4.00) and entra(2.0) == pytest.approx(0.35)
    assert entra(40.0, (borda,)) == pytest.approx(1.50) and entra(70.0, (borda,)) == pytest.approx(2.45)
    longe = SimpleNamespace(**{**vars(borda), "b": (8.0, 0.45)})           # a fila só começa a 2 m da face: 3,50 m; a 5 m, vale a capa
    assert entra(40.0, (longe,)) == pytest.approx(3.50) and entra(40.0, (SimpleNamespace(**{**vars(borda), "b": (5.0, 0.45)}),)) == pytest.approx(3.70)
    curta = SimpleNamespace(**{**vars(borda), "a": (8.90, 0.45)})           # a fila acaba a 1,10 da face, antes de 1,50: vale a capa
    assert entra(40.0, (curta,)) == pytest.approx(3.70)
    assert entra(200.0, (borda,)) == pytest.approx((200.0 - 43.71) / 10.86, abs=0.06)


def _com_forca(lista, nome_id, forcas):
    """A lista de verificações com `forcas` = {barra: (Fx, Fy)} no lugar das do pórtico, no Piso 1 e só numa viga."""
    d = next(d for d in lista if d.pavimento.startswith("Piso 1") and d.por_viga)
    return [dg.replace(d, por_viga=tuple((nome_id, barra, (f,)) for barra, f in forcas.items()))]


def test_emendas_fora_dos_pilares():
    """20 m com pilar de 11,00 a 11,50: a primeira barra, de 12, emendaria de 11,30 a 12,00, dentro dele com o cobrimento; recua até acabar antes de 10,97."""
    pecas = dv._dividir(0.0, 20.0, 0.70, [(11.0, 11.5)])
    assert pecas[0][0] == 0.0 and 10.90 <= pecas[0][1] <= 10.97
    assert pecas[1][0] == pytest.approx(pecas[0][1] - 0.70) and sum(pecas[-1]) == pytest.approx(20.0, abs=0.011)
    assert all(c <= 12.0 for _s, c in pecas) and dv._dividir(0.0, 9.0, 0.7, []) == ((0.0, 9.0),)


def test_forca_soma_vento_e_desaprumo():
    """Os casos somados de um grupo entram juntos na força da viga: 10 + 4 = 14 kN ao longo de x, com γ = 1,4, e não o maior deles."""
    barra = ((10.0, 0.0), (20.0, 0.0))
    projeto, e, _pav = _galpao_partido()
    piso = dg.Piso(e, e.pavimentos[1], 1).so(1)
    s = sum(piso.girado(0.0)[0].bounds[0::2]) / 2
    lances = SimpleNamespace(nomes={}, sem_laje=lambda r, *_a: [("V", barra, r, 0.0, True)])
    original = dg.nos_do_piso
    dg.nos_do_piso = lambda _l, r, *_a: [dg.NoPiso("", s, 10.0, 0.0, r, viga="V"), dg.NoPiso("P", s, 10.0, 0.0, -r)]
    try:
        d = dg._da_direcao(piso, piso.trechos({}), lances, {"a": 10.0, "b": 4.0}, [(0.0, ("a", "b"))], 1.4, 1.0, None, dg.Diafragma("Piso", 1, "0°"),
                           dg.Pedaco(1, frozenset(), frozenset()))
    finally:
        dg.nos_do_piso = original
    assert not d.motivo and d.viga_kn == pytest.approx(19.6)
    (viga, onde, ((fx, fy),)), = d.por_viga
    assert (viga, onde) == ("V", barra) and (fx, fy) == pytest.approx((19.6, 0.0))


def test_cortante_e_compressao(dois_pisos):
    """N = 30 e V = 12 kN: 30/43,478 + 12/(0,6 · 43,478) = 0,69 + 0,46 = 1,15 cm². A capa de 60 × 5 leva 0,85 · 30/1,4 · 30 = 546,4 kN de compressão."""
    projeto, e, lista, _a = dois_pisos
    v1 = next(v for v in e.pavimentos[1].vigas if v.nome == "V1").id
    barra = ((7.85, 9.0), (15.7, 9.0))

    def ligacao(*f):
        (x,), = [a.vigas for a in da.do_edificio(projeto, e, _com_forca(lista, v1, {barra: f}), None)]
        return x
    x = ligacao(30.0, 12.0)
    assert not x.motivo and x.necessaria == pytest.approx(1.15, abs=0.001) and (x.n, x.phi) == (2, 10.0)
    assert "compressão" in ligacao(550.0, 0.0).motivo and "compressão" not in ligacao(540.0, 0.0).motivo


def _por_vao(e):
    """V1 e V2 em três vigas cada, de pilar a pilar."""
    for pav in e.pavimentos[1:]:
        novas = []
        for v in pav.vigas:
            if v.nome not in ("V1", "V2"):
                novas.append(v)
                continue
            for i, (a, b) in enumerate(((0, 7.85), (7.85, 15.7), (15.7, 23.55))):
                w = copy.deepcopy(v)
                w.id, w.nome, w.pontos = f"{v.id}{i}", f"{v.nome}{'abc'[i]}", [(a, v.pontos[0][1]), (b, v.pontos[0][1])]
                novas.append(w)
        pav.vigas = novas


@pytest.mark.parametrize("sem, nomes, pilares", [((1,), "V1b", ("P2", "P3")), ((2, 1), "V1b, V1c", ("P2", "P3", "P4"))])
def test_vigas_por_vao_como_a_continua(sem, nomes, pilares):
    """Lançada por vão ou inteira, a viga é a mesma: as mesmas barras, que entram no pedaço além do pilar e, sem as duas últimas lajes, passam pelo P3 solto."""
    achadas = []
    for por_vao in (False, True):
        projeto, e = montar(parede=0.80)
        for pav in e.pavimentos[1:]:
            for k in sem:
                del pav.lajes[k]
        if por_vao:
            _por_vao(e)
        x = next(x for x in _armar(projeto, e)[1][0].vigas if x.nome.startswith("V1"))
        assert not x.motivo and x.nome == (nomes if por_vao else "V1") and x.pilares == pilares and x.nos_pedacos[0] > 1.0
        achadas.append(x)
    um, outro = achadas
    assert (um.a, um.b) == (outro.a, outro.b) and um.n_kn == pytest.approx(outro.n_kn, rel=0.01) and um.pecas == outro.pecas


def test_vale_o_vao_mais_carregado_ate_o_pilar_do_fim():
    """Do pedaço ao P4 com o P3 solto no meio: 30 kN no primeiro vão e 50 no segundo. As barras são as mesmas: valem os 50."""
    projeto, e = montar(parede=0.80)
    for pav in e.pavimentos[1:]:
        del pav.lajes[2], pav.lajes[1]
    v1 = next(v for v in e.pavimentos[1].vigas if v.nome == "V1").id
    lista = _com_forca(dg.verificar(projeto, e), v1, {((7.85, 9.0), (15.7, 9.0)): (30.0, 0.0), ((15.7, 9.0), (23.55, 9.0)): (-50.0, 0.0)})
    (arm,) = da.do_edificio(projeto, e, lista, None)
    assert [(x.nome, x.n_kn) for x in arm.vigas] == [("V1", pytest.approx(50.0))] and arm.vigas[0].necessaria == pytest.approx(1.15)


def test_forca_de_todos_os_vaos_sem_laje():
    """P4 e P8 com 2,50 m em x seguram o pórtico: o segundo vão, que não toca a laje, leva mais força que o primeiro, e as duas entram em `por_viga`."""
    projeto, e = montar(parede=0.50)
    for pav in e.pavimentos[1:]:
        del pav.lajes[2], pav.lajes[1]
    for q in e.pilares:
        if q.nome in ("P4", "P8"):
            for z in q.lances:
                z.b = 2.50
    lista, (piso, _cob) = _armar(projeto, e)
    v1 = next(x for x in piso.vigas if x.nome == "V1")
    por_vao = {b[0][0]: max(abs(f[0]) for f in fs) for d in lista if d.pavimento == "Piso 1" for i, b, fs in d.por_viga if i == v1.viga_id and d.graus == 0}
    assert set(por_vao) == {7.85, 15.7} and por_vao[15.7] > 1.2 * por_vao[7.85] and v1.n_kn == pytest.approx(por_vao[15.7], rel=1e-3)


def test_viga_ao_longo_de_y_e_lancada_ao_contrario():
    """O mesmo piso com x e y trocados, e com a viga lançada da outra ponta: as mesmas barras."""
    def nova(muda):
        projeto, e = montar(parede=0.80)
        for pav in e.pavimentos[1:]:
            del pav.lajes[1]
        muda(e)
        return next(x for x in _armar(projeto, e)[1][0].vigas if x.nome == "V1")

    def trocar(e):
        for q in e.pilares:
            q.x, q.y = q.y, q.x
            for z in q.lances:
                z.b, z.h = z.h, z.b
        for pav in e.pavimentos[1:]:
            for v in pav.vigas:
                v.pontos = [(y, x) for x, y in v.pontos]
            for laje in pav.lajes:
                laje.contorno = [(y, x) for x, y in laje.contorno]
                laje.nervura.angulo = 90.0 - laje.nervura.angulo

    def virar(e):
        for pav in e.pavimentos[1:]:
            for v in pav.vigas:
                v.pontos = v.pontos[::-1]
    reta, em_y, virada = nova(lambda e: None), nova(trocar), nova(virar)
    pontas = sorted((reta.a, reta.b))
    for x in ((em_y.a[::-1], em_y.b[::-1]), (virada.a, virada.b)):
        assert [c for p in sorted(x) for c in p] == pytest.approx([c for p in pontas for c in p])
    assert all((x.n, x.phi) == (2, 10.0) and {b.eixo for b in x.bainhas} == {eixo} for x, eixo in ((reta, "u"), (em_y, "v"), (virada, "u")))


def test_pilar_fora_da_linha_lancada_mas_na_largura():
    """V1 lançada pela face de cima, em 9,30, com o P3 até 9,20: a linha não o toca, a viga (de 8,70 a 9,30) sim, e ele leva as bainhas."""
    projeto, e = montar(parede=0.80)
    for pav in e.pavimentos[1:]:
        del pav.lajes[2], pav.lajes[1]
        v1 = next(v for v in pav.vigas if v.nome == "V1")
        v1.pontos, v1.alinhamento = [(x, 9.30) for x, _y in v1.pontos], "Face superior"
    next(q for q in e.pilares if q.nome == "P3").y = 8.95
    x = next(x for x in _armar(projeto, e)[1][0].vigas if x.nome == "V1")
    assert not x.motivo and x.pilares == ("P2", "P3", "P4") and x.n * 3 == len(x.bainhas)


@pytest.mark.parametrize("y, exc", [(9.35, -0.35), (9.50, -0.50)])
def test_viga_lancada_fora_da_propria_largura(y, exc):
    """V1 no mesmo lugar, com a linha lançada fora dela e da laje: as barras são as da V2, a igual do outro lado, lançada no eixo."""
    projeto, e = montar(parede=0.80)
    for pav in e.pavimentos[1:]:
        del pav.lajes[1]
        v1 = next(v for v in pav.vigas if v.nome == "V1")
        v1.pontos, v1.excentricidade = [(x, y) for x, _y in v1.pontos], exc
    por_nome = {x.nome: x for x in _armar(projeto, e)[1][0].vigas}
    v1, v2 = por_nome["V1"], por_nome["V2"]
    assert not v1.motivo and (*v1.a, *v1.b) == pytest.approx((v2.a[0], 9.0, v2.b[0], 9.0)) and v1.pilares == ("P2", "P3")
    assert v1.posicoes == pytest.approx(v2.posicoes) and v1.nos_pedacos == pytest.approx(v2.nos_pedacos)


def test_pilar_largo_encostado_na_laje_nao_e_solto():
    """P2 de 2,50 m em x, de 6,60 a 9,10, com a L1 até a face dele e nenhuma viga desse lado: as barras atravessam o P2 e entram na L1."""
    projeto, e = montar(parede=0.80)
    _por_vao(e)
    for pav in e.pavimentos[1:]:
        del pav.lajes[1]
        pav.vigas = [v for v in pav.vigas if v.nome not in ("V1a", "V4", "V5")]
        pav.lajes[0].contorno = [(0, 0), (6.6, 0), (6.6, 9), (0, 9)]
    for z in next(q for q in e.pilares if q.nome == "P2").lances:
        z.b = 2.50
    x = next(x for x in _armar(projeto, e)[1][0].vigas if x.nome == "V1b")
    assert not x.motivo and x.nos_pedacos[0] > 1.0 and x.a[0] == pytest.approx(6.60 - x.nos_pedacos[0]) and x.pilares == ("P2", "P3")


@pytest.mark.parametrize("por_vao, faixa", [(False, (8.60, 14.90)), (True, (8.60, 14.90)), (False, (10.0, 13.5))])
def test_faixa_de_laje_no_meio_do_vazio(por_vao, faixa):
    """A L2 só numa faixa, sem viga transversal nem barra de borda: a barra do pórtico vai do P2 ao P3 e cruza os dois vazios, cada um com a sua ligação e a mesma
    força. Na faixa só a capa leva a força, 10,86 kN/m: 43,5 kN do Piso 1 pedem 4,01 m, que sobem a 4,05 e não cabem nos 3,50 m; 16,1 kN da cobertura, 1,48 e 1,50."""
    projeto, e = montar(parede=0.80)
    if por_vao:
        _por_vao(e)
    x0, x1 = faixa
    for pav in e.pavimentos[1:]:
        pav.vigas = [v for v in pav.vigas if v.nome not in ("V4", "V5")]
        pav.lajes[1].contorno = [(x0, 0.0), (x1, 0.0), (x1, 9.0), (x0, 9.0)]
    for arm, n, entra in zip(_armar(projeto, e)[1], (43.5, 16.1), (4.05, 1.50)):
        for nome in ("V1", "V2"):
            dela = [x for x in arm.vigas if x.nome.startswith(nome)]
            assert len(dela) == 2 and all(x.n_kn == pytest.approx(n, abs=0.05) for x in dela)
            if entra > x1 - x0:
                assert all("a laje do pedaço é curta" in x.motivo for x in dela)
                continue
            um, outro = sorted(dela, key=lambda x: x.a[0])
            assert not um.motivo and not outro.motivo and (um.b[0], outro.a[0]) == pytest.approx((x0 + entra, x1 - entra))


def test_tres_pedacos_com_o_do_meio_curto(monkeypatch):
    """O pedaço do meio, do P3 em 15,70 ao P4 em 18,60. A borda dele é de ø12,5, de 0,29 a 0,64 m do eixo: 0,85 de traspasse (2 · 41,7 cm, de 5 em 5) mais 0,30 + 0,64
    são 1,79, que sobe a 1,80 dos dois lados. Contam as barras desse pedaço, e não as mais finas dos vizinhos."""
    import capturar_pre23j
    monkeypatch.setattr(capturar_pre23j, "XS", (0.0, 7.85, 15.70, 18.60, 26.45, 34.30))
    projeto, e = montar(parede=0.80)
    for pav in e.pavimentos[1:]:
        del pav.lajes[3], pav.lajes[1]
    piso = _armar(projeto, e)[1][0]
    meio = next(b for b in piso.bordas if b.a[1] == b.b[1] > 5.0 and 15.0 < min(b.a[0], b.b[0]) < 16.0)
    assert (meio.n, meio.phi, meio.a[1]) == (8, 12.5, pytest.approx(8.71))
    um, outro = sorted((x for x in piso.vigas if x.nome == "V1"), key=lambda x: x.a[0])
    assert um.nos_pedacos[1] == pytest.approx(1.80) and outro.nos_pedacos[0] == pytest.approx(1.80)
    assert (um.b[0], outro.a[0]) == pytest.approx((15.95 + 1.80, 18.35 - 1.80))


def test_viga_entre_dois_pilares_soltos_avisa():
    """Só a primeira laje, e o P8 com 2,50 m em y: a V6, do P4 ao P8, leva força e não chega à laje. Sai com o nome e a força."""
    projeto, e = montar(parede=0.80)
    for pav in e.pavimentos[1:]:
        del pav.lajes[2], pav.lajes[1]
    for z in next(q for q in e.pilares if q.nome == "P8").lances:
        z.h = 2.50
    piso = _armar(projeto, e)[1][0]
    v6 = next(x for x in piso.vigas if x.nome == "V6")
    assert v6.n_kn > 30.0 and "os dois longe da laje" in v6.motivo and any("(V6)" in a for a in piso.avisos)


def test_avisa_a_bainha_que_cruza_outra(dois_pisos):
    projeto, e, lista, (livre, _cob) = dois_pisos
    p2 = next(q for q in e.pilares if q.nome == "P2").id
    outra = da.BainhaDaCapa(p2, 4.475, "v", 0.25, 0.038, 16.0, "V5", 0.25, 1.0, 4.5)
    piso = da.do_edificio(projeto, e, lista, {p2: [outra]})[0]
    assert [x.cruza for x in piso.vigas if x.cruza] == [("P2",)] and not any(x.cruza for x in livre.vigas)
    assert any(a.startswith("P2: a bainha da ligação da viga com a laje cruza") for a in piso.avisos)


def test_na_cinta_e_na_prancha():
    """Laje alveolar sem capa: as barras vão no meio dos 20 cm, na alma de 20 cm do concreto sobre a viga, e a planta traz o quadro e o corte."""
    projeto, e = montar(v0=35.0, parede=0.80)
    secao = al.secao_por_medidas("LA20", 1.20, 0.20, 6, 0.15, 0.15)
    for pav in e.pavimentos[1:]:
        Historico(projeto).executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao, 0.0, 0.0, al.CriteriosPaineis(ate=al.ENTRADA, apoio=0.18)))
        del pav.lajes[1]
    lista, (piso, _cob) = _armar(projeto, e)
    assert piso.cinta and all(not x.motivo and x.largura == pytest.approx(0.20) for x in piso.vigas)
    assert all(b.cota == pytest.approx(4.40) for x in piso.vigas for b in x.bainhas)
    doc = dgd.documentos(projeto, e, lista)[0][0]
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "Ligação das vigas com a laje, no vazio" in textos and any(t.startswith("VIGA N") for t in textos)
    assert len(doc.aplicacao["vigas"]) == 2 and dd.DocumentoDesenho is type(doc)


def test_detalhes_em_filas_antes_de_a_planta_diminuir(dois_pisos):
    """As quatro barras das duas vigas do Piso 1 vão de 7,60 − 1,55 = 6,05 a 15,95 + 1,45 = 17,40: 11,35 m. As faces de fora do P2 e do P3 estão em 7,60 e 15,95. Entram
    0,70 de traspasse e a distância de través, da face da faixa do outro lado (0,30) à mais longe das barras da borda: 0,44 + 2 · 0,05 na primeira laje e
    0,29 + 3 · 0,05 na outra. São 1,54 e 1,44, de 5 em 5 cm."""
    projeto, e, lista, _a = dois_pisos
    docs, _avisos = dgd.documentos(projeto, e, lista)
    assert [d.escala for d in docs] == [50, 50]
    ferros = [o.ferro for o in docs[0].objetos if o.ferro is not None]
    assert sum(f.quantidade for f in ferros if math.dist(*f.pontos[:2]) == pytest.approx(11.35)) == 4


def test_piso_inteiro_nao_muda():
    projeto, e = montar()
    _l, armaduras = _armar(projeto, copy.deepcopy(e))
    assert all(a.vigas == () for a in armaduras)
