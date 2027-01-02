"""AS.2y: os apontamentos do Eng. Rodrigo (01/01/2027) no detalhamento lido do IFC: códigos pela função, quadrantes, o escondido em tracejado, linha de
concordância, parafuso comprido, localização por folha e a treliça na posição da obra. Arquivos sintéticos, oráculos de mão com as medidas deles."""
from __future__ import annotations

import math
from dataclasses import replace
from itertools import pairwise
from types import SimpleNamespace

import ifc_metalico_sintetico as si
import ifc_tekla_sintetico as tk
import ifc_tekla_trelica_sintetico as tt
import numpy as np
import pytest

from estructo.aco import marcas_por_funcao as mf
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_conjuntos as mj
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_ligacoes_lidas as ll
from estructo.aplicacoes import metalica_parafusos as mp
from estructo.aplicacoes import metalica_pilar as mpl
from estructo.aplicacoes import metalica_trelica_lida as mtd
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes.metalica_folha import N_FURO, N_OCULTA, _Folha
from estructo.bim import leitura_aco_ifc as la
from estructo.desenho import etapas_detalhamento as etapas
from estructo.desenho import folha as fl
from estructo.desenho import gerar_folhas as gf
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import Obra, Projeto
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_detalhadas as pd


def _textos(doc) -> list[str]:
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]


def _ler(gravar, pasta):
    c = pasta / "a.ifc"
    gravar(c)
    return la.edificio(str(c), "Galpão", nivel=0.0)[0]


@pytest.fixture(scope="module")
def trelica(tmp_path_factory):
    e = _ler(tt.gravar, tmp_path_factory.mktemp("trelica"))
    return e, md.montar(e).o


@pytest.fixture(scope="module")
def galpao(tmp_path_factory):
    e = _ler(tk.gravar, tmp_path_factory.mktemp("galpao"))
    p = Projeto(obra=Obra("Teste", autores=["Autor"]), edificios=[e])
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += list(g.novas)
    cm.aplicar(e, g.diferenca)
    return e, g, p


def _conjunto(o, marca):
    k, m = next((k, m) for k, m in enumerate(o.f.marcas) if m.marca == marca)
    return m, mj.conjunto(o, m, k, md._cabecalho, {"pilar": 10, "viga": 10}, None)


# ---------------------------------------------------------------- códigos

def test_conjunto_em_maiuscula_com_ponto_e_peca_em_minuscula_sem(trelica):
    d = trelica[0].detalhamentos_metalicos[0]
    assert {p.marca for p in d.pecas} == {"PM.1", "VM.1", "TS.1", "TÇ.1", "CH.1"}
    ts = next(p for p in d.pecas if p.marca == "TS.1")
    assert len(ts.partes) == 3 + 7 + 6 and {x.marca for x in ts.partes} == {f"ts{k}" for k in range(1, 17)}
    assert next(p for p in d.pecas if p.marca == "CH.1").partes[0].marca == "ch1"
    assert d.codigos["conjuntos"]["V1"] == "TS.1"


def test_na_revisao_cada_peca_fica_com_o_codigo_que_tinha(trelica):
    antes = trelica[0].detalhamentos_metalicos[0]
    assert {p.marca for p in mf.como_no_arquivo(antes).pecas} == {"P1", "V1", "V2", "V3", "V5"}
    novo = mf.como_no_arquivo(antes)
    novo.pecas = [p for p in novo.pecas if p.marca != "V2"] + [p for p in novo.pecas if p.marca == "V2"]
    saiu = next(p for p in novo.pecas if p.marca == "V5")
    novo.pecas.remove(saiu)
    saiu.marca, saiu.partes[0].marca = "V9", "90"                # uma chapa no lugar da outra: número novo, o da que saiu não volta
    novo.pecas.append(saiu)
    mf.dar(novo, antes)
    assert {p.marca for p in novo.pecas} == {"PM.1", "VM.1", "TS.1", "TÇ.1", "CH.2"}


# ---------------------------------------------------------------- parafusos

def test_parafuso_comprido_avisa_e_se_corrige(trelica):
    e, o = trelica
    longos = mp.compridos(o.cena)
    # aperta 10 mm e a porca do arquivo tem 10: com 10 além dela, 30 mm, que é 1 1/4" (31,75); sobram 101,6 - 20 = 81,6
    assert len(longos) == 4
    assert [round(mp.alem(b), 1) for b in longos] == pytest.approx([81.6] * 4, abs=0.2)
    assert {mp.comprimento_que_basta(b) for b in longos} == {'1 1/4"'}
    texto = mp.aviso(o.cena, [])
    assert '4 de 1/2" × 4"' in texto and 'bastam 1 1/4"' in texto and "82 mm" in texto
    d = e.detalhamentos_metalicos[0]
    novo = mp.corrigidos(d, o.cena)
    g = next(x for x in novo.parafusos if x.era)
    assert (g.comprimento, g.era, len(g.lugares)) == ('1 1/4"', '4"', 4)
    assert max(z for f in g.faces for *_xy, z in f) == pytest.approx(31.75)
    assert mp.nota(novo.parafusos) == 'Comprimento corrigido, no lugar do que o modelo de fabricação traz: 4 de ø1/2" × 1 1/4" (no modelo, 4").'
    assert not mp.nota(d.parafusos)


# ---------------------------------------------------------------- treliça e meio banzo na posição da obra

def test_a_trelica_sai_como_esta_na_obra(trelica):
    _e, o = trelica
    m, doc = _conjunto(o, "TS.1")
    t = mtd.lida(o, m.peca)
    inclinacao = math.atan2(tt.NA_CUMEEIRA - tt.NO_APOIO, tt.L / 2)
    sobra = tt.U[0] / 2 * math.sin(inclinacao)                   # o canto de baixo do banzo inclinado, cortado a 90°, passa do eixo do apoio
    assert t.L == pytest.approx(tt.L + 2 * sobra, abs=0.5)
    assert [len(t.dos(f)) for f in (mtd.BANZO, mtd.INFERIOR, mtd.MONTANTE, mtd.DIAGONAL)] == [2, 1, 7, 6]
    esquerdo, direito = sorted(t.dos(mtd.BANZO), key=lambda b: b.a[0])
    subida = (tt.NA_CUMEEIRA - tt.NO_APOIO) / (tt.L / 2)
    assert esquerdo.d[1] / esquerdo.d[0] == pytest.approx(subida, abs=1e-3)              # a cumeeira no alto, e não um banzo na horizontal
    assert direito.d[1] / direito.d[0] == pytest.approx(-subida, abs=1e-3)
    assert t.dos(mtd.INFERIOR)[0].d[1] == pytest.approx(0.0, abs=1e-6)
    assert t.nos() == pytest.approx([0.0, *(sobra + tt.VAO * k for k in range(1, 6)), tt.L + 2 * sobra], abs=1.0)
    # as terças que param no meio dela, as de um lado e as do outro, e uma longe do banzo, que não é dela
    def terca(x, y1, y2, sobe=0.175):
        return SimpleNamespace(funcao="Terça", inicio=(x / 1000, y1, 5.0 + tt.altura(x) / 1000 + sobe), fim=(x / 1000, y2, 5.0 + tt.altura(x) / 1000 + sobe))
    xs = [1000.0 * k for k in range(1, 12)]
    barras = [*(terca(x, -2.0, 2.0) for x in xs), *(terca(x, 2.0, 6.0) for x in reversed(xs)), terca(1500.0, -2.0, 2.0, 2.0)]
    barras[0] = terca(xs[0], -2.0, 2.0, 0.0)                     # o eixo lançado na linha do banzo
    assert t.tercas(SimpleNamespace(barras_metalicas=barras)) == pytest.approx([x + sobra for x in xs], abs=0.5)
    assert doc.escala == 20 and {"2000", "12015"} <= set(_textos(doc))


def test_o_meio_banzo_fica_inclinado(trelica):
    _e, o = trelica
    m, doc = _conjunto(o, "VM.1")
    a = math.atan2(tt.MEIO_BANZO[1], tt.MEIO_BANZO[0])
    giro = mj.giro_da_obra(mj.da_peca(o, m.peca), m.peca)
    assert abs(giro) == pytest.approx(a, abs=1e-3)
    longas = [np.subtract(x.primitiva.pontos[1], x.primitiva.pontos[0]) for x in doc.objetos
              if x.primitiva is not None and x.primitiva.tipo == "Linha" and len(x.primitiva.pontos) == 2 and math.dist(*x.primitiva.pontos) > 1.0]
    assert any(abs(math.atan(v[1] / v[0]) - giro) < 1e-3 for v in longas if abs(v[0]) > 1e-6)


# ---------------------------------------------------------------- detalhes, folhas

def test_detalhe_em_quatro_quadrantes_com_o_titulo_embaixo_a_esquerda(galpao):
    e, _g, _p = galpao
    doc = next(d for d in e.documentos if any("TERÇA EM VIGA" in t for t in _textos(d)))
    titulo = next(x.anotacao for x in doc.objetos if x.anotacao is not None and x.anotacao.texto.startswith("DET. "))
    c = fl.caixa_ocupada(doc)
    largura, altura = c[2] - c[0], c[3] - c[1]
    assert titulo.pontos[0][0] - c[0] < 0.1 * largura and titulo.pontos[0][1] - c[1] < 0.2 * altura
    assert not any("TÇ.1" in t and "VM.1" in t for t in _textos(doc))                # sem a lista das peças em que se aplica
    linhas = [p for x in doc.objetos if x.primitiva is not None for p in x.primitiva.pontos if p[1] > titulo.pontos[0][1]]
    mx, my = (c[0] + c[2]) / 2, (titulo.pontos[0][1] + c[3]) / 2
    assert {(x > mx, y > my) for x, y in (p[:2] for p in linhas)} == {(False, False), (False, True), (True, False), (True, True)}


def test_as_vistas_do_detalhe_ficam_a_8_mm_uma_da_outra():
    """Caixas de mão, em mm de papel (1:1000 → 1 mm = 1 m): cada vista a 8 mm da vizinha, a planta na prumada da elevação, a lateral no nível dela."""
    f = _Folha(1000)
    def quadro(c):
        g = _Folha(1000)
        g.anel(0, [(1000.0 * x, 1000.0 * y) for x, y in ((c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3]))])
        return g.objetos
    caixas = [(-20.0, -30.0, 20.0, 30.0), (-30.0, -10.0, 25.0, 10.0), (-15.0, -30.0, 15.0, 40.0), (0.0, 0.0, 50.0, 35.0)]
    m = ll._Montado(SimpleNamespace(nome="DET. 01", quantidade=1, espelhados=0, titulo="X", numero=1), f, [quadro(c) for c in caixas], caixas)
    doc = ll._detalhe(m)
    postas = [(min(x), min(y), max(x), max(y)) for o in doc.objetos[:4] for x, y in [zip(*(p[:2] for p in o.primitiva.pontos))]]
    e, p, l, v = postas
    assert l[0] - e[2] == pytest.approx(8.0) and l[1] == pytest.approx(e[1])
    assert p[1] - l[3] == pytest.approx(8.0) and p[0] - e[0] == pytest.approx(-10.0)           # a planta passa da vista de lado, mais alta
    assert v[0] - p[2] == pytest.approx(8.0) and v[1] - l[3] == pytest.approx(8.0)
    assert min(e[0], p[0]) == pytest.approx(0.0) and e[1] == pytest.approx(16.0)


def test_as_quatro_perspectivas_em_1_100_na_mesma_folha(galpao):
    e, _g, _p = galpao
    docs = {d.id: d for d in e.documentos}
    folhas = [[docs[v.documento_id] for v in fl.vistas_da_folha(e, f.id)] for f in e.folhas]
    com = [f for f in folhas if any(d.nome.startswith("Perspectiva") for d in f)]
    assert len(com) == 1 and sum(d.nome.startswith("Perspectiva") for d in com[0]) == 4


def test_localizacao_uma_vez_por_folha_de_pilares_ao_lado_do_carimbo(galpao):
    e, _g, p = galpao
    docs, c = {d.id: d for d in e.documentos}, p.criterios_pranchas
    for f in e.folhas:
        vistas = [(v, docs[v.documento_id]) for v in fl.vistas_da_folha(e, f.id)]
        pilares = [d.nome for _v, d in vistas if mpl.LOCALIZACAO in (d.aplicacao or {})]
        esquemas = [(v, d) for v, d in vistas if mpl.NA_FOLHA in (d.aplicacao or {})]
        assert len(esquemas) == bool(pilares)
        for v, d in esquemas:
            assert sorted(d.aplicacao[mpl.NA_FOLHA]) == sorted(pilares) and set(pilares) <= set(_textos(d))
            papel, caixa = fl.papel_da_folha(f, c), fl.caixa_no_papel(v, d)
            assert caixa[2] == pytest.approx(papel.carimbo[0] - c.espacamento_horizontal, abs=1.0)
            assert caixa[1] == pytest.approx(papel.moldura[1] + c.afastamento_moldura, abs=1.0)
    assert any(mpl.NA_FOLHA in (d.aplicacao or {}) for d in e.documentos)
    assert not any("LOCALIZAÇÃO" in _textos(d) for d in e.documentos if mpl.LOCALIZACAO in (d.aplicacao or {}))


# ---------------------------------------------------------------- concordâncias e o escondido

def _canto_dobrado(raio=6.0, t=3.0, aba=50.0, tiras=4):
    """O contorno de uma chapa dobrada a 90°, com o raio de dentro em tiras."""
    fora, dentro = ([(raio + t - r * math.cos(a), raio + t - r * math.sin(a)) for a in np.linspace(0, math.pi / 2, tiras + 1)] for r in (raio + t, raio))
    return [(0.0, aba), *fora, (aba, 0.0), (aba, t), *dentro[::-1], (t, aba)]


def test_a_dobra_tem_quatro_linhas_de_concordancia():
    c = vs.prisma(_canto_dobrado(), 0.0, 200.0)
    assert len(c.concordancias) == 4                                     # por fora e por dentro, onde a curva encontra cada aba
    assert np.linalg.norm(c.concordancias[:, 1] - c.concordancias[:, 0], axis=1) == pytest.approx([200.0] * 4)
    onde = {tuple(np.round(p[0][:2], 3) + 0.0) for p in c.concordancias}
    assert onde == {(0.0, 9.0), (9.0, 0.0), (3.0, 9.0), (9.0, 3.0)}
    movido = c.movido(np.eye(3), np.array([10.0, 0.0, 0.0]))
    assert movido.concordancias[:, :, 0] == pytest.approx(c.concordancias[:, :, 0] + 10.0)
    redondo = [(20 * math.cos(a), 20 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 24, endpoint=False)]
    assert vs.prisma(redondo, 0.0, 200.0).concordancias is None          # o tubo redondo não tem parte reta


def test_parafuso_escondido_sai_tracejado():
    b = mc.Parafuso(np.array([0.0, 0.0, 10.0]), np.array([0.0, 0.0, -1.0]), '1/2"', '1 1/4"', "ASTM A307")
    x, y, o = np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.zeros(3)

    def niveis(*corpos):
        f = _Folha(5)
        mv.parafuso_na_vista(f, b, o, x, y, list(corpos))
        return [q.nivel for q in f.objetos if q.primitiva is not None]
    quadrado = [(-50.0, -50.0), (50.0, -50.0), (50.0, 50.0), (-50.0, 50.0)]
    livre = niveis(vs.prisma(quadrado, 0.0, 10.0))                       # a chapa que ele aperta não esconde a cabeça
    assert N_FURO in livre
    atras = niveis(vs.prisma(quadrado, 0.0, 10.0), vs.prisma(quadrado, 60.0, 70.0))
    assert N_FURO not in atras and atras.count(N_OCULTA) > livre.count(N_OCULTA)
    metade = niveis(vs.prisma([(0.0, -50.0), (50.0, -50.0), (50.0, 50.0), (0.0, 50.0)], 60.0, 70.0))
    assert N_FURO in metade and metade.count(N_OCULTA) > livre.count(N_OCULTA)


@pytest.mark.parametrize(("direcao", "codigo"), [
    ((6.0, 0.0, 4.0), mf.VERTICAL), ((0.0, 1.5, 0.45), mf.VERTICAL),         # o das paredes: o de 34° e o do oitão, com 17°, paralelo ao meio banzo
    ((6.0, 1.5, 0.17), mf.DA_COBERTURA), ((6.0, 1.6, 0.0), mf.DA_COBERTURA)])
def test_contravento_da_parede_ou_da_cobertura(direcao, codigo):
    def barra(nome, e):
        c = vs.prisma([(0, 0), (20, 0), (20, 20), (0, 20)], 0.0, 1000 * float(np.linalg.norm(e)))
        z = np.array(e) / np.linalg.norm(e)
        x = np.cross([0.3, 0.5, 0.81], z)
        x /= np.linalg.norm(x)
        R = np.column_stack([x, np.cross(z, x), z])
        return pd.PecaDetalhada("V1", pd.AVULSA, [pd.ParteDetalhada(pd.PERFIL, "L 50 × 50 × 3,00", "1", "ASTM A36", [f @ R.T for f in c.faces])], [pd.LugarDaPeca()], nome=nome)
    direcoes = mf._direcoes([barra("Terça", (1.0, 0.0, 0.0)), barra("Meio banzo", (0.0, 1.0, 0.114))])
    assert mf.funcao(barra("Contravento", direcao), direcoes) == codigo


def test_parafuso_com_a_porca_dentro_das_pecas_conta_as_pecas(trelica):
    """25,4 mm de chapas, porca de 10 mm e 10 além dela: 45,4 mm, e o comercial mais perto é 1 3/4" (44,45); a porca do arquivo no meio das chapas não conta."""
    _e, o = trelica
    chapa = replace(next(p for p in o.cena.pecas if p.marca == "CH.1"), corpos=[vs.prisma([(-50, -50), (50, -50), (50, 50), (-50, 50)], 0.0, 25.4)])
    faces = [[(x, y, z) for x, y in ((-5, -5), (5, -5), (5, 5), (-5, 5))] for z in (-8.0, 0.0, 12.7, 22.7, 63.5)]
    b = mc.Parafuso(np.zeros(3), np.array([0.0, 0.0, 1.0]), '1/2"', '2 1/2"', "ASTM A307", [chapa], forma=SimpleNamespace(faces=faces))
    assert mp.aperto(b) == pytest.approx(25.4)
    assert mp.alem(b) == pytest.approx(63.5 - 25.4 - 10.0)
    assert mp.comprimento_que_basta(b) == '1 3/4"'
    barra = replace(chapa, corpos=[vs.prisma([(0, -6), (500, -6), (500, 6), (0, 6)], 25.4, 38.1)])           # soldada na chapa, acaba no eixo do parafuso
    assert mp.aperto(replace(b, pecas=[chapa, barra])) == pytest.approx(25.4)


def test_localizacao_renomeada_continua_em_dia(tmp_path):
    e = _ler(tk.gravar, tmp_path)
    p = Projeto(obra=Obra("Teste", autores=["Autor"]), edificios=[e])
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += list(g.novas)
    cm.aplicar(e, g.diferenca)
    doc = next(d for d in e.documentos if mpl.NA_FOLHA in (d.aplicacao or {}))
    doc.nome = "Localização dos pilares"
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    assert [d.nome for d in e.documentos if mpl.NA_FOLHA in (d.aplicacao or {})] == ["Localização dos pilares"]


@pytest.mark.parametrize("qual", ["inferior", "superior"])
def test_banzos_de_perfis_diferentes(tmp_path, monkeypatch, qual):
    monkeypatch.setattr(tt, "LEVE", qual)
    e = _ler(tt.gravar, tmp_path)
    o = md.montar(e).o
    t = mtd.lida(o, next(m for m in o.f.marcas if m.marca == "TS.1").peca)
    assert [len(t.dos(f)) for f in (mtd.BANZO, mtd.INFERIOR, mtd.MONTANTE, mtd.DIAGONAL)] == [2, 1, 7, 6]


def test_viga_curva_nao_tem_concordancia_entre_os_trechos():
    """Uma barra chata em arco, em trechos de 300 mm e um no fim de 100: as arestas entre eles são da curva do eixo, e não de uma dobra."""
    angulos = np.cumsum([0.0, *[0.03] * 10, 0.01])
    aneis = [[(r * math.cos(a), r * math.sin(a), z) for r, z in ((9990.0, 0.0), (10010.0, 0.0), (10010.0, 200.0), (9990.0, 200.0))] for a in angulos]
    faces = [aneis[0][::-1], aneis[-1], *([a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]] for a, b in pairwise(aneis) for i in range(4))]
    assert vs.corpo(faces).concordancias is None


def test_conjunto_girado_ao_contrario_tem_os_textos_de_pe(trelica, monkeypatch):
    _e, o = trelica
    original = mj.giro_da_obra
    monkeypatch.setattr(mj, "giro_da_obra", lambda d, peca: original(d, peca) and original(d, peca) + math.pi)
    _m, doc = _conjunto(o, "VM.1")
    assert all(math.cos(x.anotacao.angulo) > -1e-9 for x in doc.objetos if x.anotacao is not None and x.anotacao.tipo == "Texto")


# --- D-4585: o conjunto do arquivo que se parafusa na obra ----------------------------------------------------------------
def _mao_francesa(a, marca: str, y: float, parafusada: bool, gira: float = 0.0) -> None:
    """Duas L 50 × 50 × 5 de 1.000 mm em linha, com folga de 20, e uma de 300 mm nas costas delas; no arquivo, soldada nas duas. Com `gira`, o furo da de
    300 sai `gira` graus fora do prumo das outras."""
    contorno = [(0, 0), (50, 0), (50, 5), (5, 5), (5, 50), (0, 50)]
    x = (1, 0, 0)
    c, s = math.cos(math.radians(gira)), math.sin(math.radians(gira))
    uma, outra = (a.peca("IfcBeam", "MÃO FRANCESA", "L50X5", n, contorno, 1000.0, (x0, y, 5000.0), x, (0, 1, 0)) for n, x0 in (("91", 0.0), ("92", 1020.0)))
    de_ligar = a.peca("IfcBeam", "MÃO FRANCESA", "L50X5", "93", contorno, 300.0, (1170.0, y, 5000.0), (-1, 0, 0), (0, -c, s))
    for p in (uma, outra):
        a.solda(de_ligar, p, 50.0)
    a.conjunto(marca, (uma, outra, de_ligar))
    if parafusada:
        for px in (920.0, 1120.0):
            a.parafuso((px, y - 5.0, 5030.0), (0, 1, 0), (0, 0, 1), [(0.0, 5.0), (5.0, 5.0)], 31.75)


@pytest.mark.parametrize("gira", [0.0, 3.0])
def test_mao_francesa_parafusada_sai_em_pecas_soltas(tmp_path, gira):
    a = tk._Tekla()
    _mao_francesa(a, "V8", 0.0, True, gira)
    _mao_francesa(a, "V9", 3000.0, False)
    a.f.write(str(tmp_path / "mf.ifc"))
    e, avisos = la.edificio(str(tmp_path / "mf.ifc"), "MF", nivel=0.0)
    pecas = e.detalhamentos_metalicos[0].pecas
    # a parafusada vira três peças de um perfil só; a que só tem solda continua um conjunto de três
    assert sorted((len(p.partes), len(p.soldas), len(p.partes[0].furos)) for p in pecas) == [(1, 0, 1), (1, 0, 1), (1, 0, 2), (3, 2, 0)]
    assert sorted(p.marca for p in pecas) == ["MF.1", "MF.2", "MF.3", "MF.4"]
    assert sum("1 conjunto(s) do arquivo têm peças parafusadas" in x for x in avisos) == 1
    docs = {d.nome: d for d in md.documentos(e, ())[0]}
    for p in pecas:
        assert p.marca in docs and any("SOLDA" in (o.anotacao.texto or "").upper() for o in docs[p.marca].objetos if o.anotacao is not None) == (len(p.partes) > 1)


@pytest.mark.parametrize("furada", [True, False])
def test_chapa_parafusada_na_soldada_sai_solta(tmp_path, furada):
    """Uma L com uma chapa de 130 × 50 × 5 soldada nela, e outra de 80 × 60 × 5 presa nessa por um parafuso, que no arquivo também leva solda: a primeira fica no
    conjunto, a segunda vai solta. Com `furada` falso, o arquivo só traz o furo da chapa de fora."""
    a = tk._Tekla()
    l50 = a.peca("IfcBeam", "CONTRA VENTO", "L50X5", "91", [(0, 0), (50, 0), (50, 5), (5, 5), (5, 50), (0, 50)], 1000.0, (0, 0, 5000.0), (1, 0, 0), (0, 1, 0))
    dela = a.peca("IfcPlate", "CHAPA", "CH5X50", "92", si._ret(130.0, 50.0), 5.0, (1065.0, 0.0, 5000.0), (0, 0, 1), (1, 0, 0))
    solta = a.peca("IfcPlate", "CHAPA", "CH5X60", "93", si._ret(80.0, 60.0), 5.0, (1100.0, 0.0, 5005.0), (0, 0, 1), (1, 0, 0))
    a.solda(l50, dela, 50.0)
    a.solda(dela, solta, 50.0)
    a.conjunto("V8", (l50, dela, solta))
    a.parafuso((1100.0, 0.0, 5010.0), (0, 0, -1), (1, 0, 0), [(0.0, 5.0), *([(5.0, 5.0)] if furada else [])], 31.75)
    a.f.write(str(tmp_path / "ch.ifc"))
    e, _avisos = la.edificio(str(tmp_path / "ch.ifc"), "CH", nivel=0.0)
    pecas = e.detalhamentos_metalicos[0].pecas
    assert sorted((p.marca, len(p.partes), len(p.soldas)) for p in pecas) == [("CC.1", 2, 1), ("CH.1", 1, 0)]


def _partes_de(a, caminho) -> list:
    a.f.write(str(caminho))
    e, _avisos = la.edificio(str(caminho), "X", nivel=0.0)
    return sorted((len(p.partes), len(p.soldas)) for p in e.detalhamentos_metalicos[0].pecas)


def test_solda_sem_medida_segura_a_peca_no_conjunto(tmp_path, monkeypatch):
    a = tk._Tekla()
    l50 = a.peca("IfcBeam", "CONTRA VENTO", "L50X5", "91", [(0, 0), (50, 0), (50, 5), (5, 5), (5, 50), (0, 50)], 1000.0, (0, 0, 5000.0), (1, 0, 0), (0, 1, 0))
    dela = a.peca("IfcPlate", "CHAPA", "CH5X50", "92", si._ret(130.0, 50.0), 5.0, (1065.0, 0.0, 5000.0), (0, 0, 1), (1, 0, 0))
    solta = a.peca("IfcPlate", "CHAPA", "CH5X60", "93", si._ret(80.0, 60.0), 5.0, (1100.0, 0.0, 5005.0), (0, 0, 1), (1, 0, 0))
    monkeypatch.setattr(tk, "PERNA", 0.0)                                # a de penetração total, sem medida no modelo
    a.solda(l50, dela, 50.0)
    a.conjunto("V8", (l50, dela, solta))
    a.parafuso((1100.0, 0.0, 5010.0), (0, 0, -1), (1, 0, 0), [(0.0, 5.0), (5.0, 5.0)], 31.75)
    assert _partes_de(a, tmp_path / "s.ifc") == [(1, 0), (2, 0)]         # o conjunto fica; a solda sem medida não se escreve


@pytest.mark.parametrize("t", [25.0, 37.5])
def test_chapa_grossa_parafusada_sai_solta(tmp_path, t):
    """Duas chapas de topo encostadas: o começo de um furo dista a espessura da chapa do começo do outro, e a folga entre elas é zero."""
    a = tk._Tekla()
    w = a.peca("IfcBeam", "VIGA", "W310X38.7", "4", si._i(), 3000.0, (0, 0, 5000.0), (1, 0, 0), (0, 1, 0))
    dela, outra = (a.peca("IfcPlate", "CHAPA", "CH", m, si._ret(300.0, 400.0), t, (x, 0, 5000.0), (1, 0, 0), (0, 1, 0)) for m, x in (("92", 3000.0), ("93", 3000.0 + t)))
    a.solda(w, dela, 300.0)
    a.conjunto("V8", (w, dela, outra))
    for z in (-180.0, 180.0):
        a.parafuso((3000.0 + 2 * t, 100.0, 5000.0 + z), (-1, 0, 0), (0, 1, 0), [(0.0, t), (t, t)], 2 * t + 20)
    assert _partes_de(a, tmp_path / "g.ifc") == [(1, 0), (2, 1)]


def test_reforco_soldado_que_o_parafuso_prende_em_outra_peca_fica(tmp_path):
    a = tk._Tekla()
    l50 = a.peca("IfcBeam", "CONTRA VENTO", "L50X5", "91", [(0, 0), (50, 0), (50, 5), (5, 5), (5, 50), (0, 50)], 1000.0, (0, 0, 5000.0), (1, 0, 0), (0, 1, 0))
    reforco = a.peca("IfcPlate", "CHAPA", "CH5X40", "92", si._ret(80.0, 40.0), 5.0, (50.0, 25.0, 5005.0), (0, 0, 1), (1, 0, 0))
    de_outro = a.peca("IfcPlate", "CHAPA", "CH8X60", "93", si._ret(100.0, 60.0), 8.0, (50.0, 25.0, 4992.0), (0, 0, 1), (1, 0, 0))
    a.solda(l50, reforco, 240.0)
    a.conjunto("V8", (l50, reforco))
    a.conjunto("V9", (de_outro,))
    a.parafuso((50.0, 25.0, 5010.0), (0, 0, -1), (1, 0, 0), [(0.0, 5.0), (5.0, 5.0), (10.0, 8.0)], 31.75)
    assert _partes_de(a, tmp_path / "r.ifc") == [(1, 0), (2, 1)]


def test_chapa_de_no_entre_as_duas_e_parafuso_que_nao_e_solda(tmp_path):
    """Uma L e uma chapa do mesmo conjunto, uma de cada lado de uma chapa de nó de 20 mm de outro; o arquivo liga as duas pelo parafuso, e não por solda."""
    a = tk._Tekla()
    l50 = a.peca("IfcBeam", "CONTRA VENTO", "L50X5", "91", [(0, 0), (50, 0), (50, 5), (5, 5), (5, 50), (0, 50)], 1000.0, (0, 0, 5000.0), (1, 0, 0), (0, 1, 0))
    chapa = a.peca("IfcPlate", "CHAPA", "CH5X40", "92", si._ret(80.0, 40.0), 5.0, (50.0, 25.0, 4975.0), (0, 0, 1), (1, 0, 0))
    de_no = a.peca("IfcPlate", "CHAPA", "CH20X60", "93", si._ret(100.0, 60.0), 20.0, (50.0, 25.0, 4980.0), (0, 0, 1), (1, 0, 0))
    a.conjunto("V8", (l50, chapa))
    a.conjunto("V9", (de_no,))
    a.parafuso((50.0, 25.0, 5005.0), (0, 0, -1), (1, 0, 0), [(0.0, 5.0), (5.0, 20.0), (25.0, 5.0)], 50.8)
    a.f.create_entity("IfcRelConnectsWithRealizingElements", a.novo_id(), a.dono, None, None, None, l50, chapa, [a.f.by_type("IfcMechanicalFastener")[0]], None)
    assert _partes_de(a, tmp_path / "n.ifc") == [(1, 0), (1, 0), (1, 0)]
