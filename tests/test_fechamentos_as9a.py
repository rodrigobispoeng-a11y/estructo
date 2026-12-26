"""AS.9a: telhas, steel deck e painéis de fechamento (D-3580 a D-3583).

Oráculos à mão. Galpão de 12 × 15 m, pórticos a cada 5 m, tesouras de 10 % com terças nos nós. Cada água tem L = 6·√(1 + 0,10²) = 6,02993 m. A telha
passa 0,10 m do beiral e das pontas das terças: 6,12993 × 15,20 m por água. Com 0,980 m de largura útil, 15,20/0,98 = 15,51: 16 chapas por água, 15
inteiras e uma de 15,20 − 15 × 0,98 = 0,50 m."""
import copy
import math

import pytest

from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import produtos_fechamento as pr
from tests.test_aberturas_met20h import JANELA, PORTAO
from tests.test_macros_metalicas_met20d import H, _galpao, _por
from tests.test_macros_metalicas_met20e import LATERAL as DA_LATERAL
from tests.test_macros_metalicas_met20e import OITAO as DO_OITAO
from tests.test_macros_metalicas_met20e import _com_tercas

# as contas daqui são com a longarina no eixo dos pilares; por fora deles, `test_encosto_as9e`
LATERAL, OITAO = ({**x, "encosto": cj.NO_EIXO} for x in (DA_LATERAL, DO_OITAO))

L = 6 * math.sqrt(1.01)
PLANTA = [(0.0, 0.0, H), (12.0, 0.0, H), (12.0, 5.0, H), (0.0, 5.0, H)]


def _produto(nome, espessura):
    return dict(linha=pr.PRODUTOS[nome].linha, produto=nome, espessura=espessura)


def _telhado(**v):
    p, e, _t, tercas = _com_tercas()
    return p, e, tercas, _por(e, cj.COBRIR, base=list(tercas.barras.values())[:1], **v)


def _parede(onde=LATERAL, aberturas=(), produto=None, **v):
    p, e, *_ = _com_tercas()
    f = _por(e, cj.FECHAMENTO, **onde)
    for a, mais in aberturas:
        _por(e, cj.ABERTURA, **a, **mais)
    return p, e, f, _por(e, cj.REVESTIR, base=list(f.barras.values())[:1], **(produto or {}), **{"beiral": False, **v})


# --- catálogo -------------------------------------------------------------------------------------------------------
def test_catalogo_fecha_com_as_medidas():
    for p in pr.PRODUTOS.values():
        assert p.fonte and p.comprimento and p.variantes
        for v in p.variantes:
            s = p.secao(v)
            assert s[0][0] == 0.0 and s[-1][0] == pytest.approx(p.util) and all(a[0] < b[0] for a, b in zip(s, s[1:]))
            assert max(c for _x, _b, c in s) == pytest.approx(p.alto(v)) and all(c > b for _x, b, c in s)
        if p.passo:
            assert p.passo * round(p.util / p.passo) == pytest.approx(p.util, rel=0.02)
    # 0,50 mm × 1,200 m × 7850 kg/m³ ÷ 0,980 m
    assert pr.PRODUTOS["Trapezoidal 40/980"].variante("0,50 mm").peso == pytest.approx(4.81, abs=0.005)


# --- cobertura ------------------------------------------------------------------------------------------------------
def test_telhado_de_duas_aguas_chapa_a_chapa():
    _p, e, _t, telha = _telhado()
    p = fc.paginar(e, telha)
    assert len(p.faces) == 2 and len(p.chapas) == 32 and sum(c.inteira for c in p.chapas) == 30
    assert {round(c.comprimento, 4) for c in p.chapas} == {round(L + 0.10, 4)}
    assert min(c.largura for c in p.chapas) == pytest.approx(0.50)
    assert p.area == pytest.approx(2 * 15.2 * (L + 0.10)) and p.massa == pytest.approx(p.area * 4.81)
    a = p.arremates()
    assert (a["Cumeeira"], a["Beiral"], a["Laterais"]) == pytest.approx((15.2, 30.4, 4 * (L + 0.10)))
    assert p.avisos == [] and p.peso == pytest.approx(4.81 * 9.80665e-3)


def test_chapa_fica_sobre_a_terca():
    """Na cumeeira o eixo da terça está em z = 7,10; a chapa fica meia altura da terça (0,10 m) acima, na perpendicular da água."""
    _p, e, _t, telha = _telhado()
    f = fc.paginar(e, telha).faces[0]
    x, y, z = f.no_espaco(2.0, L, 0.0)
    assert (abs(x - 6.0), y, z) == pytest.approx((0.1 * 0.1 / math.sqrt(1.01), 2.0, 7.1 + 0.1 / math.sqrt(1.01)))


def test_emenda_sobre_a_terca_com_recobrimento():
    # terças a cada 1,50 m em planta: 1,50748 m na água. Chapa de até 4 m, do beiral (−0,10): alcança 3,90; a emenda cai em 2 × 1,50748 = 3,01496
    _p, e, _t, telha = _telhado(comprimento=4.0)
    p = fc.paginar(e, telha)
    a = L / 4
    baixo, cima = sorted({(round(min(q[1] for q in c.contorno), 4), round(max(q[1] for q in c.contorno), 4)) for c in p.chapas})
    assert baixo == pytest.approx((-0.10, 2 * a + 0.075), abs=1e-4) and cima == pytest.approx((2 * a - 0.075, L), abs=1e-4)
    assert len(p.chapas) == 64 and p.area == pytest.approx(2 * 15.2 * (L + 0.10))
    assert p.massa == pytest.approx((p.area + 2 * 15.2 * 0.15) * 4.81)


def test_fiadas_sem_apoio_no_alcance_e_com_folga():
    assert fc.fiadas(0.0, 12.0, (), 12.0, 0.15) == [(0.0, 12.0)]
    assert [x for f in fc.fiadas(0.0, 25.0, (6.0, 11.0, 18.0, 22.0), 12.0, 0.2) for x in f] == pytest.approx([0.0, 11.1, 10.9, 22.1, 21.9, 25.0])


def test_arco_segue_a_curva():
    p, e, _t, tercas = _com_tercas(contorno=cj.ARCO, flecha=1.5)
    q = fc.paginar(e, _por(e, cj.COBRIR, base=list(tercas.barras.values()), inferior=0.0, lateral=0.0))
    assert "Cumeeira" not in q.arremates() and len(q.faces) == 2
    # a corda de cada trecho entre terças: o comprimento é o da poligonal do banzo superior
    xs = sorted({(b.inicio[0], b.inicio[2]) for b in e.barras_metalicas if b.funcao == "Terça"})
    corda = sum(math.dist(a, b) for a, b in zip(xs, xs[1:]))
    assert q.area == pytest.approx(15.0 * corda, rel=2e-3)


def test_a_telha_acompanha_a_tesoura_e_sai_com_as_tercas():
    _p, e, tercas, telha = _telhado()
    t = next(c for c in e.conjuntos_metalicos if c.tipo == cj.TESOURA)
    t2 = cj.ConjuntoMetalico(**{**vars(t), "parametros": {**t.parametros, "inclinacao": 0.20}})
    cm.aplicar(e, cj.lancar(e, t2))
    assert fc.paginar(e, telha).faces[0].inclinacao == pytest.approx(0.20)
    tercas = next(c for c in e.conjuntos_metalicos if c.tipo == cj.TERCAS)
    dif = cm.apagar(e, list(tercas.barras.values()))
    assert telha.id in {x.id for x in dif.apagados}


def test_copiar_leva_a_telha_com_a_base_nova():
    _p, e, tercas, telha = _telhado()
    dif = cm.copiar(e, [*(b.id for b in e.barras_metalicas)], 30.0, 0.0)
    nova = next(x.objeto for x in dif.criados if getattr(x.objeto, "tipo", "") == cj.COBRIR)
    assert nova.id != telha.id and not set(nova.base) & set(telha.base)
    cm.aplicar(e, dif)
    assert fc.paginar(e, nova).area == pytest.approx(fc.paginar(e, telha).area)


# --- parede ---------------------------------------------------------------------------------------------------------
def test_parede_lateral_com_portao_e_janela():
    """15 + 2 × 0,10 m por 6 + 0,10 m, menos a janela de 2 × 1 m e o portão de 4 × 4 m."""
    _p, e, _f, telha = _parede(aberturas=((JANELA, {}), (PORTAO, {"ombreiras": cj.INTEIRAS})))
    p = fc.paginar(e, telha)
    assert p.area == pytest.approx(15.2 * 6.1 - 2.0 - 16.0)
    assert sum(c.area for c in p.chapas) == pytest.approx(p.area)
    a = p.arremates()
    assert a["Contorno das aberturas"] == pytest.approx(2 * (2 + 1) + (2 * 4 + 4)) and a["Pé da parede"] == pytest.approx(15.2 - 4.0)
    # nenhuma chapa entra no portão: y de 5,50 a 9,50, z de 0 a 4
    for c in p.chapas:
        xs, zs = zip(*c.contorno)
        assert not (max(xs) <= 9.5 + 1e-6 and min(xs) >= 5.5 - 1e-6 and min(zs) < 4.0 - 1e-6)


def test_parede_por_fora_e_por_dentro():
    _p, e, f, telha = _parede()
    # parede em x = 0, galpão para x > 0: a face de fora está a meia altura da longarina (0,10 m) para x negativo
    assert fc.paginar(e, telha).faces[0].no_espaco(1.0, 2.0, 0.0) == pytest.approx((-0.10, 1.0, 2.0))
    dentro = _por(e, cj.REVESTIR, base=telha.base, lado=cj.POR_DENTRO)
    assert fc.paginar(e, dentro).faces[0].no_espaco(1.0, 2.0, 0.0) == pytest.approx((0.10, 1.0, 2.0))


def test_oitao_sobe_ate_a_cobertura():
    """12 m até 6 m de altura, e o banzo superior de 6,50 a 7,10 m: média de 0,80 m acima do topo; sem passar de cantos nem do alto."""
    _p, e, _f, telha = _parede(OITAO, lateral=0.0, superior=0.0)
    p = fc.paginar(e, telha)
    assert p.area == pytest.approx(12 * 6 + 12 * 0.8, rel=1e-3)
    assert max(q[1] for c in p.chapas for q in c.contorno) == pytest.approx(7.1, abs=1e-3)


def test_parede_lateral_sobe_ate_a_terca_do_beiral():
    """Eixo da terça do beiral em 6,50 m (0,5 m no apoio, conferido na macro de terças): 15,20 × 6,50 m e dois cantos de 6,50 m."""
    _p, e, _f, telha = _parede(beiral=True)
    p = fc.paginar(e, telha)
    assert p.area == pytest.approx(15.2 * 6.5) and p.arremates()["Cantos"] == pytest.approx(13.0)


def test_placas_em_modulos_com_juntas_desencontradas():
    """15 × 6 m em placas de 1,20 × 2,40 m: 13 colunas (15/1,2 = 12,5). Coluna par: 3 fiadas (2,4 + 2,4 + 1,2); ímpar: 1,2 + 2,4 + 2,4."""
    _p, e, _f, telha = _parede(produto=_produto("Glasroc X 1,20 × 2,40 m", "12,5 mm"), lateral=0.0, superior=0.0)
    p = fc.paginar(e, telha)
    assert len(p.chapas) == 13 * 3 and sum(c.inteira for c in p.chapas) == 12 * 2
    assert p.area == pytest.approx(90.0) and p.massa == pytest.approx(90.0 * 10.9)
    assert any("0,60 m" in a for a in p.avisos)              # longarinas a 1,60 m


# --- steel deck -----------------------------------------------------------------------------------------------------
def test_steel_deck_de_viga_a_viga():
    """Área de 12 × 5 m com apoio nas vigas de 5 m (x = 0 e 12) e nos banzos inferiores de 12 m (y = 0 e 5), que correm mais: as chapas vão de banzo
    a banzo, com 5 m, e 12/0,82 = 14,6 dá 15."""
    _p, e, *_ = _com_tercas()
    d = _por(e, cj.AREA, PLANTA, normal=(0.0, 0.0, 1.0), laje=0.15)
    p = fc.paginar(e, d)
    assert len(p.chapas) == 15 and {round(c.comprimento, 3) for c in p.chapas} == {5.0} and p.apoio == pytest.approx(5.0)
    assert p.massa == pytest.approx(60.0 * 9.37)
    assert p.concreto == pytest.approx(60.0 * 0.1125)        # Metform, MF-75 com 150 mm: 0,1125 m³/m²
    assert p.faces[0].no_espaco(1.0, 1.0, 0.0)[2] == pytest.approx(H)


def test_piso_repetido_e_sentido_escolhido():
    _p, e, *_ = _com_tercas()
    d = _por(e, cj.AREA, PLANTA, normal=(0.0, 0.0, 1.0), sentido=cj.VERTICAL_DA_VISTA, quantidade=2, afastamento=3.0,
             **_produto("Painel Wall 1,20 × 2,50 m", "40 mm"), amarrar=False)
    p = fc.paginar(e, d)
    assert len(p.faces) == 2 and p.faces[1].pontos[0][2] == pytest.approx(H + 3.0)
    assert len(p.chapas) == 2 * 10 * 2 and all(c.inteira for c in p.chapas)


# --- carga, recusa e lista ------------------------------------------------------------------------------------------
def test_trocar_a_carga_das_tercas_pelo_peso():
    _p, e, tercas, telha = _telhado(**_produto("Isotelha trapezoidal 1000", "PIR 50 mm"), carga=cj.TROCAR)
    m = next(c for c in e.conjuntos_metalicos if c.id == tercas.id)
    assert m.parametros["permanente"] == pytest.approx(10.0 * 9.80665e-3, abs=2e-4)
    # terça do meio da água: faixa de 1,50748 m
    b = next(b for b in e.barras_metalicas if b.funcao == "Terça" and abs(b.inicio[0] - 3.0) < 1e-6)
    assert b.carga_permanente == pytest.approx(m.parametros["permanente"] * L / 4, abs=1e-5)


def test_avisa_quando_o_produto_pesa_mais_que_a_carga():
    _p, e, _f, telha = _parede(produto=_produto("Isofachada 1100", "50 mm"))
    p = fc.paginar(e, telha)
    assert [a for a in p.avisos if "0,114" in a and "0,060" in a]


@pytest.mark.parametrize("tipo, v, motivo", [(cj.COBRIR, {}, "terças"), (cj.REVESTIR, {}, "longarinas"),
                                             (cj.COBRIR, {"linha": pr.DECK}, "Tipo")])
def test_recusa_com_motivo(tipo, v, motivo):
    _p, e, *_ = _com_tercas()
    with pytest.raises(cm.ComandoRecusado, match=motivo):
        cj.lancar(e, cj.ConjuntoMetalico("X", tipo, parametros=v))


def test_medidas_digitadas():
    _p, e, _t, telha = _telhado(linha=pr.OUTRO, produto=pr.PRODUTO_LIVRE, espessura=pr.ESPESSURA_LIVRE, livre_util=1.0, livre_e=0.08, livre_peso=0.0980665)
    p = fc.paginar(e, telha)
    assert len(p.chapas) == 32 and p.massa == pytest.approx(p.area * 10.0)


def test_lista_junta_as_iguais():
    _p, e, _t, _telha = _telhado(aba=0.0, rufo=0.0)                 # os arremates: tests/test_arremates_as9c.py
    itens, arremates, avisos = fc.lista(e)
    assert [(i.marca, i.quantidade, i.largura, i.comprimento, i.corte) for i in itens] == [("TL1-1", 30, 0.98, 6.13, "Inteira"), ("TL1-2", 2, 0.5, 6.13, "Cortada")]
    assert sum(i.massa for i in itens) == pytest.approx(2 * 15.2 * (L + 0.1) * 4.81) and avisos == [] and "Cumeeira" in arremates["TL1"]


# --- 3D e IFC -------------------------------------------------------------------------------------------------------
def _fechada(s) -> float:
    """O volume da malha, pela divergência; cada lado tem de ser de dois triângulos, em sentidos contrários."""
    lados = [(t[i], t[(i + 1) % 3]) for t in s.triangulos for i in range(3)]
    assert len(set(lados)) == len(lados) and all((b, a) in set(lados) for a, b in lados)
    v = s.vertices
    return sum(v[a][0] * (v[b][1] * v[c][2] - v[b][2] * v[c][1]) - v[a][1] * (v[b][0] * v[c][2] - v[b][2] * v[c][0])
               + v[a][2] * (v[b][0] * v[c][1] - v[b][1] * v[c][0]) for a, b, c in s.triangulos) / 6


def test_malha_fechada_com_o_volume_da_placa():
    """Placa plana de 1,20 × 2,40 × 0,0125 m: 0,036 m³; a chapa recortada pela janela e pelo oitão também fecha."""
    from estructo.geometria.solidos_fechamento import de_fechamentos
    _p, e, _f, telha = _parede(aberturas=((JANELA, {}),), produto=_produto("Glasroc X 1,20 × 2,40 m", "12,5 mm"), lateral=0.0, superior=0.0, rufo=0.0)
    solidos = de_fechamentos(e)[telha.id]
    assert sum(_fechada(s) for s in solidos) == pytest.approx((90.0 - 2.0) * 0.0125)
    assert max(_fechada(s) for s in solidos) == pytest.approx(0.036)


@pytest.mark.parametrize("onde", [LATERAL, OITAO])
def test_telha_de_onda_fecha_para_fora(onde):
    """O volume na perpendicular do plano: área × 0,43 mm, qualquer que seja a onda."""
    from estructo.geometria.solidos_fechamento import de_fechamentos
    _p, e, _f, telha = _parede(onde, aberturas=((JANELA, {}),) if onde is LATERAL else (), rufo=0.0)
    p, solidos = fc.paginar(e, telha), de_fechamentos(e)[telha.id]
    assert sum(_fechada(s) for s in solidos) == pytest.approx(p.area * 0.00043, rel=1e-3)
    assert max(v[2] for s in solidos for v in s.vertices) <= 7.3


def test_a_cena_refaz_a_telha_com_a_terca():
    from estructo.cena3d import Cena3D, RendererNulo
    _p, e, tercas, telha = _telhado(aba=0.0, rufo=0.0)
    cena = Cena3D(RendererNulo())
    cena.carregar(e)
    assert len(cena.por_elemento[telha.id]) == 32 and len([p for p in cena.exibidos.values() if p.elemento_id == telha.id]) == 32
    t = next(c for c in e.conjuntos_metalicos if c.tipo == cj.TESOURA)
    dif = cj.lancar(e, cj.ConjuntoMetalico(**{**vars(t), "parametros": {**t.parametros, "inclinacao": 0.20}}))
    cm.aplicar(e, dif)
    cena.aplicar(dif)
    assert max(p.z1 for p in cena.por_elemento[telha.id]) == pytest.approx(6.5 + 1.2 + 0.1 + 0.04, abs=0.02)
    dif = cm.apagar(e, list(next(c for c in e.conjuntos_metalicos if c.tipo == cj.TERCAS).barras.values()))
    cm.aplicar(e, dif)
    cena.aplicar(dif)
    assert telha.id not in cena.por_elemento


def test_so_a_vista_tem_as_chapas():
    """Os quantitativos, os cortes e o envio ao Tekla leem `solidos.solidos_do_edificio`: a telha não vira concreto."""
    from estructo.geometria import solidos, solidos_pecas
    _p, e, _t, telha = _telhado(aba=0.0, rufo=0.0)
    assert telha.id not in solidos.solidos_do_edificio(e) and len(solidos_pecas.solidos_do_edificio(e)[telha.id]) == 32


def test_ifc_e_viewer(tmp_path):
    import ifcopenshell

    from estructo.bim.exportar_ifc import exportar_edificio
    from estructo.bim.viewer.informacoes import elementos
    from estructo.geometria.solidos_pecas import solidos_do_edificio
    p, e, _t, telha = _telhado(aba=0.0, rufo=0.0)
    caminho = tmp_path / "galpao.ifc"
    exportar_edificio(e, str(caminho), projeto=p)
    ifc = ifcopenshell.open(str(caminho))                    # o arquivo tem de viver enquanto se leem as peças
    chapas = ifc.by_type("IfcCovering")
    assert len(chapas) == 32 and {c.PredefinedType for c in chapas} == {"CLADDING"} and all(c.Name.startswith("TL1 chapa") for c in chapas)
    assert chapas[0].HasAssociations[0].RelatingMaterial.Name == "Trapezoidal 40/980, 0,50 mm"
    solidos = solidos_do_edificio(e)[telha.id]
    ficha = elementos(e, {f"{telha.id}|{solidos[0].pavimento_id}": solidos})[f"{telha.id}|{solidos[0].pavimento_id}"]
    q = dict(ficha["grupos"][0][1])
    assert q["Chapas"] == "32" and "C2" not in str(ficha["grupos"][1])


def test_arquivo_guarda_a_macro():
    from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
    p, _e, _t, telha = _telhado()
    volta = de_dicionario(para_dicionario(p))
    assert next(c for c in volta.edificios[0].conjuntos_metalicos if c.tipo == cj.COBRIR) == telha


# --- achados da revisão ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("comprimento, recobrimento", [(0.1, 0.15), (1.0, 1.0), (1.2, 1.0), (0.01, 0.0)])
def test_chapa_curta_e_recusada_sem_travar(comprimento, recobrimento):
    _p, e, _t, telha = _telhado()
    telha.parametros.update(comprimento=comprimento, recobrimento=recobrimento)
    with pytest.raises(cj.ConjuntoInvalido, match="dobro do recobrimento"):
        fc.paginar(e, telha)


def test_trocar_o_peso_guarda_o_perfil_mudado_a_mao():
    _p, e, *_ = _com_tercas()
    tercas = [b for b in e.barras_metalicas if b.funcao == "Terça"]
    antes = {b.id: b.carga_permanente for b in tercas}
    for b in tercas:
        b.perfil = "W 200 × 15,0"
    _por(e, cj.COBRIR, base=[tercas[0].id], carga=cj.TROCAR)
    depois = [b for b in e.barras_metalicas if b.funcao == "Terça"]
    assert {b.perfil for b in depois} == {"W 200 × 15,0"} and {b.id for b in depois} == set(antes)
    # 4,81 kg/m² × 9,80665 / 1000 = 0,0472 kN/m² no lugar de 0,10
    assert all(b.carga_permanente == pytest.approx(antes[b.id] * 0.472, rel=2e-3) for b in depois)


def test_trocar_o_peso_chega_a_verga_e_ao_peitoril():
    """Painel de 32 kg/m² (0,3138 kN/m²) no lugar de 0,06: a parcela de telha da verga sobe na mesma proporção, 5,23 vezes; o peitoril sobe."""
    painel = _produto("Painel Wall 1,20 × 2,50 m", "40 mm")
    _p, e, _f, telha = _parede(aberturas=((JANELA, {}),), produto=painel)

    def cargas():
        return [next(b.carga_permanente for b in e.barras_metalicas if b.nome == n) for n in ("AB1-V", "AB1-P")]
    verga, peitoril = cargas()
    assert any("AB1 tem" in a for a in fc.paginar(e, telha).avisos)
    telha = copy.deepcopy(telha)
    telha.parametros["carga"] = cj.TROCAR
    cm.aplicar(e, cj.lancar(e, telha))
    peso = fc.paginar(e, telha).peso
    assert cargas()[0] == pytest.approx(verga * peso / 0.06, rel=5e-3) and cargas()[1] > peitoril
    assert not any("pesa" in a for a in fc.paginar(e, telha).avisos)


def test_area_sem_vigas_avisa():
    _p, e = _galpao()
    c = _por(e, cj.AREA, [(1.0, 1.0, 3.0), (6.0, 1.0, 3.0), (6.0, 4.0, 3.0), (1.0, 4.0, 3.0)], normal=(0.0, 0.0, 1.0))
    assert any("Faltam vigas" in a for a in fc.paginar(e, c).avisos)


# --- telas ----------------------------------------------------------------------------------------------------------
def test_telhas_pela_vista_de_trabalho(qtbot, tmp_path):
    from PySide6.QtCore import QPoint, Qt

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.lista_chapas import ListaChapas
    from estructo_ui.vista_trabalho import quadro as qd
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    p, e, *_ = _com_tercas()
    f = _por(e, cj.FECHAMENTO, **LATERAL)
    janela.definir_projeto(p)
    w = janela.abrir_macro_metalica(cj.REVESTIR)
    qtbot.waitExposed(w)
    w.abrir_vista(next(v for v in w.vistas if v.nome.startswith("Pilares P1, P3")))
    w.quadro.grab()
    # uma longarina escolhe as outras do mesmo fechamento
    b = next(b for b in e.barras_metalicas if b.id in f.barras.values() and b.nome == "FE1-L2.1")
    q = w.quadro.na_tela(w.vista.no_plano([(i + j) / 2 + 0.3 * (k == 1) for k, (i, j) in enumerate(zip(b.inicio, b.fim))])[:2])
    qtbot.mouseClick(w.quadro, Qt.MouseButton.LeftButton, pos=QPoint(round(q.x()), round(q.y())))
    assert len(w.selecao) == sum(1 for b in e.barras_metalicas if b.funcao == "Longarina")
    # o produto e a espessura acompanham o tipo
    w.painel.campos["linha"].definir_valor(pr.GLASROC)
    w.painel._ao_mudar()
    assert (w.painel.valores()["produto"], w.painel.valores()["espessura"]) == ("Glasroc X 1,20 × 2,40 m", "12,5 mm")
    assert w.painel.campos["amarrar"].isVisible() and not w.painel.campos["recobrimento"].isVisible()
    assert "chapas" in w.painel.resumo.text() and "0,60 m" in w.painel.resumo.text() and w.quadro.previa
    w.painel.botao_aplicar.click()
    assert w.macro.nome == "TP1" and not w.painel.botao_soltar.isVisible() and w.painel.botao_lista.isVisible()
    assert w.arvore.topLevelItem(w.arvore.topLevelItemCount() - 1).child(0).text(0) == "TP1: Glasroc X 1,20 × 2,40 m"
    # escolhida no 3D da janela principal, o botão da ribbon abre os valores dela
    w.usar(qd.SELECIONAR)
    janela._ao_clicar_no_3d(w.edificio.conjuntos_metalicos[-1].id, False)
    assert janela.abrir_macro_metalica(cj.REVESTIR).macro.nome == "TP1"
    lista = ListaChapas(e, w)
    qtbot.addWidget(lista)
    assert lista.tabela.rowCount() == len(lista.itens) > 1
    texto = open(lista.exportar(str(tmp_path / "x.csv")), encoding="utf-8-sig").read()
    assert "TP1-1;Glasroc X" in texto and "Cantos" in texto
    w.painel.botao_apagar.click()
    assert [c.nome for c in e.conjuntos_metalicos] == ["TS1", "TR1", "FE1"]
