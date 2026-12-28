"""MET.14i: ligação rígida com chapas de mesa, tampa do pilar (Fit haunch, 51) e reforço da alma (D-3352, D-3353). Oráculos à mão nas docstrings: equilíbrio da
junta sobreposta, momento em torno do parafuso e da solda, cortante no painel da alma do pilar e a perna máxima de 6.2.6.2.2."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ligacao_guardada as lgd
from estructo.aco import ligacao_livres as liv
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_mesas as ms
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.aco import secoes as se

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
X, Y, Z = np.eye(3)
VIGA, PILAR = "W 310 × 38,7", "HP 250 × 62,0"


def _b(perfil: str, nome: str = "Viga") -> lt.Barra:
    return lt.Barra(nome, se.secao(perfil), ACO)


def _p(como: str = ms.SOLDADAS, tampa: bool = False, m: float = 50.0, v: float = -40.0) -> lt.Parametros:
    p = ms.sugerir(_b(VIGA), _b(PILAR, "Pilar"), como=como, tampa=tampa)
    p.casos = {"A": (0.0, 0.0, v, 0.0, m, 0.0)}
    return p


def _calcular(p: lt.Parametros) -> lm.Resultado:
    g = lt.montar(p)
    g.flambagem = 0
    return lm.calcular(g, rigidez=False)


def _reacao(r: lm.Resultado, em: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    q = r.casos[0].reacoes.reshape(-1, 6)
    return q[:, :3].sum(axis=0), (np.cross(r.nos - em, q[:, :3]) + q[:, 3:]).sum(axis=0)


def _junta(n: float, nas_bordas: bool = True) -> lm.Ligacao:
    """Uma chapa de 100 × 12,5 mm deitada na de 200 × 12,5 mm, com filetes de 100 mm nos dois lados e puxada por `n`."""
    t = 0.0125
    faixa = lambda x0, x1, b, z: lt._faixa(np.array([x0, -b, z]), np.array([x1, -b, z]), 2 * b * Y)  # noqa: E731
    g = lm.Ligacao(casos=["A"], elemento=0.02, flambagem=0)
    g.pecas = [lm.Peca("Larga", [faixa(-0.15, 0.15, 0.1, 0.0)], t, ACO, barra="Larga"), lm.Peca("Estreita", [faixa(0.0, 0.4, 0.05, t)], t, ACO, barra="Estreita")]
    g.contatos = [("Larga", "Estreita")]
    for k, txt in ((-1, "esq."), (1, "dir.")):
        g.soldas.append(lm.Solda(txt, "Estreita", "Larga", np.array([0.02, k * 0.05, t]), np.array([0.12, k * 0.05, t]), k * Y, 5.0))
    g.extremos = [lm.Extremo("Larga", -0.15 * X, np.diag([-1.0, -1.0, 1.0]), True),
                  lm.Extremo("Estreita", np.array([0.4, 0.0, t]), np.eye(3), False, np.array([0.4, 0.0, t]), {"A": (n, 0.0, 0.0, 0.0, 0.0, 0.0)},
                             guia=(False, True, True, True, True, True))]
    return g


def test_filetes_de_chapas_sobrepostas_levam_a_metade_cada_um():
    """100 kN em dois cordões iguais de 100 mm: 50 kN em cada um e, no comprimento de média igual ao cordão inteiro, 50 kN a zero grau. O cordão sai da face da
    chapa larga, com o diedro de 90°, e a perna vai no máximo até 12,5 − 1,5 = 11,0 mm (6.2.6.2.2)."""
    g = _junta(100.0)
    g.media_solda = 0.1
    c = lm.canto(g, g.soldas[1])
    assert lm.de_borda(g, g.soldas[1]) and c.diedro == 90.0
    assert c.fora == pytest.approx(Z) and c.sai == pytest.approx(Z) and c.ao_lado == pytest.approx(Y)
    r = lm.calcular(g, rigidez=False)
    for s in r.casos[0].soldas.values():
        assert s.forca == pytest.approx(50.0, rel=0.02) and s.trecho == pytest.approx(100.0)
    limite = [v.conferencia for v in r.verificacoes if v.conferencia.item == "6.2.6.2.2"]
    assert len(limite) == 2 and all(x.rd == pytest.approx(11.0) and x.sd == pytest.approx(5 * math.sqrt(2)) for x in limite)


def test_perna_maior_que_a_borda_reprova():
    assert not lig.perna_maxima(12.0, 12.5).ok and lig.perna_maxima(11.0, 12.5).ok and lig.perna_maxima(6.0, 6.0).ok


def test_parafusos_das_mesas_e_da_alma_equilibram_o_momento():
    """Corte na folga entre a viga e o pilar: as forças no plano dos parafusos dão, em torno da face do pilar, os 50 kN·m menos o que as duas chapas de mesa levam na
    flexão delas mesmas, que chega à viga por contato e tração nos parafusos. Parte dela é só a da força da mesa, que passa do meio da chapa para o plano de
    corte (144 · 0,0125/2 = 0,9 kN·m em cada); o limite tomado é o momento plástico, 165 · 12,5²/4 · 345/1,1 = 2,02 kN·m em cada uma. As mesas levam
    a maior parte: 50/0,310 = 161 kN por mesa no máximo, 26,9 em cada um dos seis parafusos."""
    r = _calcular(_p(ms.PARAFUSADAS))
    g, c = r.ligacao, r.casos[0]
    assert c.fator == 1.0
    face, soma, por_mesa = g.peca("Chapa de mesa superior").poligonos[0][:, 0].min() * X, np.zeros(3), {}
    momento = 0.0
    for b in g.parafusos:
        q = next(n for n in b.pecas if n.startswith("Viga"))
        f = c.parafusos[b.nome].no_furo[q]
        soma += f
        plano = g.peca(q).projetar(b.centro, b.eixo)
        plano = plano + (np.sign(plano[2]) * g.peca(q).t / 2 * Z if "mesa" in q else 0)                     # no plano de corte entre a mesa e a chapa
        momento += float(np.cross(plano - face, f)[1])
        por_mesa.setdefault(q, []).append(float(np.linalg.norm(f)))
    assert 50.0 - 2 * 2.02 < abs(momento) < 50.0
    assert abs(soma[0]) < 1.0 and max(abs(np.mean(por_mesa[f"Viga mesa {k}"]) - 26.9) for k in ("superior", "inferior")) < 0.15 * 26.9
    f, m = _reacao(r, face)
    assert f == pytest.approx([0, 0, 40.0], abs=0.05) and abs(m[1]) == pytest.approx(50.0, rel=0.01)


def test_soldas_da_chapa_na_viga_levam_a_forca_da_mesa():
    """Momento puro de 50 kN·m: a chapa leva no máximo 50/0,310 = 161 kN, e a chapa simples, o resto. Na inferior, mais larga que a mesa, só os dois cordões laterais:
    entre 40 e 81 kN em cada um; os dois são iguais, por simetria a menos da chapa da alma, que está de um lado."""
    p = _p(ms.SOLDADAS, v=0.0)
    g = lt.montar(p)
    g.flambagem, g.media_solda = 0, 0.5                     # a média no cordão inteiro dá a força toda dele
    for s in g.soldas:
        s.media = 0.5
    r = lm.calcular(g, rigidez=False)
    f = r.casos[0].soldas
    lados = [f[f"Chapa de mesa inferior, na viga, {k}"].forca for k in ("esquerda", "direita")]
    assert 0.85 * 161 < sum(lados) < 1.01 * 161 and lados[0] == pytest.approx(lados[1], rel=0.05)
    assert {s.de for s in g.soldas if s.nome.startswith("Chapa de mesa inferior, na viga")} == {"Viga mesa inferior"}
    assert {s.de for s in g.soldas if s.nome.startswith("Chapa de mesa superior, na viga")} == {"Chapa de mesa superior"}


def test_enrijecedores_na_altura_das_chapas():
    """h/2 + t/2 = 155 + 6,25 = 161,25 mm; com as mesas soldadas direto, h/2 − tf/2 = 155 − 4,85 = 150,15 mm."""
    for como, z in ((ms.SOLDADAS, 0.16125), (ms.PARAFUSADAS, 0.16125), (ms.DIRETAS, 0.15015)):
        g = lt.montar(_p(como))
        zs = {round(float(q.poligonos[0][0][2]), 5) for q in g.pecas if q.nome.startswith("Enrijecedor")}
        assert zs == {z, -z}


def test_tampa_do_pilar_leva_a_mesa_de_cima():
    """Fit haunch (51): o pilar acaba na tampa, rente ao topo da viga, e só a chapa parafusada nela segura a mesa tracionada. Momento puro de 50 kN·m: seis parafusos
    com no máximo 50/0,310/6 = 26,9 kN cada. O pilar, preso embaixo e livre em cima, reage com os mesmos 50 kN·m."""
    p = _p(ms.SOLDADAS, tampa=True, v=0.0)
    r = _calcular(p)
    g, c = r.ligacao, r.casos[0]
    tampa, chapa, h = g.peca("Tampa do pilar"), g.peca("Chapa de mesa superior"), p.viga.secao.h / 2
    assert tampa.poligonos[0][0][2] + tampa.t / 2 == pytest.approx(h) and chapa.poligonos[0][0][2] - chapa.t / 2 == pytest.approx(h)
    assert max(q[:, 2].max() for x in g.pecas if x.barra == "Pilar" for q in x.poligonos) == pytest.approx(h - tampa.t)
    assert sum(x.preso for x in g.extremos) == 1
    na_tampa = [c.parafusos[b.nome].corte for b in g.parafusos if "Tampa do pilar" in b.pecas]
    assert c.fator == 1.0 and len(na_tampa) == 6 and 0.8 * 161 < sum(na_tampa) < 1.03 * 161
    f, m = _reacao(r, 0 * X)
    assert np.abs(f).max() < 0.05 and abs(m[1]) == pytest.approx(50.0, rel=0.01)


@pytest.mark.parametrize("lados", [1, 2])
def test_reforco_divide_o_cortante_do_painel(lados):
    """O cortante do painel reparte-se pelas espessuras: a alma do HP 250 × 62,0, de 10,5 mm, com um reforço de 9,5 mm fica com 10,5/20 = 0,525 do que levava e, com dois,
    10,5/29,5 = 0,356. A parte que segue pelas mesas do pilar e a solda, que não é rígida, dão alguns pontos a mais."""
    tensao = {}
    for n in (0, lados):
        p = lt.sugerir(lt.SOLDADA, _b(VIGA), _b(PILAR, "Pilar"))
        p.casos, p.reforco_pilar, p.reforco_pilar_lados = {"A": (0.0, 0.0, 0.0, 0.0, 40.0, 0.0)}, 9.5 if n else 0.0, max(n, 1)
        r = _calcular(p)
        meio = r.nos[r.quads].mean(axis=1)
        alma = next(i for i, q in enumerate(r.ligacao.pecas) if q.nome == "Pilar alma")
        tensao[n] = float(r.casos[0].von_mises[(r.peca_do_elemento == alma) & (np.abs(meio[:, 2]) < 0.08) & (np.abs(meio[:, 0]) < 0.06)].mean())
    ideal = 10.5 / (10.5 + 9.5 * lados)
    assert ideal - 0.05 < tensao[lados] / tensao[0] < ideal + 0.15


def test_onde_o_reforco_se_encaixa():
    """Entre os enrijecedores: ±(150,15 − t/2 − 2·perna − 5). Sem eles, 150 mm além do meio das mesas. Com outra viga mais baixa, uma chapa em cada intervalo."""
    p = lt.sugerir(lt.SOLDADA, _b(VIGA), _b(PILAR, "Pilar"))
    p.casos, p.reforco_pilar = {"A": (0.0, 0.0, 0.0, 0.0, 40.0, 0.0)}, 9.5
    zs = lambda p: [(round(1000 * q.poligonos[0][:, 2].min(), 2), round(1000 * q.poligonos[0][:, 2].max(), 2)) for q in lt.montar(p).pecas if q.nome.startswith("Reforço")]
    z = 150.15 - p.enrijecedores / 2 - 2 * p.solda_alma * math.sqrt(2) - 5
    assert zs(p) == [pytest.approx((-z, z), abs=0.02)]
    assert zs(replace(p, reforco_pilar_lados=2)) == [pytest.approx((-z, z), abs=0.02)] * 2
    assert zs(replace(p, enrijecedores=0.0)) == [pytest.approx((-300.15, 300.15), abs=0.02)]
    baixa = lt.sugerir_outra(p, _b("W 200 × 26,6"), 0.0)
    assert baixa.outra.enrijecedores and len(zs(baixa)) == 2


def test_vigas_dos_dois_lados_com_chapas_de_mesa():
    """Momentos iguais nas duas vigas: o pilar não recebe momento nem força horizontal."""
    p = lt.sugerir_outra(_p(ms.SOLDADAS, v=0.0))
    p.outra.casos = {"A": p.casos["A"]}
    r = _calcular(p)
    f, m = _reacao(r, 0 * X)
    assert r.casos[0].fator == 1.0 and np.abs(f).max() < 0.05 and abs(m[1]) < 0.05


@pytest.mark.parametrize("muda, texto", [
    (lambda p: setattr(p, "folga", 5.0), "folga entre a viga e o pilar"),
    (lambda p: setattr(p.mesas, "largura_sup", 160.0), "quase a largura da mesa"),
    (lambda p: setattr(p.mesas, "comprimento", 30.0), "curta demais"),
    (lambda p: setattr(p, "mesas", None), "como as mesas da viga"),
    (lambda p: (setattr(p, "reforco_pilar", 9.5), setattr(p, "apoio", lt.ALMA)), "não se faz com o apoio"),
    (lambda p: (setattr(p, "outra", lt.sugerir_outra(p).outra), setattr(p.mesas, "tampa", 12.5)), "lugar da viga do outro lado"),
    (lambda p: (setattr(p.mesas, "tampa", 12.5), setattr(p.mesas, "furos_tampa", lt.Furacao())), "não tem parafusos na tampa"),
    (lambda p: (setattr(p, "mesas", lt.sugerir(lt.CHAPAS_DE_MESA, p.viga, p.pilar, mesas=ms.Mesas(tampa=1.0)).mesas), setattr(p.mesas, "tampa", 50.0), setattr(p, "altura_chapa", 260.0)), "bate na tampa"),
    (lambda p: (setattr(p, "reforco_pilar", 9.5), p.livres.append(liv.Enrijecedor("Pilar", 0.0, 0.0))), "não recebe cortes nem enrijecedores livres"),
    (lambda p: (setattr(p, "reforco_pilar", 9.5), p.cortes.append(liv.Corte("Pilar alma"))), "não recebe cortes nem enrijecedores livres"),
])
def test_o_que_nao_monta_diz_o_motivo(muda, texto):
    p = _p(ms.SOLDADAS)
    muda(p)
    with pytest.raises(lm.LigacaoInvalida, match=texto):
        lt.montar(p)


def test_guardar_e_ler():
    p = _p(ms.PARAFUSADAS, tampa=True)
    p.reforco_pilar, p.reforco_pilar_lados = 8.0, 2
    q = lgd.ler(lgd.guardar(p))
    assert q.mesas == p.mesas and q.furos_mesa == p.furos_mesa and (q.reforco_pilar, q.reforco_pilar_lados) == (8.0, 2)
    assert [b.nome for b in lt.montar(q).parafusos] == [b.nome for b in lt.montar(p).parafusos]


@pytest.mark.parametrize("como", list(ms.COMO))
@pytest.mark.parametrize("viga", ["W 200 × 26,6", "W 250 × 32,7", "W 530 × 85,0"])
def test_tampa_sugerida_monta_em_mesa_estreita_e_larga(viga, como):
    """Os furos da tampa pedem uma chapa quase da largura da mesa, que não deixa lugar para o cordão: ela passa a mais larga que a mesa."""
    p = lt.sugerir(lt.CHAPAS_DE_MESA, _b(viga), _b(PILAR, "Pilar"), mesas=ms.Mesas(como, tampa=1.0))
    p.casos = {"A": (0.0, 0.0, 0.0, 0.0, 40.0, 0.0)}
    assert all(v.conferencia.ok for v in lm._disposicao(lt.montar(p)))


@pytest.mark.parametrize("viga, pilar", [("W 250 × 17,9", "W 360 × 122,0"), ("W 200 × 26,6", "W 250 × 89,0"), ("W 310 × 21,0", "W 360 × 122,0")])
def test_tampa_grossa_sugerida_deixa_lugar_para_a_chapa_simples(viga, pilar):
    """A tampa acompanha a mesa do pilar; numa viga baixa, a chapa simples perde filas até acabar abaixo dela. Os cordões do pilar cumprem a perna mínima."""
    p = lt.sugerir(lt.CHAPAS_DE_MESA, _b(viga), _b(pilar, "Pilar"), mesas=ms.Mesas(ms.SOLDADAS, tampa=1.0))
    p.casos = {"A": (0.0, 0.0, 0.0, 0.0, 10.0, 0.0)}
    assert p.furos.posicoes and all(v.conferencia.ok for v in lm._disposicao(lt.montar(p)))


def test_reforco_convive_com_enrijecedor_livre_na_viga():
    p = _p(ms.SOLDADAS)
    p.reforco_pilar = 9.5
    p.livres.append(liv.Enrijecedor("Viga", 200.0, 200.0))
    assert any(q.nome.startswith("Reforço") for q in lt.montar(p).pecas)


def test_folga_maior_leva_furos_e_chapas():
    """De 10 para 15 mm: tudo o que conta da face do pilar anda 5 mm e as distâncias à ponta da viga não mudam."""
    p = _p(ms.PARAFUSADAS)
    q = ms.com_folga(p, p.folga + 5)
    for f in ("furos", "furos_mesa"):
        assert getattr(q, f).posicoes == [(x + 5, y) for x, y in getattr(p, f).posicoes]
    assert (q.largura_chapa, q.mesas.comprimento) == (p.largura_chapa + 5, p.mesas.comprimento + 5)
    lt.montar(q)
