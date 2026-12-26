"""MET.25f: a alma do pilar entre as mesas da viga (NBR 8800:2024, 5.7.7), as medidas mínimas do enrijecedor (5.7.9.5) e a solda dele na mesa inclinada do
pilar de altura variável, com as contas à mão.

HP 250 × 62,0: d 246, bf 256, tw 10,5, tf 10,7 mm, A 79,6 cm². W 310 × 38,7: d 310, bf 165, tf 9,7 mm; braço 300,3 mm. fy = 345 MPa.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_ligacoes_do_projeto_met29 import _balanco, galpao
from test_soldas_do_modelo_met25b import FACE, HP, W, _do_par, _enrijecido, _ret, _soldar

from estructo.aco import cordoes as cd
from estructo.aco import forcas_localizadas as fl
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao, secao_i
from estructo.aplicacoes import alma_do_pilar as ap
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

A = aco("ASTM A572 Gr. 50")
VRD = 0.60 * 345 * 246 * 10.5 / 1.1 / 1000                                # 486,1 kN
BRACO = 0.3003


# --- as contas ----------------------------------------------------------------------------------------------------------
def test_cisalhamento_do_painel():
    s, npl = secao(HP), 7960 * 345 / 1000                                 # 2.746 kN
    c = fl.cisalhamento_do_painel(s, A, -300.0, 0.4 * npl * 0.999)
    assert (c.sd, c.rd) == pytest.approx((300.0, VRD)) and VRD == pytest.approx(486.1, abs=0.1)
    # com 0,6·Npl: 1,4 − 0,6 = 0,8
    assert fl.cisalhamento_do_painel(s, A, 300.0, 0.6 * npl).rd == pytest.approx(0.8 * VRD, rel=1e-3)


def test_painel_de_alma_fina_com_e_sem_enrijecedores():
    s = secao_i(0.500, 0.250, 0.0063, 0.0125)                             # h = 475: h/tw = 75,4
    vpl = 0.60 * 345 * 500 * 6.3 / 1000                                   # 652,1 kN
    lp_ = 1.10 * math.sqrt(5.34 * 200e3 / 345)                            # 61,2; λr = 76,2
    assert fl.cisalhamento_do_painel(s, A, 1.0, 0.0).rd == pytest.approx(vpl * lp_ / (475 / 6.3) / 1.1)
    # enrijecedores a cada 475 mm: kv = 5 + 5/1² = 10, λp = 83,8: escoa inteira
    assert fl.cisalhamento_do_painel(s, A, 1.0, 0.0, 0.475).rd == pytest.approx(vpl / 1.1)
    # 5.4.3.1.3, a/h = 1: j = 2,5 − 2 = 0,5; I ≥ 475·6,3³·0,5 = 5,94 cm⁴; b/t ≤ 0,56·√(200000/345) = 13,5
    assert fl.enrijecedor_do_painel(0.100, 0.008, s, A, 0.475)
    assert not fl.enrijecedor_do_painel(0.120, 0.008, s, A, 0.475)        # 15 > 13,5
    assert not fl.enrijecedor_do_painel(0.020, 0.006, s, A, 0.475)        # 6·46,3³/12 = 4,96 cm⁴


def test_medidas_minimas_do_enrijecedor():
    largura, espessura = fl.medidas_do_enrijecedor(0.110, 0.0095, secao(HP), 0.165, 0.0097)
    assert (largura.sd, largura.rd) == pytest.approx((110.0, 256 / 3 - 10.5 / 2)) and largura.ok       # 80,1 mm
    assert (espessura.sd, espessura.rd) == pytest.approx((9.5, 110 / 16)) and espessura.ok             # 6,9 mm, mais que 10,7/2 e 9,7/2
    largura, espessura = fl.medidas_do_enrijecedor(0.080, 0.005, secao(HP), 0.300, 0.0125)             # a mesa da viga é a mais larga e a mais grossa
    assert largura.rd == pytest.approx(300 / 3 - 5.25) and espessura.rd == pytest.approx(12.5 / 2)
    assert not largura.ok and not espessura.ok and largura.disposicao and espessura.disposicao


# --- no modelo, com o pórtico -------------------------------------------------------------------------------------------
def _paineis(g):
    return ap.verificar(sm.Verificador(g.projeto, g.e, lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False))))


def _q(g, b) -> float:
    """kN/m de cálculo da barra: a carga lançada e o peso próprio, como na MET.29."""
    from estructo import criterios as cr
    gama = [cr.valor_efetivo(c, g.projeto.criterios, g.e.norma, edificio=g.e.id).valor for c in ("metalicas_gama_permanente", "metalicas_gama_peso_proprio")]
    return gama[0] * b.carga_permanente + gama[1] * secao(W).area * 7850 * 9.81 / 1000


def test_balanco_no_pilar():
    g, b, *_ = _balanco(1.0)
    [x] = _paineis(g)
    M = _q(g, b) * (2.0 - FACE) ** 2 / 2                                  # na face; o pilar acima do nó está livre
    assert x.conferencias[0].sd == pytest.approx(M / BRACO, rel=0.01) and x.conferencias[0].rd == pytest.approx(VRD)
    assert (x.situacao, x.vigas, x.nivel) == (sm.ATENDE, (b.id,), pytest.approx(3.5))


def test_viga_com_chapa_antes_do_pilar():
    """A barra para a 50 mm da face: o momento do painel é o da face, com o braço de 50 mm a mais na força, e não o da ponta dela."""
    g, b, *_ = _balanco(1.0)
    b.ponta_inicio = -(FACE + 0.050)
    [x] = _paineis(g)
    L = 2.0 - FACE - 0.050
    assert x.conferencias[0].sd == pytest.approx(_q(g, b) * L * (L / 2 + 0.050) / BRACO, rel=0.01)


def _oposta(g, carga: float, nivel: float = 3.5):
    c = bm.BarraMetalica("B2", inicio=(0.0, 0.0, nivel), fim=(-2.0, 0.0, nivel), perfil=W, funcao="Viga de cobertura", carga_permanente=carga)
    g.e.barras_metalicas.append(c)
    return c


def test_vigas_dos_dois_lados_levam_a_diferenca():
    g, b, *_ = _balanco(1.0)
    c = _oposta(g, 4.0)
    [x] = _paineis(g)
    assert set(x.vigas) == {b.id, c.id}
    assert x.conferencias[0].sd == pytest.approx((_q(g, b) - _q(g, c)) * (2.0 - FACE) ** 2 / 2 / BRACO, rel=0.01)


def test_vigas_em_niveis_diferentes():
    """A oposta 100 mm mais alta: entre as mesas das duas só entra a força de uma, e a do painel comum é a diferença."""
    g, b, *_ = _balanco(1.0)
    c = _oposta(g, 10.0, 3.6)
    [x] = _paineis(g)
    assert set(x.vigas) == {b.id, c.id}
    assert x.conferencias[0].sd == pytest.approx(_q(g, b) * (2.0 - FACE) ** 2 / 2 / BRACO, rel=0.01)
    c.inicio, c.fim = (0.0, 0.0, 3.9), (-2.0, 0.0, 3.9)                   # 400 mm: dois painéis
    assert len(_paineis(g)) == 2


def test_portico_soma_o_cortante_do_pilar():
    """No P1 do galpão, no mezanino: a força da mesa de cima menos o cortante do lance de cima, que se tira dos momentos nas pontas dele."""
    g = galpao()
    pt = portico_resolvido(g.projeto, g.e, "teste", extras=False)
    esforcos = lp.Esforcos(g.projeto, g.e, pt)
    p1 = g.e.pilares[0].id
    x = min((x for x in ap.verificar(sm.Verificador(g.projeto, g.e, esforcos)) if x.pilar == p1), key=lambda x: x.nivel)
    k = next(k for k in esforcos.da_peca[p1] if max(esforcos.xyz[b.no_j][2] for b in esforcos.v.pecas[k].barras) > 6.0)
    e, L = esforcos.v._esforcos(k), esforcos.v.pecas[k].L
    j = esforcos.v._nomes_da(k).index(x.caso)
    V = max(abs(e[j, -1, m] - e[j, 0, m]) / L for m in (4, 5))
    lugar = next(q for q in lp.lugares(g.e) if q.no == lgp.MESA and q.pecas[1] == p1 and q.ponto[2] < 5)
    d = esforcos.no_lugar(lugar)
    N, My = (d.valores[d.nomes.index(x.caso), m] for m in (0, 4))
    assert V > 0.5 and x.conferencias[0].sd == pytest.approx(abs(abs(My) / BRACO - V), abs=abs(N) / 2 + 0.05)


def test_viga_rotulada_nao_carrega_o_painel():
    g = galpao()
    g.e.pavimentos[1].vigas = []
    b = bm.BarraMetalica("B1", inicio=(0.0, 0.0, 3.5), fim=(6.0, 0.0, 3.5), perfil=W, funcao="Viga de cobertura", carga_permanente=10.0)
    g.e.barras_metalicas.append(b)
    assert sum(b.id in x.vigas for x in _paineis(g)) == 2
    b.articulada_inicio = b.articulada_fim = True
    assert not any(b.id in x.vigas for x in _paineis(g))


def test_alma_que_nao_resiste_avisa_e_o_reforco_fica_sem_conta():
    from estructo.aco import relatorio as ra
    g, _b, *_ = _balanco(1.0, 130.0)
    pilar = g.e.pilares[0]
    [x] = _paineis(g)
    assert x.situacao == sm.NAO_ATENDE and x.aproveitamento > 1.0
    [a] = ra.avisos_da_alma(g.e, [x])
    assert a.codigo == ra.ALMA_NAO_ATENDE and a.elemento_id == pilar.id and "P1" in a.mensagem and "B1" in a.mensagem
    quadro = ra._quadro_da_alma(g.e, [x])
    assert "Não atende" in quadro and "3,50" in quadro
    # uma chapa de reforço paralela à alma, soldada no pilar
    c = _ret("RA", (0.0, 0.00525, 3.5), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.2246, 0.6, 9.5, ps.ATRAS)
    g.e.chapas_metalicas.append(c)
    _soldar(g, pilar.id, c.id)
    [y] = _paineis(g)
    assert (y.situacao, y.motivo) == (sm.SEM_CONTA, ap.REFORCADA) and y.pendente
    assert ra.avisos_da_alma(g.e, [y])[0].codigo == ra.ALMA_SEM_CONTA


def test_no_dimensionado_na_calculadora_fica_com_ela():
    g, b, *_ = _balanco(1.0)
    from estructo.execucao_global import chave_do_portico
    entrada = {"tipo": "x"}
    lugar = lgp.LugarDaLigacao([b.id, g.e.pilares[0].id])
    x = lgp.LigacaoDeProjeto("LG1", lgp.MESA, [lugar], entrada, lgp.DO_PORTICO, chave_do_portico(g.projeto, g.e),
                             resultado={"ok": True, "assinatura": lgp.assinatura(entrada)})
    g.e.ligacoes_projeto.append(x)
    assert _paineis(g) == []
    for campo, outro in (("origem", lgp.DIGITADOS), ("origem", lgp.DE_EXEMPLO), ("modelo", "outro")):
        antes = getattr(x, campo)
        setattr(x, campo, outro)
        assert len(_paineis(g)) == 1, outro
        setattr(x, campo, antes)
    # a viga do outro lado, sozinha em outra ligação: nenhuma das duas viu o painel inteiro
    c = _oposta(g, 4.0)
    outra = lgp.LigacaoDeProjeto("LG2", lgp.MESA, [lgp.LugarDaLigacao([c.id, g.e.pilares[0].id])], entrada, lgp.DO_PORTICO, resultado=x.resultado)
    g.e.ligacoes_projeto.append(outra)
    x.modelo = outra.modelo = chave_do_portico(g.projeto, g.e)
    assert len(_paineis(g)) == 1
    g.e.ligacoes_projeto.remove(outra)
    g.e.barras_metalicas.remove(c)
    x.modelo = chave_do_portico(g.projeto, g.e)
    assert _paineis(g) == []
    x.entrada["tipo"] = "y"                                               # mudou e não foi calculada de novo
    assert len(_paineis(g)) == 1


# --- pórticos só de barras ----------------------------------------------------------------------------------------------
def _limpo():
    g = galpao()
    g.e.pilares.clear()
    for p in g.e.pavimentos:
        p.vigas = []
    return g


def _pilar(g, nome, x, z0, z1, perfil=HP):
    q = bm.BarraMetalica(nome, inicio=(x, 0.0, z0), fim=(x, 0.0, z1), perfil=perfil, funcao=bm.PILAR)
    q.angulo = bm.giro_para(q.inicio, q.fim, (1.0, 0.0, 0.0))
    g.e.barras_metalicas.append(q)
    return q


def _viga(g, nome, a, b, carga, perfil=W):
    v = bm.BarraMetalica(nome, inicio=a, fim=b, perfil=perfil, funcao="Viga de cobertura", carga_permanente=carga)
    g.e.barras_metalicas.append(v)
    return v


def _duas_aguas(tg: float, perfil=HP, carga: float = 40.0):
    """Pórtico de 10 m com os pilares até o encontro dos eixos, a 4 m."""
    g = _limpo()
    for nome, x in (("A", 0.0), ("B", 10.0)):
        _pilar(g, nome, x, 0.0, 4.0, perfil)
        _viga(g, "R" + nome, (x, 0.0, 4.0), (5.0, 0.0, 4.0 + 5 * tg), carga)
    return g


@pytest.mark.parametrize("tg", [0.0, 0.10, 0.25, 0.60])
def test_beiral_com_a_viga_inclinada(tg):
    """O nó do beiral não some com a água: o painel recebe o momento do topo do pilar, dividido pela distância entre as mesas da viga ao longo dele."""
    g = _duas_aguas(tg)
    lista = _paineis(g)
    assert len(lista) == 2 and {x.situacao for x in lista} == {sm.NAO_ATENDE}
    x = lista[0]
    esforcos = lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False))
    [k] = esforcos.da_peca[x.pilar]
    e = esforcos.v._esforcos(k)
    j = esforcos.v._nomes_da(k).index(x.caso)
    M = max(abs(e[j, -1, m]) for m in (4, 5))                             # no nó
    V = max(abs(e[j, -1, m] - e[j, 0, m]) / esforcos.v.pecas[k].L for m in (4, 5))
    R = abs(e[j, -1, 0])
    # na face, a 123 mm do nó e 123·tg acima dele: a reação da viga alivia o momento e o empuxo V, para fora, o aumenta. A mesa de cima puxa Mf/h e o
    # empuxo tira V/2 dela; h é a distância entre as mesas ao longo do pilar, 300,3/cos
    Mf = M - R * FACE + V * FACE * tg
    assert x.conferencias[0].sd == pytest.approx(Mf / (BRACO * math.hypot(1.0, tg)) - V / 2, rel=5e-3)


def test_vigas_que_cortam_o_pilar_dos_dois_lados_do_corte():
    """O equilíbrio do nó: pelo que há acima do corte ou pelo que há abaixo, o cortante do painel é o mesmo, também na água inclinada."""
    for tg in (0.0, 0.15, 0.60):
        g = _limpo()
        _pilar(g, "A", 0.0, 0.0, 7.0)
        _pilar(g, "B", 6.0, 0.0, 7.0)
        _viga(g, "V", (0.0, 0.0, 3.0), (6.0, 0.0, 3.0 + 6 * tg), 20.0)
        _viga(g, "T", (0.0, 0.0, 7.0), (6.0, 0.0, 7.0), 5.0)
        p = ap._Paineis(sm.Verificador(g.projeto, g.e, lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False))))
        vistos = 0
        for i in p.linha:
            for pilar in p.v.prismas[i]:
                for mesas in p._grupos(pilar):
                    barras = p._barras(p.mesmos[p.linha[i]])
                    cima, baixo = p._niveis(pilar, barras, mesas)
                    partes = [p._do_pilar(pilar, barras, cima, 1), p._do_pilar(pilar, barras, baixo, -1), *(p._da_viga(m) for m in {m.no: m for m in mesas}.values())]
                    _n, valores = p.v.alinhar([x for x in partes if x])
                    F = sum(v[0] for v in valores)
                    M = sum(v[1] + np.cross(v[2] - valores[0][2], v[0]) for v in valores)
                    viga = next(b for b in g.e.barras_metalicas if b.id == mesas[0].no[0])
                    sobra = _q(g, viga) * FACE ** 2 / 2 * math.hypot(1.0, tg)          # a carga da viga entre o nó e a face, que o ponto dela não leva
                    assert np.abs(F[:, [0, 1]]).max() < 0.02 and np.abs(M).max() < 1.01 * sobra
                    vistos += 1
        assert vistos == 4


def test_vigas_opostas_em_que_os_momentos_se_somam():
    """70 kN/m para baixo de um lado e para cima do outro: as forças das mesas têm o mesmo sentido e se somam no painel."""
    g = _limpo()
    _pilar(g, "A", 0.0, 0.0, 7.0)
    b, c = _viga(g, "V1", (0.0, 0.0, 3.5), (2.0, 0.0, 3.5), 70.0), _viga(g, "V2", (0.0, 0.0, 3.5), (-2.0, 0.0, 3.5), -70.0)
    [x] = _paineis(g)
    # o peso próprio, que é para baixo dos dois lados, se anula
    M = sum(abs(_q(g, v)) for v in (b, c)) * (2.0 - FACE) ** 2 / 2
    assert x.situacao == sm.NAO_ATENDE and x.conferencias[0].sd == pytest.approx(M / BRACO, rel=0.01)


def test_enrijecedores_nas_duas_mesas_fecham_o_painel():
    """VS 550 × 64 (alma de 6,3 mm): VRd de 426,3 kN com kv = 5,34 e de 652,1 com kv = 20: com quatro chapas de 9,5 mm, a alma escoa inteira."""
    nome = "VS 550 × 64"
    p = pf.perfil(nome)
    vpl = 0.60 * 345 * p.h * p.tw / 1000 / 1.1
    esbelta = (p.h - 2 * p.tf) / p.tw
    sozinha = vpl * 1.10 * math.sqrt(5.34 * 200e3 / 345) / esbelta if esbelta <= 1.37 * math.sqrt(5.34 * 200e3 / 345) else \
        1.24 * (1.10 * math.sqrt(5.34 * 200e3 / 345) / esbelta) ** 2 * vpl

    def rd(alturas, t=9.5) -> float:
        g = _limpo()
        a = _pilar(g, "A", 0.0, 0.0, 7.0, nome)
        _viga(g, "V", (0.0, 0.0, 3.5), (2.0, 0.0, 3.5), 20.0)
        for z in alturas:
            for k in (1, -1):
                c = _ret(f"E{z}{k}", (0.0, k * (p.tw / 2000 + 0.05), z), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), 0.1, (p.h - 2 * p.tf) / 1000, t)
                g.e.chapas_metalicas.append(c)
                _soldar(g, a.id, c.id)
        [x] = _paineis(g)
        return x.conferencias[0].rd
    baixo, cima = 3.5 - BRACO / 2, 3.5 + BRACO / 2
    assert rd([]) == pytest.approx(sozinha, rel=2e-3)
    assert rd([baixo, cima]) == pytest.approx(vpl, rel=2e-3)              # a/h = 0,57: kv = 5 + 5/0,57² = 20
    assert rd([cima]) == pytest.approx(sozinha, rel=2e-3)                 # uma mesa só não fecha
    assert rd([baixo, cima], 5.0) == pytest.approx(sozinha, rel=2e-3)     # b/t = 20 > 13,5


def test_viga_baixinha_e_no_que_falha_nao_levam_os_outros(monkeypatch):
    g = _limpo()
    _pilar(g, "A", 0.0, 0.0, 7.0)
    v = _viga(g, "V", (0.0, 0.0, 3.5), (2.0, 0.0, 3.5), 5.0)
    nome = min((q for q in pf.catalogo().values() if q.forma in ("I", "U")), key=lambda q: q.h - q.tf).nome
    c = _viga(g, "C", (0.0, 0.0, 6.0), (-1.0, 0.0, 6.0), 0.1, nome)
    assert (pf.perfil(nome).h - pf.perfil(nome).tf) / 1000 <= sm.JUNTO_DA_MESA
    lista = {x.vigas: x for x in _paineis(g)}
    assert set(lista) == {(v.id,), (c.id,)} and all(x.situacao == sm.ATENDE for x in lista.values())
    certo = ap._Paineis._chapas
    monkeypatch.setattr(ap._Paineis, "_chapas", lambda self, pilar, secao, ss, aco: certo(self, pilar, secao, ss, aco) if ss[0] < 5 else {}["x"])
    lista = {x.vigas: x for x in _paineis(g)}
    assert lista[(v.id,)].situacao == sm.ATENDE and lista[(c.id,)].situacao == sm.SEM_CONTA and "falhou" in lista[(c.id,)].motivo


def test_pilar_emendado_no_no_tem_um_painel_so():
    g = _limpo()
    _pilar(g, "A1", 0.0, 0.0, 3.5)
    fino = _pilar(g, "A2", 0.0, 3.5, 7.0, "W 250 × 17,9")
    _viga(g, "V", (0.0, 0.0, 3.5), (2.0, 0.0, 3.5), 20.0)
    [x] = _paineis(g)
    assert x.pilar == fino.id                                             # vale a alma mais fina


def test_o_global_traz_a_alma_sem_nenhuma_solda():
    from estructo import execucao_global as eg
    from estructo import relatorios_resultados as rr
    from estructo.aco import relatorio as ra
    g = galpao()
    r = eg.executar(g.projeto, g.e, ("metalicas",), processos=1)
    assert not r.erros and not r.metalicas.soldas and len(r.metalicas.paineis) == 12
    assert "Alma dos pilares: 12 nós atendem" in ra.mensagem(r.metalicas)
    assert "<h2>Alma dos pilares nos nós</h2>" in rr.pagina("perfis", rr.Contexto(g.e, r, projeto=g.projeto))


# --- o enrijecedor ------------------------------------------------------------------------------------------------------
def test_enrijecedor_fino_ou_estreito_nao_atende():
    g, b, s, _altura = _enrijecido()
    feita = _do_par(g, b, s, 120.0)[0]
    assert [c.titulo for c in feita.conferencias if c.disposicao] == ["Largura mínima do enrijecedor", "Espessura mínima do enrijecedor", "Perna mínima do filete"]
    assert feita.situacao == sm.ATENDE
    for c in g.e.chapas_metalicas:
        c.espessura = 6.3                                                 # menos que 110/16 = 6,9
    feita = _do_par(g, b, s, 120.0)[0]
    ruim = [c for c in feita.conferencias if not c.ok]
    assert feita.situacao == sm.NAO_ATENDE and [c.titulo for c in ruim] == ["Espessura mínima do enrijecedor"]


# --- a mesa inclinada -----------------------------------------------------------------------------------------------------
TG = 0.10                                                                 # a mesa de dentro abre 100 mm por metro: 5,71°


def _pilar_variavel():
    """Prisma em pé, de fora reta em x = −0,15: 300 mm de altura no pé e 700 a 4 m. Mesas de 200 × 12,5, alma de 8."""
    def i(h):
        # o contorno do I com a mesa de fora em −150 mm
        c = pf.contorno(pf.na_altura(pf.perfil(pf.nome_variavel(300, 700, 200, 8, 12.5)), (h - 0.3) / 0.4))
        base = min(v for _u, v in c)
        return tuple((u, v - base - 0.15) for u, v in c)
    R = np.array([[0.0, 0.0, 1.0], [0.0, 1.0, 0.0], [1.0, 0.0, 0.0]])
    R[:, 1] = np.cross(R[:, 2], R[:, 0])
    return pa.PrismaDeAco("P", np.zeros(3), R, i(0.3), 0.0, 4.0, nome=pf.nome_variavel(300, 700, 200, 8, 12.5), secao1=i(0.7))


def test_borda_no_esquadro_encosta_na_mesa_inclinada():
    p, z, t = _pilar_variavel(), 2.0, 9.5
    dentro = -0.15 + 0.5 - 0.0125                                          # a face de dentro da mesa inclinada, a 2 m: 337,5 mm
    fora = -0.15 + 0.0125
    # a quina de baixo da borda toca a mesa; em cima sobram t·tg = 0,95 mm
    x1 = dentro - t / 2000 * TG
    c = _ret("E", ((fora + x1) / 2, 0.004 + 0.045, z), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), 0.090, x1 - fora, t)
    rs = cd.regioes(p, pa.da_chapa(c))
    assert sorted(round(r.abertura, 2) for r in rs) == [0.0, 0.0, pytest.approx(math.degrees(math.atan(TG)), abs=0.01)]
    [g] = cd.grupos(p, pa.da_chapa(c), ps.CONTORNO)
    inclinados = [q for q in g.cordoes if q.abertura]
    assert sum(q.comprimento for q in inclinados) == pytest.approx(2 * 0.090 + 0.0095, abs=1e-4)
    # diedro de 95,71°: garganta 6·cos(47,86°) = 4,026 mm, e não 4,243; a fresta de 0,95 mm não desconta
    assert inclinados[0].garganta(6.0) == pytest.approx(6 * math.cos(math.radians((90 + math.degrees(math.atan(TG))) / 2))) == pytest.approx(4.026, abs=2e-3)
    assert inclinados[0].fresta == pytest.approx(0.95, rel=1e-3)
    grossa = cd.Cordao(np.zeros(3), np.ones(3), np.ones(3), 10.0, (0, 0), abertura=10.0, fresta=2.0)
    assert grossa.garganta(8.0) == pytest.approx(6 * math.cos(math.radians(50)))
    # 25 mm de borda no esquadro a 12° abrem 5,3 mm na raiz, mais que os 5 do AWS D1.1; 20 mm, 4,25
    for t_, vale in ((25.0, False), (20.0, True)):
        aberto = cd.Cordao(np.zeros(3), np.array([0.0, 0.1, 0.0]), np.array([1.0, 0.0, 0.0]), t_ / 2, (0, 0), abertura=12.0, fresta=t_ * math.tan(math.radians(12)))
        conta = lambda: cd.verificar(cd.Grupo([aberto], True), ps.FILETE, 10.0, "E70XX", (A, A), [[1.0, 0.0, 0.0]], [[0.0, 0.0, 0.0]])  # noqa: B023, E731
        if vale:
            assert conta()[0][0].ok
        else:
            with pytest.raises(cd.SemConta, match="5 mm"):
                conta()
    # a 10 mm da mesa não encosta
    longe = _ret("L", ((fora + x1) / 2 - 0.005, 0.049, z), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), 0.090, x1 - fora - 0.010, t)
    assert not any(r.abertura for r in cd.regioes(p, pa.da_chapa(longe)))


def test_enrijecedor_no_pilar_de_altura_variavel():
    """Antes, «Não verificada»: a borda não se reconhecia como contato na mesa inclinada."""
    g, b, s, _altura = _enrijecido()
    g.e.pilares.clear()
    nome = pf.nome_variavel(300, 700, 200, 8, 12.5)
    q = bm.BarraMetalica("PV", inicio=(0.0, 0.0, 0.0), fim=(0.0, 0.0, 4.0), perfil=nome, funcao=bm.PILAR)
    q.angulo = bm.giro_para(q.inicio, q.fim, (1.0, 0.0, 0.0))
    g.e.barras_metalicas.append(q)
    [p] = pa.prismas(g.e, {q.id})
    z = b.inicio[2] + (0.310 - 0.0097) / 2
    faces = {}
    for lado in (1, -1):
        v0, v1 = sm.alturas(p, z - 9.5 / 2000)                            # a quina de baixo, que é a que toca
        faces[lado] = p.origem + p.R @ np.array([z, 0.0, (v1 - 0.0125) if lado > 0 else (v0 + 0.0125)])
    fora = p.R[:, 2]
    com_viga = 1 if fora[0] > 0 else -1
    b.inicio = (float((p.origem + p.R @ np.array([b.inicio[2], 0.0, sm.alturas(p, b.inicio[2])[1 if com_viga > 0 else 0]]))[0]), 0.0, b.inicio[2])
    meio, vao = (faces[1] + faces[-1]) / 2, float(np.linalg.norm(faces[1] - faces[-1]))
    lado = p.R[:, 1]
    chapas = [_ret(f"E{k}", tuple(np.array([meio[0], meio[1], z]) + k * (0.004 + 0.045) * lado), tuple(lado), tuple(fora), 0.090, vao, 9.5) for k in (1, -1)]
    g.e.chapas_metalicas[:] = chapas
    g.e.soldas_metalicas[:] = [ps.SoldaMetalica("SV", principal=q.id, secundarias=[b.id], perna=8.0),
                               ps.SoldaMetalica("SE", id=s.id, principal=q.id, secundarias=[c.id for c in chapas], perna=6.0, lados=ps.CONTORNO)]
    feitas = _do_par(g, b, s, 150.0, 0.0)
    assert len(feitas) == 2 and {x.situacao for x in feitas} <= {sm.ATENDE, sm.NAO_ATENDE}
    # 150/0,3003 = 499,5 kN, a 350 mm do topo, menos que a altura do pilar ali: a alma escoa com (2,5·12,5 + 9,7)·345·8 = 113,0 kN, menos que a flexão da
    # mesa (306,3). O resto, metade em cada chapa
    escoa = (2.5 * 12.5 + 9.7) * 345 * 8 / 1000
    solda = next(c for c in feitas[0].conferencias if c.titulo == "Metal da solda")
    assert [c.valor for c in solda.passos[:2]] == pytest.approx([150 / BRACO, escoa], rel=5e-3)
    assert solda.sd == pytest.approx((150 / BRACO - escoa) / 2 / (2 * 0.090 + 0.0095), rel=5e-3)
