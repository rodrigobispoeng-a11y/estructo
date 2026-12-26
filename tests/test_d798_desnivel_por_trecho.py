"""D-798 (recomendação adotada em 29/11/2026, fatia «Guardar desnível da viga por trecho»): o desnível do topo de cada
trecho fica na viga, em `secoes_trecho` («dfs» do trecho), e a viga continua uma só, como no TQS.

Caso real: V209 do 02-TERREO da OBRA-5, reproduzida aqui só com a geometria (nenhum arquivo do TQS no
repositório). LDF: nós 20 (17,768376; 1725,991179), 10 (151,280039; …), 21 (279,751901; …), 22 (615,183353; …),
23 (1057,856924; …) cm; «V209 S1 19.0/30.0 DFS 20.00 S2 19.0/50.0 S3 19.0/50.0 S4 19.0/50.0».

Oráculo à mão:
- trechos: 1,335 m (S1), 1,285 m, 3,354 m, 4,427 m; a seção 19/50 soma 9,066 m > 1,335 m, então a viga é 19/50 com o
  desnível dela (DFS 0) e o S1 guarda 19/30 com DFS 20 cm (0,20 m, positivo para baixo);
- topo do S1 a 20 cm abaixo da planta e fundo a 20 + 30 = 50 cm, o mesmo fundo dos trechos 19/50 (fundo alinhado);
- pórtico (Modelo IV): a barra fica no centroide da seção retangular, h/2 abaixo do topo do trecho: no trecho com
  DFS 20 e h = 30, a 0,20 + 0,15 = 0,35 m abaixo da cota da planta; no trecho 19/50 sem DFS, a 0,25 m;
- 3D: prisma do S1 de cota − 0,50 a cota − 0,20; dos outros, de cota − 0,50 a cota;
- planta: o S1 escreve «19/30» com o desnível −20 cm (topo abaixo: negativo, como a fôrma do TQS «-20»);
- fôrma do TQS: a etiqueta «-20» da V209 confere (desnível do trecho), sem diferença.
"""
from __future__ import annotations

import pytest

from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

from test_grelha_pavimento import _pilar

FATOR = 9.80665
LDF_V209 = ("GEOMETRIA\n"
            " 20 17.768376, 1725.991179\n 10 151.280039, 1725.991179\n 21 279.751901, 1725.991179\n"
            " 22 615.183353, 1725.991179\n 23 1057.856924, 1725.991179\n"
            "  V209 EIXO   20 N   10 N   21 N   22 N   23 N\nFIM\n"
            "DIMENSOES\n  V209 S1 19.0/30.0 DFS 20.00 S2 19.0/50.0 S3 19.0/50.0 S4 19.0/50.0 -\nFIM\n")


def _v209():
    e, avisos = edificio_de_ldf("GA", [PlantaTQS("02-TERREO", "Tipo", 3.0, 3.0, ler_ldf(LDF_V209, FATOR))], 25.0)
    (v,) = e.pavimentos[0].vigas
    return e, v, avisos


def test_v209_importada_guarda_o_desnivel_do_s1():
    _e, v, avisos = _v209()
    assert (v.nome, v.b, v.h, v.dfs, v.dfs_fim) == ("V209", 0.19, 0.50, 0.0, None)
    assert v.secoes_trecho == [{"trecho": 0, "b": 0.19, "h": 0.30, "dfs": pytest.approx(0.20)}]
    assert not any("desnível" in a for a in avisos)                 # antes: aviso «fica 0 cm na viga inteira»
    assert el.validar_viga(v, "v") == []
    assert el.tem_desnivel_por_trecho(v)
    assert [el.dfs_do_trecho(v, i) for i in range(4)] == [pytest.approx(0.20), 0.0, 0.0, 0.0]
    (s0, b0, h0, d0), (s1, b1, h1, d1) = el.trechos_ao_longo(v)
    assert (s0, b0, h0, d0) == (0.0, 0.19, 0.30, pytest.approx(0.20))
    assert (s1, b1, h1, d1) == (pytest.approx(1.335116, abs=1e-5), 0.19, 0.50, 0.0)
    # fundo alinhado: 0,20 + 0,30 = 0,00 + 0,50
    assert d0 + h0 == pytest.approx(d1 + h1)


def test_sem_desnivel_por_trecho_nada_muda():
    v = el.Viga("V1", b=0.19, h=0.50, dfs=0.10, pontos=[(0.0, 0.0), (3.0, 0.0), (6.0, 0.0)],
                secoes_trecho=[{"trecho": 1, "b": 0.19, "h": 0.30}])
    assert not el.tem_desnivel_por_trecho(v)
    assert el.trechos_ao_longo(v) == [(0.0, 0.19, 0.50, 0.10), (3.0, 0.19, 0.30, 0.10)]
    assert [s for s, *_r in el.trechos_ao_longo(v)] == [s for s, *_r in el.secoes_ao_longo(v)]


def test_desnivel_do_trecho_invalido_ou_com_rampa_e_erro():
    v = el.Viga("V1", b=0.19, h=0.50, pontos=[(0.0, 0.0), (3.0, 0.0), (6.0, 0.0)],
                secoes_trecho=[{"trecho": 1, "b": 0.19, "h": 0.30, "dfs": float("nan")}])
    assert any("desnível do topo inválido" in p.mensagem for p in el.validar_viga(v, "v"))
    v.secoes_trecho[0]["dfs"], v.dfs_fim = 0.20, 0.40
    assert any("viga inclinada" in p.mensagem for p in el.validar_viga(v, "v"))


def _caso_portico(dfs_trecho):
    """V1 20/50 de (0; 0) a (9; 0) sobre P1, P2, P3 (x = 0, 5, 9); trecho 2 (5 → 9) com 20/30 e o DFS dado."""
    ed = Edificio("D798", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                     Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed], criterios=[Criterio("portico_viga_no_plano_do_piso", 0.0, "edifício", ed.id)])  # D-1662: centroide
    fund, ter = ed.pavimentos
    for i, x in enumerate((0.0, 5.0, 9.0), start=1):
        _pilar(ed, f"P{i}", x, 0.0, fund, fund)
    t = {"trecho": 1, "b": 0.20, "h": 0.30} | ({} if dfs_trecho is None else {"dfs": dfs_trecho})
    v = el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0), (9.0, 0.0)], sem_peso_proprio=True,
                secoes_trecho=[t])
    ter.vigas.append(v)
    return proj, ed, ter, v


def _z_das_barras(proj, ed, v):
    from estructo.analitico import portico
    s = portico.gerar(proj, ed)
    offs = {o.id: o for o in s.offsets}
    saida = {}
    for b in s.barras:
        if b.tipo == "portico" and any(o.elemento_id == v.id for o in b.origem):
            intervalo = b.origem[0].intervalo
            saida[intervalo] = {round(offs[o].ponto_fisico[2], 6) for o in (b.offset_i, b.offset_j)}
    return saida


def test_portico_barra_no_centroide_abaixo_do_topo_do_trecho():
    """Com o critério `portico_vigas_com_dfs` = 1 (desde a D-1555 o padrão é a barra na planta, como o TQS)."""
    proj, ed, _t, v = _caso_portico(0.20)
    proj.criterios.append(Criterio("portico_vigas_com_dfs", 1.0, "edifício", ed.id))
    z = _z_das_barras(proj, ed, v)
    assert z[(0.0, 5.0)] == {round(3.0 - 0.25, 6)}
    assert z[(5.0, 9.0)] == {round(3.0 - 0.20 - 0.15, 6)}


def test_portico_sem_dfs_do_trecho_fica_como_antes():
    proj, ed, _t, v = _caso_portico(None)
    z = _z_das_barras(proj, ed, v)
    assert z[(5.0, 9.0)] == {round(3.0 - 0.15, 6)}               # topo alinhado (D-411)


def test_3d_prisma_do_trecho_com_o_topo_dele():
    from estructo.geometria import solidos
    e, v, _a = _v209()
    pav = e.pavimentos[0]
    prismas = solidos.solidos_da_viga(e, v, pav.id)
    cota = next(i.cota for i in e.instancias() if i.pavimento_id == pav.id)
    assert [(round(p.z0 - cota, 6), round(p.z1 - cota, 6)) for p in prismas] == \
        [(-0.50, -0.20), (-0.50, 0.0), (-0.50, 0.0), (-0.50, 0.0)]


def test_planta_escreve_o_desnivel_do_trecho():
    from estructo import planta as pl
    e, v, _a = _v209()
    pav = e.pavimentos[0]
    (f,) = [x for x in pl.figuras_da_planta(e, pav.id) if x.tipo == "Viga"]
    assert f.rotulo == "V209 19/50" and f.desnivel is None
    ((pos, _ang, _anc, texto, desnivel, abaixo),) = f.dimensoes_trecho
    assert texto == "19/30" and desnivel == pytest.approx(-0.20)
    # o S1 é o trecho do título («V209 19/50» no início): a seção do trecho vai sob a face de baixo (y = 17,26 − 0,095)
    assert abaixo and pos[1] == pytest.approx(17.25991179 - 0.095)


def test_forma_do_tqs_confere_o_desnivel_do_trecho():
    from estructo.tqs import formas_dxf
    _e, v, _a = _v209()
    assert formas_dxf._desniveis_da_viga(v) == {0, -20}


def test_detalhe_recebe_o_degrau_do_topo():
    """T.4f2 (29/11/2026): o degrau vai para a entrada da viga (`VigaEntrada.desniveis`) e o detalhe o desenha; o aviso
    antigo («o detalhe desenha o topo alinhado») sai. Oráculo do degrau em test_d798_degrau_detalhe.py."""
    from estructo.vigas import entrada as en
    proj, ed, ter, v = _caso_portico(0.20)
    ent = en.entrada_da_viga(ed, ter.id, v.id)
    assert not any("desnível do topo por trecho" in a for a in ent.avisos)
    assert [d for _s, _a, d in ent.degraus] == [pytest.approx(0.20)] and ent.desnivel(7.0) == pytest.approx(0.20)
    proj, ed, ter, v = _caso_portico(None)
    assert en.entrada_da_viga(ed, ter.id, v.id).desniveis == ()


def test_ida_ao_tqs_leva_os_trechos_e_avisa():
    """T.4f2: a ida leva b, h e DFS de cada trecho (cm) na chave «trechos». Desde a PB.5 (06/12/2026) a montagem os
    lança pela API do TQS (`tests/test_tqs_ponte_pb5.py`): sem aviso de alterar à mão."""
    from estructo.tqs import ida
    proj, ed, ter, v = _caso_portico(0.20)
    avisos: list[str] = []
    dados = ida._planta(ed, ter, {}, avisos)
    (viga,) = dados["vigas"]
    assert viga["trechos"] == [{"trecho": 0, "b": 20.0, "h": 50.0, "dfs": 0.0},
                               {"trecho": 1, "b": 20.0, "h": 30.0, "dfs": 20.0}]
    assert not any("V1: seção/desnível por trecho" in a for a in avisos)
    proj, ed, ter, v = _caso_portico(None)
    ter.vigas[0].secoes_trecho = []
    avisos = []
    assert "trechos" not in ida._planta(ed, ter, {}, avisos)["vigas"][0] and avisos == []
