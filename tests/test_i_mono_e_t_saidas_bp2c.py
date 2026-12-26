"""BP.2c: I de mesas diferentes e T nas ligações, no 3D, na fabricação, no CNC, no IFC, no Tekla e no TQS. Oráculos: equilíbrio e medidas à mão."""
from __future__ import annotations

import ezdxf
import ifcopenshell
import numpy as np
import pytest

from estructo.aco import cnc_dstv as nc
from estructo.aco import cnc_pecas as cp
from estructo.aco import fabricacao as fb
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as sc
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.bim.exportar_ifc import _perfil_do_catalogo
from estructo.desenho import dxf_documento as dx
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import perfis_metalicos as pf
from estructo.tekla import perfis as tp
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.receber import tekla_para_edificio
from tekla_de_mentira import edificio_metalico, leitura
from test_cnc_dstv_met31 import _corpo, _furo, _reto, _secao
from test_fabricacao_metalica_met22 import _cruzam
from test_i_mono_e_t_bp2c import MONO, TS, WT, biblioteca  # noqa: F401
from test_ligacao_metalica_desenho import _sobrepostos, resultado
from test_ligacoes_do_projeto_met29 import galpao as galpao_met29
from test_macros_de_ligacao_met28 import chapa, fazer, galpao, lados
from test_tqs_aco_met21d import edificio, pacote
from tools.bench.capturar_met21b import galpao as galpao_met21b

pytestmark = pytest.mark.usefixtures("biblioteca")
A572 = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
INVERTIDO = "IM invertido"


def barra(nome: str, papel: str = "V1") -> lt.Barra:
    return lt.Barra(papel, sc.secao(nome), A572)


def inverter(b):
    """O mesmo I com a mesa estreita em cima."""
    from estructo.aco import biblioteca as bb
    bb.guardar_perfil(b, bb.PerfilProprio(INVERTIDO, bb.I_MESAS, h=500, b=150, tf=12.5, b_inf=250, tf_inf=16, tw=8))
    bb.usar(b)


# --- elementos finitos das ligações ----------------------------------------------------------------------------------------
@pytest.mark.parametrize("nome,mesas", [(MONO, {"mesa superior": (0.250, 0.016, 0.242), "mesa inferior": (0.150, 0.0125, -0.24375)}),
                                        (TS, {"mesa superior": (0.150, 0.0095, 0.09525)})])
def test_chapas_do_perfil(nome, mesas):
    pecas = {p.nome: p for p in lt.perfil_i(barra(nome), np.zeros(3), np.array([1.0, 0, 0]), lt.Y, lt.Z)}
    assert set(pecas) == {f"V1 {m}" for m in (*mesas, "alma")}
    for m, (larg, t, z) in mesas.items():
        pts = np.vstack(pecas[f"V1 {m}"].poligonos)
        assert (np.ptp(pts[:, 1]), pecas[f"V1 {m}"].t, pts[0, 2]) == pytest.approx((larg, t, z)) and np.ptp(pts[:, 2]) == pytest.approx(0)


@pytest.mark.parametrize("nome", [MONO, TS, WT])
def test_forca_axial_no_centroide_traciona_os_parafusos_por_igual(nome):
    """Chapas de 50 mm e quatro parafusos simétricos ao centroide: a força do pórtico está no centroide, e cada um leva N/4."""
    s = sc.secao(nome)
    c = 1000 * (s.yg - s.h / 2)
    p = lt.Parametros(tipo=lt.EMENDA_TOPO, viga=barra(nome), t_chapa=50, sobra_sup=90, sobra_inf=60, sobra_lat=40,
                      furos=lt.Furacao(20, posicoes=[(y, c + z) for y in (-50, 50) for z in (-75, 75)]), casos={"A": (80, 0, 0, 0, 0, 0)}, elemento=50)
    r = lm.calcular(lt.montar(p)).casos[0]
    assert r.fator == 1.0 and r.contato == pytest.approx(0, abs=1.0)
    assert [e.tracao for e in r.parafusos.values()] == pytest.approx([20.0] * 4, rel=0.03)


def test_enrijecedor_do_pilar_vai_ate_a_mesa_estreita():
    p = lt.sugerir(lt.TOPO, barra("W 310 × 38,7"), barra(MONO, "P1"))
    p.enrijecedores, p.casos = 9.5, {"A": (0, 0, -30, 0, 20, 0)}
    pecas = [x for x in lt.montar(p).pecas if x.nome.startswith("Enrijecedor")]
    assert len(pecas) == 4
    for x in pecas:
        pts = np.vstack(x.poligonos)
        assert np.ptp(pts[:, 1]) == pytest.approx((150 - 8) / 2000)                       # não sai da mesa de 150
        assert np.ptp(pts[:, 0]) == pytest.approx(0.500 - 0.016 - 0.0125)


def test_talas_com_a_largura_de_cada_mesa():
    p = lt.sugerir(lt.EMENDA_TALAS, barra(MONO))
    p.casos = {"A": (0, 0, 0, 0, 20, 0)}
    talas = [round(np.ptp(np.vstack(x.poligonos)[:, 1]), 3) for x in lt.montar(p).pecas
             if x.grupo == lm.CHAPA and ("superior" in x.nome or "inferior" in x.nome)]
    assert sorted(talas) == [0.150, 0.250]


def test_o_que_o_t_nao_faz_diz_o_motivo():
    with pytest.raises(lm.LigacaoInvalida, match="chapas de topo"):
        p = lt.sugerir(lt.EMENDA_TALAS, barra(WT))
        p.casos = {"A": (0, 0, -10, 0, 0, 0)}
        lt.montar(p)
    with pytest.raises(lm.LigacaoInvalida, match="perfil I ou H"):
        p = lt.sugerir(lt.TOPO, barra("W 310 × 38,7"), barra(WT, "P1"))
        p.casos = {"A": (0, 0, -10, 0, 0, 0)}
        lt.montar(p)


CASOS = [(t, v, a) for v in (MONO, WT, "W 310 × 38,7") for a in (MONO, "W 250 × 73,0")
         for t in (lt.TOPO, lt.SOLDADA, lt.CHAPA_SIMPLES, lt.CANTONEIRAS, lt.EMENDA_TOPO, lt.EMENDA_TALAS, lt.BASE)
         if (v, a) != ("W 310 × 38,7", "W 250 × 73,0") and not (v == WT and t == lt.EMENDA_TALAS)]


@pytest.mark.parametrize("tipo,viga,apoio", CASOS)
def test_todo_tipo_monta_e_desenha(tipo, viga, apoio, tmp_path):
    p = lt.sugerir(tipo, barra(viga), barra(apoio, "P1"))
    p.casos = {"ELU 1": (0.0, 0.0, -30.0, 0.0, 5.0, 0.0)}
    doc = de.documento(resultado(lt.montar(p)), "LM1", de.perfis_dos(p))
    dx.exportar(doc, str(tmp_path / "a.dxf"))
    assert not ezdxf.readfile(tmp_path / "a.dxf").audit().errors
    assert _sobrepostos(doc) == []


@pytest.mark.parametrize("tipo,viga", [(lt.SOLDADA, WT), (lt.CHAPA_SIMPLES, WT), (lt.SOLDADA, MONO), (lt.BASE, MONO)])
def test_calcula_e_fecha_o_equilibrio(tipo, viga):
    p = lt.sugerir(tipo, barra(viga), barra(MONO, "P1"))
    p.casos = {"A": (0.0, 0.0, -20.0, 0.0, 0.0, 0.0) if tipo != lt.BASE else (-200.0, 0.0, 0.0, 0.0, 0.0, 0.0)}
    r = lm.calcular(lt.montar(p)).casos[0]
    assert r.fator == 1.0
    if tipo == lt.BASE:
        assert r.base.compressao == pytest.approx(200, abs=0.1)
    else:
        assert r.reacoes[:, :3].sum(axis=0) == pytest.approx([0, 0, 20], abs=0.05)


def test_viga_na_mesa_de_baixo_do_pilar_fica_na_lista_com_o_motivo():
    g = galpao_met29()
    for p in g.e.pilares:
        for lance in p.lances:
            lance.perfil = MONO
    motivos = [x.motivo.split(":")[0] for x in lp.lugares(g.e) if len(x.pecas) == 2]
    assert any(m.startswith("chega à mesa de baixo") for m in motivos) and "" in motivos


# --- macros 3D e fabricação ------------------------------------------------------------------------------------------------
def test_enrijecedores_entre_as_mesas_de_verdade():
    g = galpao()
    g.v1.perfil = MONO
    [x] = fazer(g, lgm.ENRIJECEDORES, g.v1)
    placas = [c for c in g.e.chapas_metalicas if c.id in x.criadas.values()]
    assert placas
    for c in placas:
        assert sorted(lados(c)) == pytest.approx(sorted((71.0, 471.5)), abs=1.0)


def test_talas_da_macro_cabem_na_mesa_estreita():
    g = galpao()
    g.v1.perfil = MONO
    [x] = fazer(g, lgm.TALAS, g.v1)
    assert min(lados(chapa(g, x, "TMC"))) <= 150 and min(lados(chapa(g, x, "TMB"))) <= 150


def test_chapa_simples_no_t():
    g = galpao()
    g.v3.perfil = WT
    [x] = fazer(g, lgm.SIMPLES, g.v3, g.v1)
    assert x.criadas


@pytest.mark.parametrize("vigas,pilares", [(MONO, MONO), (WT, "W 310 × 52,0"), (MONO, "W 310 × 52,0"), ("W 310 × 38,7", MONO)])
def test_fabricacao_sem_pecas_no_mesmo_lugar(vigas, pilares):
    p, e = galpao_met21b()
    for pav in e.pavimentos:
        for v in pav.vigas:
            if v.perfil:
                v.perfil = vigas
    for q in e.pilares:
        for lance in q.lances:
            lance.perfil = pilares
    f = fb.fabricacao(e, p.criterios)
    assert f.vigas and f.pilares and _cruzam(f) == []


# --- CNC -------------------------------------------------------------------------------------------------------------------
def _nc(nome: str, furos, fim=None):
    faces, _vazios = _corpo((_secao(nome), _reto(0), fim or _reto(1000)))
    return cp.do_perfil("X", nome, "ASTM A36", faces, furos)


def _limites(peca, face: str):
    c = next(c for c in peca.contornos if c.face == face)
    return min(q.x for q in c.pontos), max(q.x for q in c.pontos), min(q.y for q in c.pontos), max(q.y for q in c.pontos)


def test_cnc_do_t_tem_a_mesa_na_face_da_frente():
    """Oráculo: o arquivo que o Tekla 2025 gerou em 26/12/2026 do T de 200 × 150 × 3000 com um furo de 22 na alma (a 500 mm da ponta e 60 do fundo) e outro na
    mesa (a 1000 mm e 30 da borda), e o desenho do T no padrão DSTV (7ª ed., p. 7): a mesa é a face v e a alma, vista de cima, a o, contada da mesa."""
    faces, _vazios = _corpo((_secao(TS), _reto(0), _reto(3000)))
    peca, avisos = cp.do_perfil("X", TS, "ASTM A36", faces, [_furo(500, 60, 75, "z", 22), _furo(1000, 195, 30, "y", 22)])
    assert not avisos and peca.codigo == "T" and peca.medidas[:4] == pytest.approx((150, 200, 9.5, 6.3))
    assert {c.face for c in peca.contornos} == {"v", "o"}
    assert _limites(peca, "v") == pytest.approx((0, 3000, 0, 150)) and _limites(peca, "o") == pytest.approx((0, 3000, 0, 200))
    furos = {f.face: (f.x, f.y, f.d) for f in peca.furos}
    assert furos["o"] == pytest.approx((500, 140, 22))
    assert furos["v"][::2] == pytest.approx((1000, 22)) and min(furos["v"][1], 150 - furos["v"][1]) == pytest.approx(30)
    linhas = nc.escrever(peca).splitlines()
    assert [x[2:15].split() for x in linhas if x[:4] in ("  v ", "  o ")][:2] == [["v", "0.00u"], ["o", "0.00o"]]


def test_cnc_do_t_nao_espelha_a_peca():
    """Olhando a mesa de fora, com o começo da peça à esquerda: o furo a 30 mm de uma borda, na peça e no arquivo do Tekla, fica do mesmo lado. O eixo x
    do arquivo, vezes o y, dá o z, que vai da mesa para a ponta da alma (regra da mão direita)."""
    faces, _vazios = _corpo((_secao(TS), _reto(0), _reto(1000)))
    furos = [_furo(300, 195, 30, "y", 22), _furo(700, 60, 75, "z", 18)]
    peca, _avisos = cp.do_perfil("X", TS, "ASTM A36", faces, furos)
    f, g = (next(q for q in peca.furos if q.face == k) for k in "vo")
    x = 1.0 if f.x == pytest.approx(300) else -1.0
    assert g.x == pytest.approx(700 if x > 0 else 300)
    # no corpo do teste, o alto é z e a largura vai para -y: z do arquivo = -z, e y do arquivo = z × x
    para = np.cross((0.0, 0.0, -1.0), (x, 0.0, 0.0))[1]
    assert f.y - 75 == pytest.approx(45 * para)                                     # o furo está 45 mm para o lado positivo da largura


def test_marca_do_t_na_alma():
    """Na frente da mesa está a alma: a marca vai na alma, fora da mesa."""
    peca, _avisos = _nc(TS, [])
    assert cp.gravar_marca(peca)
    [g] = peca.gravacoes
    assert g.face == "o" and g.y >= 9.5 and g.y + g.altura <= 200


def test_cnc_do_i_de_mesas_diferentes_e_perfil_especial():
    """Mesa de cima com 250 e a de baixo com 150, centrada: de 50 a 200."""
    peca, avisos = _nc(MONO, [_furo(400, 6, 75, "y", 22)])
    assert not avisos and peca.codigo == "SO"
    assert _limites(peca, "o") == pytest.approx((0, 1000, 0, 250)) and _limites(peca, "u") == pytest.approx((0, 1000, 50, 200))
    assert _nc(MONO, [], lambda y, z: 1000 + 0.2 * z)[0].angulos[3] == pytest.approx(_nc("W 250 × 17,9", [], lambda y, z: 1000 + 0.2 * z)[0].angulos[3])
    assert abs(_nc(MONO, [], lambda y, z: 1000 + 0.2 * z)[0].angulos[3]) == pytest.approx(11.31, abs=0.01)
    [f] = peca.furos
    assert f.face == "u" and (f.x, f.y, f.d) == pytest.approx((400, 75, 22))


def test_forca_na_mesa_do_pilar_vale_a_mesa_mais_fraca():
    """5.7.2 à mão, na mesa de 12,5 mm: 6,25 × 0,0125² × 345 / 1,10 = 306,3 kN; na de 16 mm seriam 501,8. A força pode chegar a qualquer das duas."""
    from dataclasses import replace

    from estructo.aco import forcas_localizadas as fl
    s = sc.secao(MONO)
    rd = {x.item: x.rd for x in fl.na_tracao(s, A572, 0.0125, 2.0).todos}
    assert rd["5.7.2"] == pytest.approx(306.3, abs=0.1)
    cada = [replace(s, b=b, tf=t) for b, t in s.mesas]
    assert rd["5.7.3"] == pytest.approx(min(fl.escoamento_da_alma(q, A572, 0.0125, 2.0).rd for q in cada))
    rd = {x.item: x.rd for x in fl.na_compressao(s, A572, 0.0125, 2.0, 9.0, True).todos}
    assert rd["5.7.4"] == pytest.approx(min(fl.enrugamento_da_alma(q, A572, 0.0125, 2.0).rd for q in cada))
    lateral = [x.rd for q in cada if (x := fl.flambagem_lateral_da_alma(q, 9.0))]
    assert lateral and rd["5.7.5"] == pytest.approx(min(lateral))


# --- IFC -------------------------------------------------------------------------------------------------------------------
def test_ifc_leva_as_medidas():
    f = ifcopenshell.file(schema="IFC4")
    materiais, por = {}, {}
    for nome in (MONO, WT):
        _perfil_do_catalogo(f, nome, materiais, por)
    a, t = f.by_type("IfcAsymmetricIShapeProfileDef")[0], f.by_type("IfcTShapeProfileDef")[0]
    assert (a.OverallDepth, a.TopFlangeWidth, a.TopFlangeThickness, a.BottomFlangeWidth, a.BottomFlangeThickness, a.WebThickness) == \
        pytest.approx((0.500, 0.250, 0.016, 0.150, 0.0125, 0.008))
    q = pf.perfil(WT)
    assert [1000 * v for v in (t.Depth, t.FlangeWidth, t.WebThickness, t.FlangeThickness, t.FilletRadius)] == pytest.approx([q.h, q.b, q.tw, q.tf, 15])


# --- Tekla e TQS -----------------------------------------------------------------------------------------------------------
def test_nomes_do_tekla(biblioteca):  # noqa: F811
    assert tp.parametrico(pf.perfil(MONO)) == "HI500-8-16*250-12.5*150"
    assert tp.parametrico(pf.perfil(TS)) == "T200-6.3-9.5-150"
    assert tp.perfil_do_estructo({"perfil": "HI500-8-16*250-12.5*150", "tipo_perfil": "I"}) == (MONO, True)
    assert tp.perfil_do_estructo({"perfil": "T200-6.3-9.5-150", "tipo_perfil": "T"}) == (TS, True)
    inverter(biblioteca)
    assert tp.perfil_do_estructo({"perfil": "HI500-8-12.5*150-16*250", "tipo_perfil": "I"}) == (INVERTIDO, True)
    assert tp.perfil_do_estructo({"perfil": "HI500-8-16*250", "tipo_perfil": "I"})[0] not in (MONO, INVERTIDO)


@pytest.mark.parametrize("nome", [MONO, TS])
@pytest.mark.parametrize("identificada", [True, False])
def test_ida_e_volta_do_tekla(nome, identificada):
    e = edificio_metalico()
    e.pavimentos[1].vigas[0].perfil = nome
    e.pilares[0].lances[0].perfil = nome
    e.barras_metalicas[2].perfil = nome
    novo, _avisos = tekla_para_edificio(leitura(edificio_para_tekla(e), identificada))
    viga = next(v for pav in novo.pavimentos for v in pav.vigas if v.nome == "V1")
    assert viga.perfil == nome and next(b for b in novo.barras_metalicas if b.nome == "B3").perfil == nome
    pilar = next(p for p in novo.pilares if p.nome == "P1")
    assert pilar.lances[0].perfil == nome and np.cos(pilar.angulo - e.pilares[0].angulo) == pytest.approx(1)


def test_tqs_manda_pela_caixa_com_aviso():
    d = pacote(edificio(viga=MONO))
    v = next(p for p in d["plantas"] if p["nome"] == "Cobertura")["vigas"][0]
    assert "perfil" not in v and any(MONO in a and "mesas iguais" in a for a in d["avisos"])


def test_o_que_cabe_na_alma_segue_a_biblioteca(biblioteca):  # noqa: F811
    """O mesmo nome com outras medidas no escritório: a resposta guardada do perfil antigo não vale."""
    from estructo.aco import biblioteca as bb
    from estructo.aplicacoes import ligacoes_do_portico as lp
    from estructo.modelo import ligacoes_projeto as lgp
    antes = lp.cabem(lgp.ALMA, lp.Medida(TS), lp.Medida("W 250 × 73,0"), 0.0)
    assert antes[0], antes[1]                                                # o T de 200 × 150 entra entre as mesas do pilar
    outra = bb.Biblioteca()
    bb.guardar_perfil(outra, bb.PerfilProprio(TS, bb.T_SOLDADO, h=40, b=30, tw=3, tf=3))
    bb.usar(outra)
    assert lp.cabem(lgp.ALMA, lp.Medida(TS), lp.Medida("W 250 × 73,0"), 0.0) != antes


@pytest.mark.parametrize("tipo", [lt.JOELHO, lt.CUMEEIRA])
def test_joelho_e_cumeeira_ainda_nao_levam_mesas_diferentes(tipo):
    """A força axial do pórtico no centroide (D-3574) ainda não está na conta deles: recusar é melhor que dar resultado errado."""
    p = lt.sugerir(tipo, barra(MONO), barra("W 310 × 38,7", "P1"))
    p.casos = {"A": (0, 0, -10, 0, 20, 0)}
    with pytest.raises(lm.LigacaoInvalida, match="mesas iguais"):
        lt.montar(p)


def test_joelho_no_3d_diz_por_que_nao_leva_mesas_diferentes():
    from estructo.modelo import comandos as cm
    from test_joelho_e_cumeeira_as4h import portico
    g = portico(coluna=MONO)
    with pytest.raises(cm.ComandoRecusado, match="mesas iguais"):
        g.h.executar(lgm.lancar(g.e, lgm.LigacaoMetalica("JO1", lgm.JOELHO, [g.V1.id, g.C1.id])))
