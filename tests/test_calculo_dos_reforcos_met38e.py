"""MET.38e: as chapas novas da placa de base e da chapa simples no cálculo. As contas à mão saem das medidas do catálogo Gerdau: W 200 × 46,1 (h 203, b 203, tw 7,2, tf 11),
W 410 × 38,8 (h 399, b 140, tw 6,4, tf 8,8), W 250 × 73,0 (h 253, b 254, tw 8,6, tf 14,2), W 310 × 38,7 (h 310)."""
import json
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_reforcos as rf
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as im
from estructo.aplicacoes import ligacao_metalica_desenho as ds
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from tests.test_mais_ligacoes_met38d import caixa, chapa, ligar

A572, A36 = "ASTM A572 Gr. 50", "ASTM A36"
RAIZ2 = math.sqrt(2)


def base(nervuras="", casos=(-300.0, 0.0, 0.0, 0.0, 0.0, 0.0), perfil="W 200 × 46,1", **campos) -> lt.Parametros:
    p = lt.sugerir(lt.BASE, None, gd.barra("Pilar", perfil, A572), reforcos=rf.Reforcos(nervuras))
    p.casos = {"1": tuple(casos)}
    for k, v in campos.items():
        setattr(p, k, v)
    return p


def simples(apoio=lt.VIGA, v=-80.0, desnivel=0.0, **escolhas) -> lt.Parametros:
    p = lt.sugerir(lt.CHAPA_SIMPLES, gd.barra("Viga", "W 310 × 38,7", A572), gd.barra("Apoio", "W 410 × 38,8" if apoio == lt.VIGA else "W 250 × 73,0", A572), apoio=apoio, desnivel=desnivel,
                   reforcos=rf.Reforcos(**escolhas))
    p.casos = {"1": (0.0, 0.0, v, 0.0, 0.0, 0.0)}
    return p


class Conta:
    """A análise, com a resultante que os cordões passam a uma peça: pelo trabalho num movimento rígido dela, sem usar as contas de solda do módulo."""

    def __init__(self, p: lt.Parametros, monkeypatch) -> None:
        guarda, forcas, original, dos_parafusos = [], [], lm._ligar, lm._forcas_parafusos  # noqa: SLF001
        monkeypatch.setattr(lm, "_ligar", lambda g, malha, areas: guarda.append((malha, original(g, malha, areas))) or guarda[-1][1])
        monkeypatch.setattr(lm, "_forcas_parafusos", lambda g, f, mapa: forcas.append(f.copy()) or dos_parafusos(g, f, mapa))      # a 1ª é a do fim da carga
        self.g = lt.montar(p)
        self.r = lm.calcular(self.g, None, False)
        monkeypatch.undo()
        self.malha, (self.L, self.mapa) = guarda[0]
        self.forca = forcas[0]
        self.caso = self.r.casos[0]

    def nos_da_peca(self, nome: str) -> set[int]:
        k = next(i for i, q in enumerate(self.g.pecas) if q.nome == nome)
        return set(np.unique(self.r.quads[self.r.peca_do_elemento == k]).tolist())

    def nos_cordoes(self, soldas, peca: str, polo=(0.0, 0.0, 0.0)) -> np.ndarray:
        """(6,) kN e kN·m, no `polo`, do que os cordões fazem na `peca`."""
        molas = sorted({m for s in soldas for est in self.mapa.soldas[s.nome] for m in est[0]})
        dela, f, saida = self.nos_da_peca(peca), self.forca, np.zeros(6)
        for m in molas:
            nos, b, _lei = self.L._itens[m]  # noqa: SLF001
            for k in range(6):
                e = np.eye(3)[k % 3]
                u = np.zeros((len(nos), 6))
                for j, no in enumerate(nos):
                    if int(no) in dela:
                        u[j] = np.r_[e, 0, 0, 0] if k < 3 else np.r_[np.cross(e, self.malha.nos[no] - polo), e]
                saida[k] -= float(f[m] @ (b @ u.ravel()))
        return saida


# --- a placa de base ------------------------------------------------------------------------------------------------------
def test_medidas_de_partida_das_nervuras_a_mao():
    """Chumbador de 3/4", a 40 mm da borda e da mesa (Tabela 18): placa de 2·(101,5 + 80) → 370 mm por 203 + 25 → 230 mm. Sobram 185 − 101,5 − 10 = 73 mm fora da
    mesa e 115 − 3,6 − 10 = 101 mm fora da alma. A altura é 1,5 · 101 = 151,5 → 160 mm, e a espessura, 101/15,84 = 6,4 → 9,5 mm, a mínima."""
    p = base(rf.NAS_DUAS)
    assert (p.placa_x, p.placa_y) == (370.0, 230.0)
    fora = {q.nome: 1000 * (np.ptp(q.poligonos[0], axis=0)) for q in lt.montar(p).pecas if q.nome.startswith(rf.NERVURA)}
    assert [round(float(max(v[:2]))) for v in fora.values()] == [73, 73, 101, 101] and {round(float(v[2])) for v in fora.values()} == {160}
    assert (p.reforcos.h_nervura, p.reforcos.t_nervura) == (160.0, 9.5)


@pytest.mark.parametrize("nervuras", [rf.NAS_MESAS, rf.NA_ALMA, rf.NAS_DUAS])
def test_equilibrio_das_nervuras(nervuras, monkeypatch):
    """O pé passa os 300 kN à placa pelos cordões dele e pelos das nervuras; e o que entra em cada nervura pelo pilar sai dela pela placa, em força e em momento."""
    c = Conta(base(nervuras), monkeypatch)
    na_placa = [s for s in c.g.soldas if s.na == "Placa de base"]
    assert c.nos_cordoes(na_placa, "Placa de base") == pytest.approx([0, 0, -300, 0, 0, 0], abs=1.0)
    das_nervuras = 0.0
    for q in (q for q in c.g.pecas if q.nome.startswith(rf.NERVURA)):
        assert c.nos_cordoes([s for s in c.g.soldas if s.de == q.nome], q.nome) == pytest.approx(np.zeros(6), abs=0.2)
        das_nervuras -= c.nos_cordoes([s for s in na_placa if s.de == q.nome], "Placa de base")[2]
    assert 15.0 < das_nervuras < 285.0                                                 # levam parte da carga, e não toda
    assert c.caso.base.compressao == pytest.approx(300.0, rel=1e-3)


def test_equilibrio_das_travessas(monkeypatch):
    c = Conta(base(rf.TRAVESSAS), monkeypatch)
    assert c.nos_cordoes([s for s in c.g.soldas if s.na == "Placa de base"], "Placa de base") == pytest.approx([0, 0, -300, 0, 0, 0], abs=1.0)
    for nome in (q.nome for q in c.g.pecas if q.nome.startswith(rf.TRAVESSA)):
        soldas = [s for s in c.g.soldas if nome in (s.de, s.na)]
        assert len(soldas) == 6 and c.nos_cordoes(soldas, nome) == pytest.approx(np.zeros(6), abs=0.2)


@pytest.mark.parametrize("nervuras", [rf.NAS_MESAS, rf.TRAVESSAS])
def test_as_nervuras_enrijecem_a_placa(nervuras):
    """Na mesma placa fina, com momento, a deformação dela cai e a pressão no concreto se espalha; ela não fica abaixo de N/A."""
    com = base(nervuras, (-300.0, 0.0, 0.0, 0.0, 40.0, 0.0), t_chapa=12.5)
    sem = base("", com.casos["1"], **{k: getattr(com, k) for k in ("t_chapa", "placa_x", "placa_y", "furos", "bloco_x", "bloco_y", "bloco_h")})
    da_placa, ponderada = [], []
    for p in (com, sem):
        r = lm.calcular(lt.montar(p), None, False)
        k = next(i for i, q in enumerate(r.ligacao.pecas) if q.nome == "Placa de base")
        da_placa.append(r.casos[0].deformacao[r.peca_do_elemento == k].max())
        ponderada.append(r.casos[0].base.ponderada)
    assert da_placa[0] < 0.8 * da_placa[1] and 300e3 / com.placa_x / com.placa_y < ponderada[0] < ponderada[1]


def test_cruz_leva_o_cortante_nas_duas_direcoes(monkeypatch):
    """Vz = 40 e Vy = 30 kN. bv = 120, en = 50, bh = 160, fck 25: VRd = 30,357 · 70 · 160/1000 = 340 kN em cada placa. Com fy = 345,
    t,min = √(2000·V·170/(160·313,64)): 16,46 mm com 40 kN e 14,26 mm com 30 kN."""
    p = base("", (-300.0, 30.0, 40.0, 0.0, 0.0, 0.0), cortante=bp.CHAVE, chave_cruz=True, argamassa=50.0, chave_altura=120.0, chave_largura=160.0, chave_t=19.0)
    r = lm.calcular(lt.montar(p), None, False)
    assert r.casos[0].base.na_chave == pytest.approx((40.0, 30.0), rel=2e-3) and r.casos[0].base.cortante == pytest.approx(50.0, rel=2e-3)
    das = {n: {v.conferencia.titulo: v.conferencia for v in r.verificacoes if v.elemento == n} for n in bp.CHAVES}
    for nome, v, tmin in zip(bp.CHAVES, (40.0, 30.0), (16.46, 14.26)):
        c = das[nome]
        assert c["Cortante no concreto"].sd == pytest.approx(v, rel=2e-3) and c["Cortante no concreto"].rd == pytest.approx(340.0, abs=0.1)
        assert c["Espessura mínima"].rd == pytest.approx(tmin, abs=0.03)
    b = r.casos[0].base
    x = {q.nome: q.centro for q in r.ligacao.base.chumbadores}
    # o cortante entra no meio do concreto comprimido, a (120 + 50)/2 = 85 mm da face de baixo: 3,4 kN·m e 2,55 kN·m
    for eixo, m in ((0, 3.4), (1, 2.55)):
        momento = sum(b.chumbadores[k][0] * x[k][eixo] for k in x) - b.compressao * b.centro[eixo]
        assert abs(momento) == pytest.approx(m, rel=0.01)


@pytest.mark.parametrize("campos, motivo", [
    ({"casos": (-100, 0, 0, 5, 0, 0), "chave_cruz": True}, "não leva a torção"), ({"casos": (-100, 5, 0, 0, 0, 0)}, "ponha-a em cruz"),
    ({"casos": (-100, 0, 5, 0, 0, 0), "chave_cruz": True, "chave_largura": 420.0, "placa_y": 430.0, "bloco_y": 900.0}, "em cruz é mais larga")])
def test_a_cruz_que_nao_serve_se_recusa(campos, motivo):
    with pytest.raises(lm.LigacaoInvalida, match=motivo):
        lt.montar(base("", cortante=bp.CHAVE, **campos) if "casos" not in campos else base("", campos.pop("casos"), cortante=bp.CHAVE, **campos))


@pytest.mark.parametrize("perfil", ["W 150 × 13,0", "W 310 × 97,0", "W 610 × 101,0"])
@pytest.mark.parametrize("nervuras", [k for k in rf.NERVURAS if k])
def test_as_medidas_sugeridas_montam_em_todo_pilar(perfil, nervuras):
    g = lt.montar(base(nervuras, perfil=perfil))
    lm.malhar(g)                                                                       # nenhuma arruela em cima de nervura
    assert all(v.conferencia.ok for v in lm._disposicao(g))  # noqa: SLF001


def test_a_base_de_pilar_u_nao_leva_nervuras():
    p = lt.sugerir(lt.BASE, None, gd.barra("Pilar", "U 6\" × 12,20", A36))
    lt.montar(replace(p, casos={"1": (-50.0, 0.0, 0.0, 0.0, 0.0, 0.0)}))
    p = replace(p, casos={"1": (-50.0, 0.0, 0.0, 0.0, 0.0, 0.0)}, reforcos=rf.Reforcos(rf.NAS_MESAS, 150.0))
    with pytest.raises(lm.LigacaoInvalida, match="só valem com pilar I ou H"):
        lt.montar(p)


def test_o_que_a_base_nao_aceita():
    p = base(rf.NAS_MESAS)
    p.placa_x = 290.0
    p.furos.posicoes = [(x, 90.0 * y) for x in (-50.0, 50.0) for y in (-1, 1)]
    with pytest.raises(lm.LigacaoInvalida, match="nervuras não cabem"):
        lt.montar(p)
    p = base(rf.TRAVESSAS)
    p.placa_y = 240.0
    p.furos.posicoes = [(x, math.copysign(80.0, y)) for x, y in p.furos.posicoes]
    with pytest.raises(lm.LigacaoInvalida, match="estreita para as travessas"):
        lt.montar(p)


# --- a chapa simples ------------------------------------------------------------------------------------------------------
def test_mesa_a_mesa_a_mao(monkeypatch):
    """A chapa enche os 381,4 mm entre as mesas e avança até (140 − 6,4)/2 = 66,8 mm; a viga começa 10 mm depois. Os 80 kN aplicados na face da alma saem todos
    pelos cordões, sem momento na face, e as mesas do apoio levam parte deles."""
    p = simples(mesa_a_mesa=True)
    assert p.recorte_cima == p.recorte_baixo == 0.0 and p.reforcos.mesa_a_mesa
    c = Conta(p, monkeypatch)
    q = c.g.peca("Chapa simples").poligonos[0]
    assert 1000 * np.ptp(q[:, 2]) == pytest.approx(381.4) and 1000 * np.ptp(q[:, 0]) == pytest.approx(p.largura_chapa)
    viga = np.concatenate([x for y in c.g.pecas if y.barra == "Viga" for x in y.poligonos])
    assert 1000 * viga[:, 0].min() == pytest.approx(3.2 + 66.8 + 10.0)
    soldas = [s for s in c.g.soldas if s.de == "Chapa simples"]
    assert len(soldas) == 6
    f = c.nos_cordoes(soldas, "Chapa simples", (0.0032, 0.0, 0.0))
    assert f[[0, 2]] == pytest.approx([0.0, 80.0], abs=0.5) and f[4] == pytest.approx(0.0, abs=0.15)
    nas_mesas = [s for s in soldas if s.na != "Apoio alma"]
    assert np.abs(c.nos_cordoes(nas_mesas, "Chapa simples")).max() > 1.0


def test_travas_a_mao(monkeypatch):
    """As travas vão de mesa a mesa, 253 − 2·14,2 = 224,6 mm, e da alma a (254 − 8,6)/2 = 122,7 → 122 mm, encostadas nas bordas da chapa."""
    p = simples(lt.ALMA, travas=1.0)
    c = Conta(p, monkeypatch)
    for k, txt in ((1, "de cima"), (-1, "de baixo")):
        q = c.g.peca(f"{rf.TRAVA} {txt}")
        assert 1000 * np.ptp(q.poligonos[0], axis=0) == pytest.approx([122.0, 224.6, 0.0])
        assert 1000 * q.poligonos[0][0][2] == pytest.approx(k * (p.altura_chapa + q.t * 1000) / 2)
        assert c.nos_cordoes([s for s in c.g.soldas if q.nome in (s.de, s.na)], q.nome) == pytest.approx(np.zeros(6), abs=0.1)
    f = c.nos_cordoes([s for s in c.g.soldas if s.de == "Chapa simples"], "Chapa simples", (0.0043, 0.0, 0.0))
    assert f[[0, 2]] == pytest.approx([0.0, 80.0], abs=0.5) and f[4] == pytest.approx(0.0, abs=0.15)


def test_enrijecedor_atras_segura_a_alma_do_apoio(monkeypatch):
    """Do outro lado da alma, na linha da chapa: 381,4 mm de altura e 66 mm de largura. Com força de tração na viga, a alma do apoio se deforma menos."""
    pecas = []
    for atras in (1.0, 0.0):
        p = simples(atras=atras)
        p.casos = {"1": (40.0, 0.0, -40.0, 0.0, 0.0, 0.0)}
        pecas.append(Conta(p, monkeypatch))
    c = pecas[0]
    q = c.g.peca(rf.ATRAS)
    assert 1000 * np.ptp(q.poligonos[0], axis=0) == pytest.approx([66.0, 0.0, 381.4]) and 1000 * q.poligonos[0][:, 0].max() == pytest.approx(-3.2)
    assert q.poligonos[0][0][1] == pytest.approx(c.g.peca("Chapa simples").poligonos[0][0][1])
    assert c.nos_cordoes([s for s in c.g.soldas if s.de == q.nome], q.nome) == pytest.approx(np.zeros(6), abs=0.1)
    na_alma = [x.caso.deformacao[x.r.peca_do_elemento == next(i for i, y in enumerate(x.g.pecas) if y.nome == "Apoio alma")].max() for x in pecas]
    assert na_alma[0] < 0.8 * na_alma[1]


@pytest.mark.parametrize("apoio, campos, motivo", [
    (lt.ALMA, {"mesa_a_mesa": True}, "alma de outra viga"), (lt.ALMA, {"atras": 8.0}, "use as travas"), (lt.VIGA, {"travas": 8.0}, "alma do pilar"),
    (lt.VIGA, {"nervuras": rf.NAS_MESAS}, "são da placa de base")])
def test_o_apoio_que_nao_serve_se_recusa(apoio, campos, motivo):
    p = simples(apoio)
    p.reforcos = rf.Reforcos(**campos)
    with pytest.raises(lm.LigacaoInvalida, match=motivo):
        lt.montar(p)


def test_vigas_dos_dois_lados():
    """A do outro lado repete a chapa de mesa a mesa; o enrijecedor atrás da alma sai, porque ali está a outra viga."""
    p = lt.sugerir_outra(simples(mesa_a_mesa=True, atras=1.0))
    p.outra.casos = {"1": (0.0, 0.0, -50.0, 0.0, 0.0, 0.0)}
    assert p.reforcos.mesa_a_mesa and p.outra.reforcos.mesa_a_mesa and p.reforcos.atras == p.outra.reforcos.atras == 0.0
    lm.malhar(lt.montar(p))
    p.reforcos.atras = 8.0
    with pytest.raises(lm.LigacaoInvalida, match="dos dois lados da alma"):
        lt.montar(p)


# --- guardar, ajustar e levar ao 3D -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("p", [base(rf.NAS_DUAS), base("", cortante=bp.CHAVE, chave_cruz=True), simples(mesa_a_mesa=True, atras=1.0), simples(lt.ALMA, travas=1.0)],
                         ids=["nervuras", "cruz", "mesa-a-mesa", "travas"])
def test_guardar_e_ler(p):
    d = json.loads(json.dumps(gd.guardar(p)))
    q = gd.ler(d)
    assert (q.reforcos, q.chave_cruz) == (p.reforcos, p.chave_cruz) and gd.guardar(q) == gd.guardar(p)


def test_a_ligacao_sem_reforcos_se_guarda_como_antes():
    for p in (base(), simples(), simples(lt.ALMA)):
        assert not {"reforcos", "chave_cruz"} & set(gd.guardar(p)) and p.reforcos is None


def test_a_nervura_e_a_solda_dela_crescem_no_ajuste():
    p = base(rf.NAS_MESAS)
    p.reforcos.solda = 3.0 / RAIZ2                                                     # 3 mm, menos que os 5 da NBR 8800 (6.2.6.2.1) para 9,5 mm
    a = aj.ajustar(p, 5.0, 5.0)
    assert a.ok and a.parametros.reforcos.solda * RAIZ2 == pytest.approx(5.0)
    assert "Perna da solda dos reforços" in [m.o_que for m in a.mudancas]
    pecas, soldas = aj._Ajustador(p)._donos()  # noqa: SLF001
    assert pecas[f"{rf.NERVURA}, mesa direita"] == (0, "reforcos.t_nervura") and soldas[f"{rf.NERVURA}, mesa direita, na placa, esquerda"] == (0, "reforcos.solda")


def no_3d(ident, p, monkeypatch):
    """A macro com os parâmetros do cálculo, no exemplo da biblioteca, com os perfis dele."""
    p.aco_chapa = lt.Aco(A36, 250.0, 400.0)
    v = im.parametros(p)
    e, x, _ids = ligar(ident, **v)
    assert not gl.gerar(e, x).avisos and lgm.completos(x) == v
    return e, x, v


@pytest.mark.parametrize("ident, p, pares", [
    ("base-nervuras", base(rf.NAS_DUAS), {"NVC": "Nervura da base, mesa direita", "NVD": "Nervura da base, mesa esquerda", "NVA": "Nervura da base, alma, de um lado", "NVB": "Nervura da base, alma, do outro"}),
    ("base-travessas", base(rf.TRAVESSAS), {"TVA": "Travessa da base, de um lado", "TVB": "Travessa da base, do outro"}),
    ("simples-viga-mesas", simples(desnivel=44.5, mesa_a_mesa=True), {}), ("simples-viga-atras", simples(desnivel=44.5, atras=1.0), {"EA": rf.ATRAS}),
    ("simples-pilar-travas", simples(lt.ALMA, travas=1.0), {"TRC": "Trava de cima", "TRB": "Trava de baixo"})], ids=lambda x: x if isinstance(x, str) else "")
def test_a_macro_poe_no_3d_a_mesma_chapa_do_calculo(ident, p, pares, monkeypatch):
    """No exemplo da biblioteca as vigas têm o eixo na mesma altura: o topo da que chega fica (399 − 310)/2 = 44,5 mm abaixo. Contorno, espessura, lugar em relação à chapa principal e perna da solda; e o aviso de chapa sem conta não existe mais."""
    e, x, _v = no_3d(ident, p, monkeypatch)
    g = lt.montar(p)
    principal = "Placa de base" if p.tipo == lt.BASE else "Chapa simples"
    lados = lambda q: sorted(round(float(m), 1) for m in np.linalg.norm(q - np.roll(q, 1, axis=0), axis=1))  # noqa: E731
    centro = lambda q: (q.min(axis=0) + q.max(axis=0)) / 2  # noqa: E731
    la, ca = np.mean(caixa(chapa(e, x, "CH")), axis=0), centro(1000 * g.peca(principal).poligonos[0])
    for chave, nome in {"CH": principal, **pares}.items():
        c, q = chapa(e, x, chave), g.peca(nome)
        de_la, daqui = np.array([1000 * np.array(c.ponto(*k)) for k in c.contorno]), 1000 * q.poligonos[0]
        assert lados(de_la) == pytest.approx(lados(daqui), abs=0.11) and c.espessura == pytest.approx(1000 * q.t)
        assert np.abs(centro(de_la) - la) == pytest.approx(np.abs(centro(daqui) - ca), abs=0.06)
        assert np.ptp(de_la, axis=0) == pytest.approx(np.ptp(daqui, axis=0), abs=0.06)
    if p.reforcos.solda and not p.reforcos.mesa_a_mesa:
        chaves = [k for k in x.criadas if k in ("SN", "SP", "ST", "SA", "SE")]
        pernas = {s.perna for s in e.soldas_metalicas if s.id in {x.criadas[k] for k in chaves}}
        assert chaves and pernas == {round(p.reforcos.solda * RAIZ2, 1)}


@pytest.mark.parametrize("cruz, ident", [(False, "base-cisalhamento"), (True, "base-cisalhamento-cruz")])
def test_a_barra_de_cisalhamento_vai_ao_3d(cruz, ident, monkeypatch):
    p = base("", cortante=bp.CHAVE, chave_cruz=cruz)
    e, x, v = no_3d(ident, p, monkeypatch)
    a, b = caixa(chapa(e, x, "BC"))
    assert b[2] - a[2] == pytest.approx(p.chave_altura) and b[1] - a[1] == pytest.approx(p.chave_largura) and b[2] == pytest.approx(p.argamassa)
    assert ("BCA" in x.criadas) == cruz and v["t_barra"] == p.chave_t
    solda = next(s for s in e.soldas_metalicas if s.id == x.criadas["SB"])
    assert solda.tipo == ps.TOTAL                                                      # o cálculo dispensa o cordão por causa dela (6.7.2.4)


def test_a_cruz_sai_no_desenho():
    r = lm.calcular(lt.montar(base("", cortante=bp.CHAVE, chave_cruz=True)), None, False)
    q = {x.nome: x for x in ds.posicoes(r.ligacao)}
    meia = q[ds.METADE_DA_CRUZ]
    p = base("", cortante=bp.CHAVE)
    assert meia.n == 2 and max(x for x, _ in meia.folhas[0].contorno) == pytest.approx((p.chave_largura - p.chave_t) / 2000)
    ds.documento(r, "Base")
