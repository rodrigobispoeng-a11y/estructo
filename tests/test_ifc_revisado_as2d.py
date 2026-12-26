"""AS.2d: o IFC de fabricação revisado, lido por cima do edifício da revisão anterior: as peças ficam com o id, a marca e o nome do detalhe. Os
arquivos são sintéticos (`ifc_metalico_sintetico`) e o que se espera é o que muda de um para o outro."""
from __future__ import annotations

import copy
import math

import ifc_metalico_sintetico as si
import pytest

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import numerar_pecas as np_
from estructo.aplicacoes import revisar_ifc as ri
from estructo.bim import leitura_aco_ifc as la
from estructo.modelo import Obra, Projeto, arquivo
from estructo.modelo import comandos as cm
from estructo.modelo import marcas_fixas as mf
from estructo.modelo import pecas_detalhadas as pd

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
W = "W310X38.70"
ACO = "A572-GR50"


DO_PILAR = 10.0                  # mm: a chapa com os furos do nó, soldada na mesa do pilar


def _pilar(a, x, y, marca="OB-PL1", altura=si.ALTURA, placa=25.0, topo=2900.0):
    a.corpo("IfcColumn", W, si._i(), altura, (x, y, 0), Z, (0, -1, 0), si._marcas(marca, "OB-1", W, ACO))
    a.corpo("IfcPlate", f"PLATE 400x300x{placa:g}", si._ret(400, 300), placa, (x, y, -placa), Z, X, si._marcas(marca, "OB-10", f"PLATE 400x300x{placa:g}", "A36"),
            si.FUROS_DA_BASE, si.FURO_DA_BASE)
    lado = 1 if x % 12000 < 3000 else -1
    a.corpo("IfcPlate", "PLATE 350x165x10", si._ret(350, 165), DO_PILAR, (x + lado * (si.H / 2 + (0 if lado > 0 else DO_PILAR)), y, topo - si.H / 2), X, Z,
            si._marcas(marca, "OB-30", "PLATE 350x165x10", "A36"), si.FUROS_DE_TOPO, si.FURO_DE_TOPO)


def _viga(a, x, y, marca, t=16.0, topo=2900.0, vao=si.VAO, peca="OB-2"):
    """Do pilar em x ao pilar em x + vão, com chapa de topo de `t` mm e quatro parafusos em cada ponta."""
    e, z = x + si.H / 2 + DO_PILAR, topo - si.H / 2
    comprimento = vao - si.H - 2 * (t + DO_PILAR)
    a.corpo("IfcBeam", W, si._i(), comprimento, (e + t, y, z), X, Y, si._marcas(marca, peca, W, ACO))
    for px_ in (e, x + vao - si.H / 2 - DO_PILAR - t):
        a.corpo("IfcPlate", f"PLATE 350x165x{t:g}", si._ret(350, 165), t, (px_, y, z), X, Z, si._marcas(marca, "OB-20", f"PLATE 350x165x{t:g}", "A36"),
                si.FUROS_DE_TOPO, si.FURO_DE_TOPO)
    for px_, dx in ((e + t, -1), (x + vao - si.H / 2 - DO_PILAR - t, 1)):
        for fz, fy in si.FUROS_DE_TOPO:
            a.corpo("IfcBuildingElementProxy", "BOLT (A) 19.05 X 50.8", si._ret(30, 30), 12.0, (px_, y + fy, z + fz), (dx, 0, 0), Y, {})


def _obra(a, filas=3, t=None, sem=(), extra=False, ordem=1, dx=0.0):
    """Pórticos a cada 5 m. `t`: {fila: espessura da chapa de topo}; `sem`: filas sem a viga; `extra`: mais um pórtico, antes dos outros no arquivo."""
    t = t or {}
    if extra:
        _pilar(a, dx, -5000.0), _pilar(a, dx + si.VAO, -5000.0), _viga(a, dx, -5000.0, "OB-VG9")
    for k in range(filas)[::ordem]:
        _pilar(a, dx, 5000.0 * k), _pilar(a, dx + si.VAO, 5000.0 * k)
        if k not in sem:
            _viga(a, dx, 5000.0 * k, f"OB-VG{k + 1}" if t.get(k) else "OB-VG1", t.get(k, 16.0))


def _crua(tmp_path, monta, nome="x.ifc"):
    a = si._Arquivo()
    monta(a)
    a.f.write(str(tmp_path / nome))
    return la.ler_sem_marcas(str(tmp_path / nome))


def _primeira(tmp_path, monta=_obra):
    e, _ = la.montar(la.dar_marcas(_crua(tmp_path, monta, "r0.ifc")), "Obra")
    p = Projeto(obra=Obra("Teste", autores=["Autor"]), edificios=[e])
    return e, cm.Historico(p)


def _ids(e):
    return {(round(p.x, 2), round(p.y, 2)): p.id for p in e.pilares}, {round(v.pontos[0][1], 2): v.id for p in e.pavimentos for v in p.vigas}


def _revisar(e, h, crua):
    r = ri.revisar(e, crua)
    assert not r.niveis_mudam
    h.executar(r.diferenca())
    return r


def _pecas(e):
    return {(p.marca, len(p.lugares)) for p in e.detalhamentos_metalicos[0].pecas if p.elemento != pd.AVULSA}


def _muda(r):
    return {(m.marca, m.o_que, m.peca, m.quantidade) for m in r.mudancas}


def test_o_mesmo_arquivo_em_outra_ordem_nao_muda_nada(tmp_path):
    e, h = _primeira(tmp_path)
    r = ri.revisar(e, _crua(tmp_path, lambda a: _obra(a, ordem=-1)))
    assert not r.mudancas and not r.avisos and r.iguais == 9
    dif = r.diferenca()
    assert not dif.criados and not dif.apagados and {x.tipo for x in dif.alterados} <= {"DetalhamentoMetalico"}


def test_peca_que_muda_sai_e_chega_ficam_as_outras_com_o_id(tmp_path):
    """Sai a viga da fila 2, chega um pórtico novo e a chapa de topo da fila 1 passa de 16 para 19 mm."""
    e, h = _primeira(tmp_path, lambda a: _obra(a, t={0: 16.0, 1: 16.0, 2: 16.0}))
    pilares, vigas = _ids(e)
    retrato = repr(e)
    r = _revisar(e, h, _crua(tmp_path, lambda a: _obra(a, t={0: 19.0, 1: 16.0, 2: 16.0}, sem=(1,), extra=True)))
    assert _muda(r) == {("VG1", ri.MUDOU, "Viga", 1), ("20", ri.MUDOU, "Chapa", 1), ("VG2", ri.SAIU, "Viga", 1), ("VG9", ri.NOVA, "Viga", 1), ("PL1", ri.NOVA, "Pilar", 2)}
    texto = next(m.texto for m in r.mudancas if m.marca == "VG1")
    assert "16" in texto and "19" in texto
    p2, v2 = _ids(e)
    assert all(p2[k] == i for k, i in pilares.items()) and len(p2) == len(pilares) + 2
    assert {k: v for k, v in v2.items() if k >= 0} == {0.0: vigas[0.0], 10.0: vigas[10.0]} and -5.0 in v2
    assert not pd.vencidos(e, e.detalhamentos_metalicos[0])
    assert _pecas(e) == {("PL1", 8), ("VG1", 1), ("VG3", 1), ("VG9", 1)}
    f = fb.fabricacao(e)
    assert {m.marca: m.quantidade for m in f.vigas} == {"VG1": 1, "VG3": 1, "VG9": 1} and sum(f.parafusos.values()) == 24
    nomes = [x.nome for x in e.pilares]
    assert len(set(nomes)) == len(nomes) == 8
    h.desfazer()
    assert repr(e) == retrato


def test_nome_do_detalhe_e_da_base_seguem_com_o_no(tmp_path):
    """Três ligações diferentes (16, 19 e 22 mm). Sem a primeira, a numeração do zero daria outros números às duas que ficam."""
    e, h = _primeira(tmp_path, lambda a: _obra(a, t={0: 16.0, 1: 19.0, 2: 22.0}))
    h.executar(np_.numerar(e))

    def onde():
        obra = md.montar(e, ())
        return {tuple(sorted(i.split("#")[0] for i in g.lugares[0].split("+"))): g.nome for g in obra.nomes.grupos if g.classe == mf.NO}
    antes = onde()
    assert len(antes) == 3 and len(set(antes.values())) == 3
    _pilares, vigas = _ids(e)
    _revisar(e, h, _crua(tmp_path, lambda a: _obra(a, t={0: 16.0, 1: 19.0, 2: 22.0}, sem=(0,), ordem=-1)))
    depois = onde()
    assert depois == {k: v for k, v in antes.items() if vigas[0.0] not in k}
    do_zero = {g.nome for g in md.montar(e, (), do_zero=True).nomes.grupos if g.classe == mf.NO}
    assert do_zero != set(depois.values())                    # é a guardada que segura os nomes


def test_obra_com_desenhos_e_sem_numerar_guarda_os_nomes_antes(tmp_path):
    from estructo.desenho import etapas_detalhamento as etapas
    e, h = _primeira(tmp_path, lambda a: _obra(a, filas=2, t={0: 16.0, 1: 19.0}))
    h.executar(etapas.estrutura_metalica(h.projeto, e).diferenca)
    _p, vigas = _ids(e)
    antes = {g.nome for g in md.montar(e, ()).nomes.grupos if g.classe == mf.NO and any(vigas[5.0] in x for x in g.lugares)}
    assert mf.da(e) is None
    r = _revisar(e, h, _crua(tmp_path, lambda a: _obra(a, filas=2, t={0: 16.0, 1: 22.0}, sem=(0,))))
    assert mf.da(e) is not None
    assert {g.nome for g in md.montar(e, ()).nomes.grupos if g.classe == mf.NO} == antes
    # o desenho da viga que mudou fica por refazer; o do pilar, que não mudou, não
    velhos = {d.nome for d in e.documentos if d.desatualizado}
    assert {"VG2", "Chapa 20"} <= velhos and "PL1" not in velhos
    assert ("VG2", ri.MUDOU, "Viga", 1) in _muda(r)


def test_marca_que_o_programa_deu_continua(tmp_path):
    """O arquivo sem marcas: VG1 e VG2 são do programa. Na revisão a VG2 vem primeiro, a VG1 sai e chega outra diferente."""
    def monta(comprimentos):
        def m(a):
            for y, c in comprimentos:
                a.corpo("IfcBeam", W, si._i(), c, (0, y, 2745), X, Y, {"Grade": ACO})
                a.corpo("IfcColumn", W, si._i(), si.ALTURA, (-160, y, 0), Z, (0, -1, 0), {"Grade": ACO})
        return m
    e, h = _primeira(tmp_path, monta([(0, 5000), (4000, 5500)]))
    por_y = {round(x.origem[1]): p.marca for p in e.detalhamentos_metalicos[0].pecas if p.elemento == pd.VIGA for x in p.lugares}
    assert por_y == {0: "VG1", 4000: "VG2"}
    r = _revisar(e, h, _crua(tmp_path, monta([(8000, 5200), (4000, 5500)])))
    d = e.detalhamentos_metalicos[0]
    assert {round(x.origem[1]): p.marca for p in d.pecas if p.elemento == pd.VIGA for x in p.lugares} == {4000: "VG2", 8000: "VG3"}
    assert "VG1" in d.aposentadas and ("VG1", ri.SAIU, "Viga", 1) in _muda(r)
    # na terceira revisão volta uma viga de 4.800: o número 1 não se usa de novo
    _revisar(e, h, _crua(tmp_path, monta([(0, 4800), (4000, 5500), (8000, 5200)])))
    assert {round(x.origem[1]): p.marca for p in e.detalhamentos_metalicos[0].pecas if p.elemento == pd.VIGA for x in p.lugares} == {0: "VG4", 4000: "VG2", 8000: "VG3"}


def test_peca_sem_marca_que_muda_no_lugar_fica_com_a_dela(tmp_path):
    def monta(*cs):
        def m(a):
            for k, c in enumerate(cs):
                a.corpo("IfcBeam", W, si._i(), c, (0, 4000 * k, 2745), X, Y, {"Grade": ACO})
                a.corpo("IfcColumn", W, si._i(), si.ALTURA, (-160, 4000 * k, 0), Z, (0, -1, 0), {"Grade": ACO})
        return m
    e, h = _primeira(tmp_path, monta(5000, 5500))
    r = _revisar(e, h, _crua(tmp_path, monta(5100, 5500)))
    assert {round(x.origem[1]): p.marca for p in e.detalhamentos_metalicos[0].pecas if p.elemento == pd.VIGA for x in p.lugares} == {0: "VG1", 4000: "VG2"}
    assert ("VG1", ri.MUDOU, "Viga", 1) in _muda(r)
    assert "5.000 mm → 5.100 mm" in next(m.texto for m in r.mudancas if m.marca == "VG1")


def test_letra_da_marca_repetida_fica_na_mesma_peca(tmp_path):
    """Duas vigas diferentes com a marca VG1: a segunda é VG1-A. Lidas na outra ordem, cada uma continua com a sua; e a que sobra sozinha também."""
    def monta(filas):
        return lambda a: [f(a) for k, t in filas for f in (lambda a, k=k: (_pilar(a, 0, 5000.0 * k), _pilar(a, si.VAO, 5000.0 * k)),
                                                          lambda a, k=k, t=t: _viga(a, 0, 5000.0 * k, "OB-VG1", t))]
    e, h = _primeira(tmp_path, monta([(0, 16.0), (1, 22.0)]))

    def marcas():
        return {round(x.origem[1]): p.marca for p in e.detalhamentos_metalicos[0].pecas if p.elemento == pd.VIGA for x in p.lugares}
    antes = marcas()
    assert antes == {0: "VG1", 5000: "VG1-A"}
    r = _revisar(e, h, _crua(tmp_path, monta([(1, 22.0), (0, 16.0)])))
    assert marcas() == antes and not r.mudancas
    _revisar(e, h, _crua(tmp_path, monta([(1, 22.0)])))
    assert marcas() == {5000: "VG1-A"}


def test_marca_trocada_no_arquivo_vale_a_do_arquivo_e_avisa(tmp_path):
    e, h = _primeira(tmp_path, lambda a: _obra(a, filas=2, t={0: 16.0, 1: 19.0}))

    def outra(a):
        for k, (m, t) in enumerate((("OB-VG7", 16.0), ("OB-VG2", 19.0))):
            _pilar(a, 0, 5000.0 * k), _pilar(a, si.VAO, 5000.0 * k), _viga(a, 0, 5000.0 * k, m, t)
    _p, vigas = _ids(e)
    r = _revisar(e, h, _crua(tmp_path, outra))
    assert [(m.marca, m.o_que, m.texto) for m in r.mudancas] == [("VG7", ri.OUTRA_MARCA, "era VG1")]
    assert _ids(e)[1] == vigas and "VG1" in e.detalhamentos_metalicos[0].aposentadas


@pytest.mark.parametrize("no_arquivo", [False, True])
def test_o_que_mudou_no_programa(tmp_path, no_arquivo):
    """A viga da fila 0 trocada de perfil no programa. Igual no arquivo novo, fica a troca; encurtada nele, vale o arquivo. A apagada continua de fora."""
    e, h = _primeira(tmp_path)
    _p, vigas = _ids(e)
    h.executar(cm.alterar(e, vigas[0.0], perfil="W 360 × 44,6"))
    h.executar(cm.apagar(e, [vigas[10.0]]))

    def monta(a):
        for k in range(3):
            _pilar(a, 0, 5000.0 * k), _pilar(a, si.VAO, 5000.0 * k), _viga(a, 0, 5000.0 * k, "OB-VG1", topo=2850.0 if no_arquivo and not k else 2900.0)
    r = _revisar(e, h, _crua(tmp_path, monta))
    v = next(v for p in e.pavimentos for v in p.vigas if v.id == vigas[0.0])
    assert v.perfil == ("W 310 × 38,7" if no_arquivo else "W 360 × 44,6") and vigas[10.0] not in set(_ids(e)[1].values())
    assert pd.vencidos(e, e.detalhamentos_metalicos[0]) == {vigas[10.0]} | (set() if no_arquivo else {vigas[0.0]})
    assert any(("voltam a ser os do arquivo: V" if no_arquivo else "ficam como estão no programa: V") in a for a in r.avisos)
    assert any("continuam de fora" in a for a in r.avisos)


def test_carga_e_grupo_da_viga_continuam(tmp_path):
    from estructo.modelo.elementos import CargaAplicada
    e, h = _primeira(tmp_path, lambda a: _obra(a, t={0: 16.0, 1: 16.0, 2: 16.0}))
    _p, vigas = _ids(e)
    h.executar(cm.alterar(e, vigas[0.0], cargas=[CargaAplicada()], grupo_perfil="VIGAS"))
    h.executar(cm.alterar(e, vigas[5.0], grupo_perfil="VIGAS"))
    _revisar(e, h, _crua(tmp_path, lambda a: _obra(a, t={0: 25.0, 1: 16.0, 2: 16.0})))
    v = next(v for p in e.pavimentos for v in p.vigas if v.id == vigas[0.0])
    assert len(v.cargas) == 1 and v.grupo_perfil == "VIGAS"


def test_edificio_que_andou_no_programa_fica_onde_esta(tmp_path):
    e, h = _primeira(tmp_path)
    h.executar(cm.transformar_edificio(e, 12.0, -7.0, math.radians(30)))
    lugares = [(p.id, p.x, p.y) for p in e.pilares]
    crua = _crua(tmp_path, lambda a: _obra(a, extra=True))
    onde = ri.encaixe(e, crua)
    assert onde.mesmo and math.degrees(onde.angulo) == pytest.approx(30.0, abs=1e-3)
    r = _revisar(e, h, crua)
    assert _muda(r) == {("PL1", ri.NOVA, "Pilar", 2), ("VG9", ri.NOVA, "Viga", 1)}
    assert [(p.id, p.x, p.y) for p in e.pilares][:6] == lugares and not pd.vencidos(e, e.detalhamentos_metalicos[0])


def test_pavimento_que_chega_e_pavimento_que_anda(tmp_path):
    """A cobertura sobe de 2,90 para 3,10 m e chega um nível a 1,50 m: os pavimentos de antes ficam com o id."""
    e, h = _primeira(tmp_path, lambda a: _obra(a, filas=2))
    cobertura = e.pavimentos[1].id

    def monta(a):
        for k in range(2):
            _pilar(a, 0, 5000.0 * k, altura=3200.0), _pilar(a, si.VAO, 5000.0 * k, altura=3200.0), _viga(a, 0, 5000.0 * k, "OB-VG1", topo=3100.0)
        _viga(a, 0, 0.0, "OB-VG2", topo=1500.0)
    antes = _ids(e)
    r = ri.revisar(e, _crua(tmp_path, monta))
    assert r.niveis_mudam
    novo = r.com_os_niveis()
    assert [(round(p.cota, 3), round(p.pe_direito, 3)) for p in novo.pavimentos[1:]] == [(1.5, pytest.approx(1.5, abs=0.03)), (3.1, 1.6)]
    assert novo.pavimentos[2].id == cobertura and len(e.pavimentos) == 2
    from estructo_ui.janelas.edificio import SubstituirEdificio
    SubstituirEdificio(h.projeto, e, novo).redo()
    h = cm.Historico(h.projeto)
    h.executar(r.diferenca())
    assert _ids(e)[0] == antes[0] and [len(p.vigas) for p in e.pavimentos] == [0, 1, 2]
    assert not pd.vencidos(e, e.detalhamentos_metalicos[0]) and all(len(p.lances) == 2 for p in e.pilares)


def test_outra_obra_nao_e_revisao(tmp_path):
    e, _h = _primeira(tmp_path)

    def outra(a):
        for k in range(3):
            _pilar(a, 20000.0 + 7000 * k, 1000.0 + 3300 * k * k, marca="ZZ-P1"), _pilar(a, 31000.0 + 900 * k, 2000.0 + 4100 * k, marca="ZZ-P1")
    crua = _crua(tmp_path, outra)
    assert not ri.encaixe(e, crua).mesmo and ri.candidato([e], crua) is None
    copia = copy.deepcopy(e)
    mesma = _crua(tmp_path, _obra)
    assert ri.candidato([e, copia], mesma, copia)[0] is copia


def test_grava_e_le_as_aposentadas(tmp_path):
    e, h = _primeira(tmp_path, lambda a: _obra(a, t={0: 16.0, 1: 19.0, 2: 22.0}))
    _revisar(e, h, _crua(tmp_path, lambda a: _obra(a, t={0: 16.0, 1: 19.0, 2: 22.0}, sem=(1,))))
    arquivo.salvar(h.projeto, tmp_path / "p.estructo")
    d = arquivo.abrir(tmp_path / "p.estructo").edificios[0].detalhamentos_metalicos[0]
    assert d.aposentadas == ["VG2"]


def test_na_tela_atualiza_e_desfaz(tmp_path, qtbot, monkeypatch):
    pytest.importorskip("PySide6")
    from estructo_ui.janelas.revisao_ifc import JanelaRevisaoIFC
    from estructo_ui.principal import edificio_do_ifc
    from tests.test_peca_pre_moldada_tela_pre4 import _janela_com
    e, _h = _primeira(tmp_path, lambda a: _obra(a, t={0: 16.0, 1: 16.0, 2: 16.0}))
    j = _janela_com(qtbot, _h.projeto)
    e = j.projeto.edificios[0]
    _crua(tmp_path, lambda a: _obra(a, t={0: 19.0, 1: 16.0, 2: 16.0}, sem=(1,), extra=True), "r1.ifc")
    vistas = []

    def perguntar(janela, arquivo_, revisao):
        d = JanelaRevisaoIFC(arquivo_, revisao, janela)
        qtbot.addWidget(d)
        vistas.append(d)
        return "atualizar"
    monkeypatch.setattr(edificio_do_ifc, "perguntar", perguntar)
    antes, pilares = repr(e), {p.id for p in e.pilares}
    assert edificio_do_ifc.importar(j, str(tmp_path / "r1.ifc")) and len(j.projeto.edificios) == 1
    d = vistas[0]
    assert d.barra.botao_aplicar.text() == "Atualizar" and d.barra.botao_aplicar.isEnabled()
    assert d.resumo.text() == "7 peças continuam iguais; 1 mudou, 3 novas, 1 saiu, 1 marca de chapa com outra medida."
    assert [d.tabela.item(r, 0).text() for r in range(d.tabela.rowCount())] == ["20", "VG1", "PL1", "VG9", "VG2"]
    d.outro.setChecked(True)
    assert d.barra.botao_aplicar.text() == "Criar"
    assert pilares < {p.id for p in e.pilares} and len(e.pilares) == 8
    j.pilha_desfazer.undo()
    assert repr(e) == antes
    # o mesmo arquivo que o edifício já tem: não há o que atualizar
    j.pilha_desfazer.redo()
    assert edificio_do_ifc.importar(j, str(tmp_path / "r1.ifc"))
    assert not vistas[1].barra.botao_aplicar.isEnabled() and vistas[1].tabela.rowCount() == 0
