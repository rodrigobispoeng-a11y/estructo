"""MET.29t: diagonais e montantes em tubo no banzo de duas cantoneiras ou de dois U: a chapa fica entre os dois perfis, parafusada neles, e os tubos entram rasgados e
soldados nela (D-4421). O 3D se confere contra a geometria da análise (`conferir`, da MET.29j); as forças, por equilíbrio."""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_ligacao_metalica_desenho import textos
from test_ligacoes_do_projeto_met29 import importar, macro
from test_no_de_trelica_duas_pecas_met29j import BANZO, conferir, em_banzo, leitura, tesoura
from test_no_de_trelica_no_3d_met29h import aprovada, com_pilar, nos, trocar

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import ligacoes_modelo as lgm

TC, TQ = "TC 48,30 × 3,00", "TQ 50 × 2,00"
L3, U6 = 'L 3" × 1/4"', 'U 6" × 12,20'


def no(banzo: str = L3, perfil: str = "TC 73,00 × 3,75", angulos=(45.0, -45.0), forcas=(60.0, -60.0), **campos) -> lt.Parametros:
    p = lt.sugerir(lt.TRELICA, None, gd.barra("Banzo", banzo, "ASTM A36"),
                   diagonais=[lt.Diagonal(gd.barra(f"D{k + 1}", perfil, "ASTM A36"), a, pecas=1) for k, a in enumerate(angulos)])
    p.t_chapa, p.casos = 8.0, {"ELU 1": tuple(forcas)}
    for k, v in campos.items():
        assert hasattr(p, k)
        setattr(p, k, v)
    return p


# --- a conta --------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("banzo", (L3, U6))
def test_a_forca_passa_do_tubo_ao_banzo_pelos_parafusos(banzo):
    """Um montante só, perpendicular ao banzo, puxado com 60 kN. Por simetria todos os parafusos recebem o mesmo sinal, e os dois planos de corte de cada um somam a
    força toda; os quatro cordões do tubo também a levam inteira."""
    p = no(banzo, angulos=(0.0,), forcas=(60.0,))
    g = lt.montar(p)
    assert len(g.parafusos) == 4 and all(len(b.pecas) == 3 and b.pecas[1] == lt.CHAPA_DE_NO for b in g.parafusos)
    assert len(g.soldas) == 4 and {s.na for s in g.soldas} == {lt.CHAPA_DE_NO}
    r = lm.calcular(g, rigidez=False)
    [c] = r.casos
    assert 2 * sum(q.corte for q in c.parafusos.values()) == pytest.approx(60.0, rel=0.02)
    assert r.ok and {lm.PAREDE_DO_TUBO, lm.SECAO_RASGADA, lm.RASGAMENTO} <= {v.conferencia.titulo for v in r.verificacoes}


def test_medidas_sugeridas():
    """L 3" (76,2 mm) aceita M20 (3/4"): quatro parafusos numa fila. No U 6" são duas filas de dois quando a alma leva duas, ou quatro numa só. Os tubos não contam
    para o diâmetro: com o TC 48,3 é o mesmo parafuso. A chapa passa 15 mm de cada lado do tubo, para o filete caber."""
    for perfil in ("TC 73,00 × 3,75", TC):
        p = no(perfil=perfil)
        assert p.furos.d == 19.05 and p.n_banzo * len(lt.filas_do_banzo(p)) == 4
    p = no(U6)
    assert p.n_banzo * len(lt.filas_do_banzo(p)) == 4
    p = no(angulos=(0.0,), forcas=(60.0,), passo_chapa=0.0)
    fora = [q for q in lt.cantos_da_chapa(p) if q[0] > 100.0]
    assert max(z for _x, z in fora) - min(z for _x, z in fora) == pytest.approx(73.0 + 2 * 15.0)


def test_tubo_e_cantoneira_no_mesmo_no_do_banzo_duplo_segue_fora():
    p = no()
    p.diagonais[1] = lt.Diagonal(gd.barra("D2", 'L 2" × 3/16"', "ASTM A36"), -45.0)
    with pytest.raises(lm.LigacaoInvalida, match="mistura tubos"):
        lt.montar(p)


def test_ajuste_mexe_nos_parafusos_do_banzo_e_no_comprimento_soldado():
    """Dois tubos a ±45° com 100 e −100 kN: 141 kN ao longo do banzo, mais do que aguentam dois parafusos de 1/2" em corte duplo (2·2·0,4·127·825/1,35 = 124 kN).
    O ajuste não acrescenta parafusos: engrossa os que há (D-3264)."""
    p = no(perfil="TC 88,90 × 4,75", forcas=(100.0, -100.0), n_banzo=2, cobre=40.0)
    p.furos.d = 12.7
    antes = lm.calcular(lt.montar(p), rigidez=False)
    assert not antes.ok
    r = aj.ajustar(p, 5.0, 5.0)
    assert r.ok, r.motivo
    q = r.parametros
    assert q.n_banzo == 2 and q.furos.d > 12.7 and q.cobre > 40.0 and q.pilar.secao.nome == p.pilar.secao.nome


# --- a lista e o 3D ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("perfil", (TC, TQ))
def test_a_tesoura_de_banzo_duplo_e_alma_em_tubo(perfil):
    """Os 13 nós em que o banzo passa inteiro e a cumeeira, os mesmos da tesoura toda de cantoneiras."""
    g = tesoura(diagonal=perfil, montante=perfil)
    todos = em_banzo(g)
    assert len(todos) == 14 and all(x.entre_as_duas == 8.0 and x.perfis == (f"{BANZO} e {perfil}" if x.banzo_acaba else perfil, BANZO) for x in todos)
    feitas = []
    for x in todos:
        if not any(x.pecas == tuple(q.pecas) for y in feitas for q in y.lugares):
            feitas.append(aprovada(g, lj.nova(leitura(g), [y for y in todos if y.iguais == x.iguais])))
    r = importar(g)
    assert not r.fora and r.lugares == 14
    for x in feitas:
        x = next(y for y in g.e.ligacoes_projeto if y.id == x.id)
        y0 = gd.ler(x.entrada)
        for k in range(len(x.lugares)):
            m = conferir(g, x, k)
            assert m.parametros["prender"] == lgm.NO_BANZO_DUPLO and set(m.criadas) >= {"CH", "PB", "SB"} and "S" not in m.criadas
            assert len(m.rasgos) == 2 * len(x.lugares[k].pecas[1 + y0.banzo_acaba:])                   # as duas paredes de cada tubo
            na_conta = [q.rasgo for q in lt.montar(gd.ler(x.entrada)).tubos]
            no_3d = [1000 * math.dist(a, z) for _i, a, z, *_ in m.rasgos[::2]]
            assert no_3d == pytest.approx(na_conta, abs=0.1) and min(no_3d) >= 85.0          # 75 soldados e 10 de folga; mais, onde outra barra alonga a chapa
            assert next(s for s in g.e.soldas_metalicas if s.id == m.criadas["SB"]).perna == pytest.approx(6.0)
        assert il.situacao(g.e, x).nome == il.NO_3D


def test_a_ponta_do_banzo_se_confere_com_a_chapa():
    """Primeiro nó do banzo inferior, com um montante e uma diagonal a 18° do banzo. Do lado do montante mandam os quatro furos de passo 57,15 mm: (2·38 + 3·57,15)/2 = 124, ou 125 mm
    em medida redonda. Do lado da diagonal a chapa ainda está entre as cantoneiras a uns 270 mm do nó. Ela não passa da ponta do banzo (D-3268)."""
    for lado, ponta, cabe in (("fim", 0.130, True), ("fim", 0.115, False), ("inicio", 0.280, True), ("inicio", 0.250, False)):
        g = tesoura(diagonal=TC, montante=TC)
        x = next(x for x in em_banzo(g) if len(x.barras) == 2 and x.barras[1].angulo == 0.0)
        b = next(b for b in g.e.barras_metalicas if b.id == x.pecas[0])
        d = np.array(b.fim) - np.array(b.inicio)
        setattr(b, lado, tuple(np.array(x.ponto) + (ponta if lado == "fim" else -ponta) * d / np.linalg.norm(d)))
        y = next(y for y in lp.lugares(g.e) if y.pecas == x.pecas)
        assert (y.no == lp.lgp.TRELICA) is cabe and ("passaria da ponta" in y.motivo) is not cabe


def test_tubo_na_ponta_da_alma_do_banzo_t():
    p = lt.sugerir(lt.TRELICA, None, lt.Barra("Banzo", secoes.secao_t(0.2, 0.15, 0.0095, 0.0063), lm.Aco("A572", 345.0, 450.0)),
                   diagonais=[lt.Diagonal(gd.barra(f"D{k}", TC, "ASTM A36"), a, pecas=1) for k, a in ((1, 45.0), (2, -45.0))])
    p.casos = {"ELU 1": (30.0, -30.0)}
    g = lt.montar(p)
    assert len(g.tubos) == 2 and not g.parafusos
    assert lm.calcular(g, rigidez=False).ok


def test_a_mudanca_na_calculadora_chega_ao_3d():
    g = tesoura(diagonal=TC, montante=TC)
    x = aprovada(g, lj.nova(leitura(g), em_banzo(g)[:1]))
    importar(g)
    antes = macro(g, next(y for y in g.e.ligacoes_projeto if y.id == x.id)).id
    x = aprovada(g, trocar(x, cobre=100.0, n_banzo=6))
    assert not importar(g).fora
    m = conferir(g, next(y for y in g.e.ligacoes_projeto if y.id == x.id))
    assert m.id == antes and m.parametros["n_banzo"] == 6 and m.parametros["cobre"] == 100.0


def test_banzo_simples_nao_aceita_a_opcao_do_duplo():
    from estructo.geometria import ligacoes_metalicas as gl
    g = com_pilar(diagonal=TC)
    x = nos(g)[0]
    m = lgm.LigacaoMetalica("CN1", lgm.NO, list(x.pecas), parametros={**lgm.padroes(lgm.NO), "prender": lgm.NO_BANZO_DUPLO})
    with pytest.raises(lgm.LigacaoInvalida, match="não é de dois perfis"):
        gl.gerar(g.e, m)


# --- o detalhe e a calculadora ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("banzo", (L3, U6))
def test_o_detalhe_traz_os_furos_do_banzo_e_o_rasgo_dos_tubos(banzo):
    p = no(banzo)
    g = lt.montar(p)
    [folha] = [de.folha(g, q) for q in g.pecas if q.nome == lt.CHAPA_DE_NO]
    assert len(folha.banzo) == 4 and len(folha.tubos) == 2 and not folha.filas
    t = textos(de.documento(lm.calcular(g, rigidez=False), "LG1", de.perfis_dos(p)))
    assert "PONTA: D1 e D2" in t and any("Parafuso" in x for x in t) and any(x.startswith("FURAÇÃO") for x in t)
    assert t.count(f"{p.entre_furos:.0f}") >= (p.n_banzo - 1)                  # os furos cotados na chapa solta
    assert gd.guardar(gd.ler(gd.guardar(p))) == gd.guardar(p)


def test_na_calculadora(qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    c = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    p = no()
    p.solda_mesa, p.no_x = p.solda_alma, 54.8
    c.abrir_dados(p, 5.0, 5.0)
    assert gd.guardar(c.dados()) == gd.guardar(p)
    assert "parafusos" in c._itens and not c.n_banzo.isHidden() and not c.cobre.isHidden() and not c.ver_forcas.isHidden()  # noqa: SLF001
    c.calcular()
    assert c.resultado.ok and {"Parafusos", "Soldas"} <= {v.grupo for v in c.resultado.verificacoes}
    c.barras.cellWidget(0, 4).setCurrentText("2 L")
    assert c.cobre.isHidden() and not c.n_banzo.isHidden() and not lt.montar(c.dados()).tubos
