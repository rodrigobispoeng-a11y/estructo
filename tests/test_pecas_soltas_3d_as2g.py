"""AS.2g: as peças do IFC que não são pilar nem viga do modelo (treliças, terças, U e cantoneiras) no 3D da tela. O galpão é sintético, e as contagens e
as medidas esperadas são as da montagem dele aqui."""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_ifc_advance_as2e import PILAR, X, _Advance, _gravar

from estructo.aplicacoes import metalica_soltas as ms
from estructo.bim import leitura_aco_ifc as la
from estructo.cena3d import Cena3D
from estructo.modelo import Obra, Projeto
from estructo.modelo import comandos as cm

U, L = "U 150x50x2,65mm", "L 50x50x3,00mm"
VAO, FILAS, PASSO, ALTO = 12000.0, (0.0, 5000.0, 10000.0, 15000.0), 1500.0, 6000.0
SOBE = 0.08                                                              # inclinação do banzo de cima
TERCAS = 9                                                               # a cada 1,5 m, com as dos beirais


def _u(h=150.0, b=50.0, t=2.65):
    return [(0, 0), (b, 0), (b, t), (t, t), (t, h - t), (b, h - t), (b, h), (0, h)]


def _l(b=50.0, t=3.0):
    return [(0, 0), (b, 0), (b, t), (t, t), (t, b), (0, b)]


def _barra(a, nome, contorno, p, q, lado=(0.0, 1.0, 0.0)):
    d = np.subtract(q, p)
    n = float(np.linalg.norm(d))
    a.produto("IfcMember", "Truss_Element", [a.extrudar(a.secao(nome, contorno), n)], tuple(p), tuple(d / n), lado, nome, material="A36")


def galpao(a):
    """Quatro pórticos de dois pilares com treliça de cantoneiras entre eles, vigas de travamento no topo dos pilares e terças em U por cima.
    Devolve quantas barras soltas pôs."""
    n = 0
    nos = [k * PASSO for k in range(int(VAO / PASSO) + 1)]

    def cima(x):
        return ALTO + 700.0 + SOBE * min(x, VAO - x)
    for y in FILAS:
        for x in (0.0, VAO):
            s = a.extrudar(a.secao_i(PILAR, 216.0, 206.0, 10.2, 17.4), ALTO + 700.0)
            a.produto("IfcColumn", "Column", [s], (x, y, 0.0), perfil=PILAR, material="A572-GR 50")
        for p, q in zip(nos, nos[1:]):
            _barra(a, L, _l(), (p, y, ALTO), (q, y, ALTO))
            _barra(a, L, _l(), (p, y, cima(p)), (q, y, cima(q)))
            de, ate = ((p, ALTO), (q, cima(q))) if (p / PASSO) % 2 == 0 else ((p, cima(p)), (q, ALTO))
            _barra(a, L, _l(), (de[0], y, de[1]), (ate[0], y, ate[1]))
            n += 3
    for y0, y1 in zip(FILAS, FILAS[1:]):
        for x in (0.0, VAO):
            a.viga(y1 - y0 - 240.0, (x, y0 + 120.0, ALTO - 155.0), z=(0.0, 1.0, 0.0), x=X, furos=False)
    for x in nos:
        _barra(a, U, _u(), (x, FILAS[0], cima(x) + 50.0), (x, FILAS[-1], cima(x) + 50.0), lado=(1.0, 0.0, 0.0))
        n += 1
    return n


@pytest.fixture(scope="module")
def lido(tmp_path_factory):
    a = _Advance()
    n = galpao(a)
    crua = la.ler_sem_marcas(_gravar(a, tmp_path_factory.mktemp("as2g")))
    crua.barras = []                                     # como as que não se ligam a nada: as outras são barras do modelo desde a AS.2i
    return la.montar(la.dar_marcas(crua), "Galpão")[0], n


class _Registro:
    """Guarda o que está no desenho, como o `RendererVTK`."""

    def __init__(self) -> None:
        self.p, self.fora, self.transparentes = {}, frozenset(), frozenset()

    def adicionar(self, p) -> None:
        self.p[p.id] = p

    def remover(self, i) -> None:
        self.p.pop(i, None)

    def definir_visibilidade(self, fora, transparentes, _opacidades) -> None:
        self.fora, self.transparentes = fora, transparentes

    def soltas(self) -> list:
        return [p for p in self.p.values() if p.tipo == ms.TIPO]

    def __getattr__(self, _nome):
        return lambda *a, **k: None


def test_as_pecas_soltas_viram_solidos_no_lugar(lido):
    e, n = lido
    assert (len(e.pilares), sum(len(p.vigas) for p in e.pavimentos), n) == (8, 6, 4 * 24 + TERCAS)
    soltas = ms.solidos(e)
    assert sum(s.pecas for s in soltas) == n and ms.tem_soltas(e)
    x0, y0, z0 = np.min([s.caixa[:3] for s in soltas], axis=0)
    x1, y1, z1 = np.max([s.caixa[3:] for s in soltas], axis=0)
    assert (y0, y1) == pytest.approx((0.0, 15.05), abs=0.06) and z0 == pytest.approx(5.95, abs=0.06)
    assert z1 == pytest.approx(6.7 + 0.08 * 6 + 0.05 + 0.15, abs=0.16) and x0 > -0.2 and x1 < 12.2


def test_a_malha_e_fechada_e_tem_o_volume_das_barras(lido):
    """Teorema da divergência: a soma sai positiva e igual a área × comprimento só com todas as faces, viradas para fora."""
    e, _n = lido
    volume = 0.0
    for s in ms.solidos(e):
        a, b, c = (s.vertices[s.triangulos[:, k]] for k in range(3))
        volume += float(np.einsum("ij,ij->", a, np.cross(b, c)) / 6)
    area_u, area_l = 150 * 2.65 + 2 * (50 - 2.65) * 2.65, 50 * 3.0 + 47 * 3.0
    banzo = 8 * 1500.0 * (1 + math.hypot(1, SOBE))
    diagonal = sum(math.hypot(1500.0, 700.0 + SOBE * h) for h in (1500, 1500, 4500, 4500, 4500, 4500, 1500, 1500))
    esperado = TERCAS * 15000.0 * area_u + 4 * area_l * (banzo + diagonal)
    assert volume * 1e9 == pytest.approx(esperado, rel=1e-3)


def test_guardadas_enquanto_a_peca_e_a_mesma(lido):
    e, _n = lido
    antes = ms.solidos(e)
    assert ms.solidos(e) is antes
    lugar = next(x for p in e.detalhamentos_metalicos[0].pecas for x in p.lugares if not x.elemento_id)
    era, lugar.origem = lugar.origem, (lugar.origem[0] + 100.0, *lugar.origem[1:])
    try:
        assert ms.solidos(e) is not antes
    finally:
        lugar.origem = era


def test_na_cena_ficam_a_parte_dos_elementos(lido):
    e, n = lido
    r = _Registro()
    cena = Cena3D(r)
    cena.carregar(e)
    ident = ms.id_das_soltas(e.detalhamentos_metalicos[0])
    assert sum(p.pecas for p in r.soltas()) == n and ident not in cena.por_elemento and ident not in r.fora
    assert any(p.tipo == ms.TIPO for p in cena.desenhados()) and not any(p.tipo == ms.TIPO for p in cena.mostrados())
    cena.isolar([e.pilares[0].id])
    assert ident in r.fora and not cena.soltas_a_vista()
    cena.mostrar_tudo()
    assert ident not in r.fora
    cena.definir_solido("transparente")
    assert ident in r.transparentes
    cena.definir_solido("desligado")
    assert ident in r.fora
    cena.definir_solido("normal")
    cena.ligar_soltas(False)
    assert not r.soltas()
    cena.ligar_soltas(True)
    assert sum(p.pecas for p in r.soltas()) == n
    cena.carregar_solidos([])
    assert not r.soltas()


def test_apagar_o_detalhamento_e_desfazer(lido):
    from dataclasses import replace
    e, n = lido
    r = _Registro()
    cena = Cena3D(r)
    cena.carregar(e)
    d = e.detalhamentos_metalicos[0]
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    menos = replace(d, pecas=[p for p in d.pecas if p.partes[0].nome != U and not p.partes[0].nome.startswith("U ")])
    dif = cm.Diferenca("Tirar as terças", e.id, alterados=(cm.Entrada(d.id, "DetalhamentoMetalico", "", antes=replace(d), depois=menos),))
    h.executar(dif)
    cena.aplicar(dif)
    assert sum(p.pecas for p in r.soltas()) == n - TERCAS
    h.desfazer()
    cena.aplicar(dif.inversa())
    assert sum(p.pecas for p in r.soltas()) == n


def test_edificio_sem_ifc_nao_tem_pecas_soltas():
    from tools.bench.capturar_met21b import galpao as do_programa
    _p, e = do_programa()
    assert ms.solidos(e) == () and not ms.tem_soltas(e)


def test_o_pavimento_e_a_forma(lido):
    """A treliça e a terça são do nível que seguram; trocar só a forma da peça refaz o sólido."""
    e, n = lido
    assert {s.pavimento_id for s in ms.solidos(e)} == {max(e.pavimentos, key=lambda p: p.cota).id}
    baixo = next(x for p in e.detalhamentos_metalicos[0].pecas for x in p.lugares if not x.elemento_id)
    era, baixo.origem = baixo.origem, (*baixo.origem[:2], -900.0)
    por_pavimento = {s.pavimento_id: s.pecas for s in ms.solidos(e)}
    baixo.origem = era
    assert por_pavimento[min(e.pavimentos, key=lambda p: p.cota).id] == 1 and sum(por_pavimento.values()) == n
    antes = ms.solidos(e)
    parte = next(p for p in e.detalhamentos_metalicos[0].pecas if not p.lugares[0].elemento_id and p.partes[0].tipo == "Perfil").partes[0]
    faces, parte.faces = parte.faces, [list(f) for f in parte.faces]
    assert ms.solidos(e) is not antes
    parte.faces = faces


def test_carga_em_segundo_plano_copia_e_niveis(lido, monkeypatch):
    e, n = lido
    r = _Registro()
    cena = Cena3D(r)
    cena.recorte_em_segundo_plano = True
    cena.carregar(e)
    assert cena.carga_pendente() and not r.soltas()
    cena.iniciar_recorte()
    cena.concluir_recorte(esperar=True)
    assert sum(p.pecas for p in r.soltas()) == n
    copia = Cena3D(rc := _Registro())
    copia.carregar_como(cena)
    assert sum(p.pecas for p in rc.soltas()) == n
    cotas = [p.cota for p in e.pavimentos]
    for p in e.pavimentos:
        p.cota += 100.0
    ordem = sorted(e.pavimentos, key=lambda p: p.cota)
    cena.aplicar(cm.Diferenca("Níveis", e.id, niveis=(tuple(ordem), tuple(ordem))))
    assert {p.pavimento_id for p in r.soltas()} == {ordem[0].id}                              # todas abaixo do primeiro nível
    for p, z in zip(e.pavimentos, cotas):
        p.cota = z


@pytest.fixture
def janela(lido, qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.resize(1200, 800)
    j.definir_projeto(Projeto(obra=Obra("T"), edificios=[lido[0]]))
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    v = j.vista_principal.vista3d
    v.em_dia()
    v.enquadrar(None)
    v.desenhar()
    return j


def test_liga_e_desliga_na_janela(lido, janela):
    v, n = janela.vista_principal.vista3d, lido[1]
    a = v.acoes_exatas["soltas"]
    assert a.isChecked() and a.isVisible() and sum(p.pecas for p in v.cena.soltas) == n
    a.trigger()
    assert not v.cena.soltas and not a.isChecked()
    a.trigger()
    assert v.cena.soltas


def test_o_clique_passa_pela_peca_solta(lido, janela):
    """De cima, a terça do beiral cobre a viga: o ponto escolhe a mesma viga com e sem ela, opaca, transparente e com o mapa de resultados."""
    v = janela.vista_principal.vista3d
    r = v.renderer
    v.cena.vista_padrao("topo")
    v.enquadrar(None)
    v.desenhar()
    viga = lido[0].pavimentos[-1].vigas[0] if lido[0].pavimentos[-1].vigas else next(x for p in lido[0].pavimentos for x in p.vigas)
    c = v.cena.caixa(v.cena.prismas_de(viga.id))
    pontos = [r.ponto_na_tela((x, (c[1] + c[4]) / 2, c[5])) for x in np.linspace(c[0], c[3], 7)[1:-1]]

    def escolhidos() -> list:
        v.desenhar()
        return [r.escolher(round(x), round(y), raio=0) for x, y in pontos]
    v.cena.ligar_soltas(False)
    sem = escolhidos()
    assert viga.id in sem
    v.cena.ligar_soltas(True)
    assert escolhidos() == sem
    v.cena.definir_solido("transparente")
    assert escolhidos() == sem
    v.cena.definir_solido("normal")
    v.cena.definir_mapa({viga.id: (1.0, 0.0, 0.0)})
    assert viga.id in escolhidos() and ms.id_das_soltas(lido[0].detalhamentos_metalicos[0]) in r.apagados
    v.cena.definir_mapa(None)


def test_mede_na_peca_solta(lido, janela):
    """De cima, a medida cai na mesa da terça da cumeeira (6,70 + 0,08 × 6 m, com a base 5 cm acima do banzo), opaca ou transparente."""
    v = janela.vista_principal.vista3d
    v.cena.vista_padrao("topo")
    v.enquadrar(None)
    pontos = [(6.0 + dx, 7.5, 7.23) for dx in np.linspace(-0.15, 0.15, 13)]

    def cotas() -> list:
        v.desenhar()
        achados = [v.renderer.ponto_na_superficie(*map(round, v.renderer.ponto_na_tela(p))) for p in pontos]
        return [a[0][2] for a in achados if a is not None]
    for solido in ("normal", "transparente"):
        v.cena.definir_solido(solido)
        assert cotas() and all(7.2 < z < 7.4 for z in cotas()), solido
        assert v.renderer.escolher(*map(round, v.renderer.ponto_na_tela(pontos[6]))) is None
    v.cena.definir_solido("normal")
    v.cena.ligar_soltas(False)
    assert not cotas()
    v.cena.ligar_soltas(True)


def test_o_corte_e_o_enquadrar_contam_com_elas(lido, janela):
    from estructo.cena3d import CaixaCorte
    v = janela.vista_principal.vista3d
    assert v._caixa_mostrada()[5] > max(p.z1 for p in v.cena.mostrados()) + 0.3  # noqa: SLF001
    com = v.cena.camera
    v.cena.ligar_soltas(False)
    v.cena.enquadrar()
    assert v.cena.camera != com
    v.cena.ligar_soltas(True)
    v.cena.cortar(CaixaCorte((-1.0, 4.0, -1.0), (13.0, 16.0, 9.0)))
    v.desenhar()
    faces = {i for x in v.renderer.lotes_corte for i in x.elementos}
    assert faces and not any(i.startswith("soltas-") for i in faces)                        # cortadas sem a face cheia
    v.cena.cortar(None)


def test_entram_no_render_e_no_corte_dele(lido):
    from estructo.cena3d import CaixaCorte
    from estructo_ui.vista3d.renderizar import malhas_dos_prismas
    e, _n = lido
    soltas = list(ms.solidos(e))
    inteira, = malhas_dos_prismas(soltas)
    assert len(inteira.triangulos) == sum(len(s.triangulos) for s in soltas)
    cortadas = malhas_dos_prismas(soltas, CaixaCorte((-1.0, 4.0, 0.0), (13.0, 16.0, 9.0)))
    assert min(np.asarray(m.vertices)[np.asarray(m.triangulos)][..., 1].min() for m in cortadas) == pytest.approx(4.0, abs=1e-3)
